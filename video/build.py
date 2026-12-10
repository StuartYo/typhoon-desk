"""Build the demo video from the recorded traces.

    python video/build.py <out_dir>
Steps: scenes.py -> narration.py -> Kokoro narration -> loudness -16 LUFS -> scene PNGs -> mp4 + .srt.
Env: VOICE_PY (python with kokoro-onnx), NODE_PATH (puppeteer-core), CHROME.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
B = ROOT / "video" / "build"
PY = sys.executable
VOICE_PY = os.environ.get("VOICE_PY", PY)
NAME = "typhoon-desk_demo"
LEAD = 0.4  # seconds of picture before the first word


def run(cmd, **kw):
    print(">", " ".join(str(c) for c in cmd)[:160], flush=True)
    return subprocess.run(cmd, check=True, **kw)


def measure(path, pre=""):
    af = (pre + "," if pre else "") + "loudnorm=I=-16:TP=-2.0:LRA=11:print_format=json"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-af", af, "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])


def loudnorm(src, dst):
    """-16 LUFS with true peak near -2 dBTP: gain plus a peak limiter, measure, then a second gain plus limiter.
    Plain loudnorm falls back to dynamic mode on speech this peaky and lands near -17 LUFS."""
    m0 = measure(src)
    # resample first: Kokoro writes 24 kHz, and upsampling after the limiter adds ~2.5 dB of inter-sample peaks
    stage1 = f"aresample=48000:resampler=soxr,volume={-16.0 - float(m0['input_i']):.2f}dB,alimiter=limit=0.60:attack=3:release=60:level=disabled"
    m1 = measure(src, stage1)
    af = f"{stage1},volume={-16.0 - float(m1['input_i']):.2f}dB,alimiter=limit=0.72:attack=3:release=60:level=disabled"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-i", str(src),
         "-af", f"adelay={int(LEAD * 1000)},{af}", "-ar", "48000", "-ac", "1", str(dst)])
    m2 = measure(dst)
    print("loudness", m2["input_i"], "LUFS, true peak", m2["input_tp"], "dBTP")


def fmt(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def chunks(text, limit=84):
    """Split one sentence into subtitle cues of at most ~limit characters, on word boundaries."""
    words, out, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > limit:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    return out


def wrap2(s, width=42):
    if len(s) <= width:
        return s
    cut = s.rfind(" ", 0, len(s) // 2 + 8)
    return s[:cut] + "\n" + s[cut + 1:] if cut > 0 else s


def write_srt(tl, path):
    cues = []
    for seg in tl["segments"]:
        for sent in seg["sentences"]:
            parts = chunks(sent["text"])
            total = sum(len(p) for p in parts)
            t = sent["start"]
            for p in parts:
                d = (sent["end"] - sent["start"]) * len(p) / total
                cues.append((t + LEAD, t + d + LEAD, p))
                t += d
    lines = []
    for i, (a, b, txt) in enumerate(cues, 1):
        lines += [str(i), f"{fmt(a)} --> {fmt(b)}", wrap2(txt), ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return cues


def write_script_md(segs, tl, path):
    """影片腳本.md for the contest checker: section times come from the real narration timeline."""
    T = {x["id"]: (x["start"] + LEAD, x["end"] + LEAD) for x in tl["segments"]}
    txt = {x["id"]: x["text"] for x in segs}
    first = lambda i: re.split(r"(?<=[.?!])\s+", txt[i])[0]  # noqa: E731
    r = lambda a, b: f"{T[a][0]:.0f}–{T[b][1]:.0f}"  # noqa: E731
    lines = [
        "# Typhoon Desk demo 影片腳本",
        "",
        "> 由 video/build.py 依實際旁白時間軸產生；每行是影片裡真的念出來的句子（英文旁白，字幕逐字）。示範段先放一次真實執行（終端機＋Spotlight 真畫面，剪掉等模型的時間並標示），再放錄好的評測 run（標示 RECORDED）。",
        "",
        f"## 開場｜0–{T['who'][1]:.0f}",
        f"問題：{txt['hook']}",
        f"是什麼：{txt['what']}",
        f"團隊：{first('what')}",
        f"給誰：{txt['who']}",
        f"會看到：{txt['toc']}",
        f"目錄：{txt['toc']}（字卡 03_toc，{T['toc'][0]:.0f}–{T['toc'][1]:.0f} 秒；之後上方進度列 Problem / Live run / The split / The fix / Before / after）",
        f"## 問題｜{r('problem', 'problem')}",
        f"旁白：{txt['problem']}",
        f"## 示範｜{r('live', 'five_v2')}",
        f"旁白：{' '.join(txt[i] for i in ('live', 'rec', 'five_v1', 'fix', 'five_v2'))}",
        "抓到錯：錄好的 v1 run 1 最後一個 chat span 答 VERDICT: WORK，正解 MAY_STAY_HOME（Spotlight 真畫面，黃框框住回答）。",
        f"## 結果｜{r('results', 'limits')}",
        f"旁白：{txt['results']} {txt['limits']}",
        f"## 收尾｜{r('close', 'close')}",
        f"回扣：{first('close')}",
        f"下一步：{re.split(r'(?<=[.?!])\s+', txt['close'])[1]}",
        "片尾字幕：Narration: synthetic voice (Kokoro TTS, voice af_heart).",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main(out_dir, contest_dir=None):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    run([PY, str(ROOT / "video" / "scenes.py")])
    run([PY, str(ROOT / "video" / "narration.py")])
    segs = json.loads((B / "narration.json").read_text(encoding="utf-8"))
    audio = B / "audio"
    run([VOICE_PY, str(ROOT / "video" / "make_narration.py"), str(B / "narration.json"), str(audio)])
    tl = json.loads((audio / "timeline.json").read_text(encoding="utf-8"))
    loudnorm(audio / "narration_raw.wav", audio / "narration.wav")

    # scene PNGs
    png = B / "png"
    png.mkdir(exist_ok=True)
    names = json.loads((B / "scenes.json").read_text(encoding="utf-8"))
    pairs = []
    for n in names:
        pairs += [str(png / f"{n}.png"), str(B / "scenes" / f"{n}.html")]
    # scenes are laid out at 1280x720 CSS pixels and rendered at 1.5x, so the video is 1920x1080
    run(["node", str(ROOT / "video" / "render.js"), "1280", "720", *pairs], env={**os.environ, "DSF": "1.5"})

    # how long each scene stays on screen: a segment's scenes share its time, until the next segment starts
    total = tl["seconds"] + LEAD
    starts = [s["start"] + LEAD for s in tl["segments"]]
    starts[0] = 0.0
    shown = []
    for i, (seg, s0) in enumerate(zip(segs, starts)):
        s1 = starts[i + 1] if i + 1 < len(starts) else total
        sc = [x if isinstance(x, list) else [x, 1.0] for x in seg["scenes"]]
        wsum = sum(wt for _, wt in sc)
        shown += [(n, (s1 - s0) * wt / wsum) for n, wt in sc]
    merged = []
    for n, d in shown:
        if merged and merged[-1][0] == n:
            merged[-1] = (n, merged[-1][1] + d)
        else:
            merged.append((n, d))
    lst = B / "concat.txt"
    body = "".join(f"file '{(png / (n + '.png')).as_posix()}'\nduration {d:.3f}\n" for n, d in merged)
    body += f"file '{(png / (merged[-1][0] + '.png')).as_posix()}'\n"
    lst.write_text(body, encoding="utf-8")
    (B / "shown.json").write_text(json.dumps(merged, indent=1), encoding="utf-8")

    mp4 = out_dir / f"{NAME}.mp4"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-i", str(audio / "narration.wav"), "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "slow",
         "-crf", "20", "-tune", "stillimage", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(mp4)])
    write_srt(tl, out_dir / f"{NAME}.srt")
    if contest_dir:
        write_script_md(segs, tl, Path(contest_dir) / "影片腳本.md")
    print("video", mp4, f"{mp4.stat().st_size / 1e6:.2f} MB", f"{total:.1f} s")
    return mp4


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(B / "out"), sys.argv[2] if len(sys.argv) > 2 else None)
