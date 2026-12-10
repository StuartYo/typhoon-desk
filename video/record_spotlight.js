// Screenshot Sentry Spotlight while a live run happens, then open its trace and spans.
// usage: node video/record_spotlight.js <outdir> <trace name, e.g. "live q02"> <span to open, e.g. "chat" or "check_work_day">
// Needs puppeteer-core (NODE_PATH) and Spotlight on localhost:8969. Every PNG name starts with ms since start.
const puppeteer = require('puppeteer-core');
const fs = require('fs');
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
(async () => {
  const [out, traceName, spanWord] = process.argv.slice(2);
  fs.mkdirSync(out, { recursive: true });
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: 'new',
    args: ['--lang=en-US', '--disable-features=LocalNetworkAccessChecks,BlockInsecurePrivateNetworkRequests,PrivateNetworkAccessSendPreflights,LocalNetworkAccessPermissionPrompt'],
    userDataDir: process.env.CHROME_PROFILE || require('os').tmpdir() + '/typhoon-desk-spot' });
  const page = await browser.newPage();
  await page.emulateTimezone('Asia/Taipei');
  await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1.25 });
  const t0 = Date.now();
  const shot = async (tag) => { const p = `${out}/${String(Date.now() - t0).padStart(7, '0')}_${tag}.png`; await page.screenshot({ path: p }); console.log(p); };
  await page.goto('https://local.sentry.dev/?url=http%3A%2F%2Flocalhost%3A8969%2Fstream', { waitUntil: 'load', timeout: 60000 });
  await sleep(5000);
  const leafClick = (text, last) => page.evaluate((t, l) => {
    const els = [...document.querySelectorAll('*')].filter(e => e.children.length === 0 && e.textContent.trim().startsWith(t));
    const el = l ? els[els.length - 1] : els[0];
    if (!el) return false;
    el.scrollIntoView({ block: 'center' });
    (el.closest('a,button,[role=button],li') || el).click();
    return true;
  }, text, last);
  await leafClick('Traces');
  await sleep(1500);
  await shot('list_empty');
  // wait for the live trace; one screenshot every 2 s while waiting
  const deadline = Date.now() + 15 * 60 * 1000;
  let found = false;
  while (Date.now() < deadline) {
    found = await page.evaluate((t) => [...document.querySelectorAll('*')].some(e => e.children.length === 0 && e.textContent.trim() === t), traceName);
    if (found) break;
    await sleep(2000);
  }
  if (!found) { console.error('trace not found'); await browser.close(); process.exit(1); }
  await sleep(800);
  await shot('list_arrived');
  await leafClick(traceName, false);
  await sleep(2500);
  await shot('waterfall');
  if (spanWord === 'chat') await leafClick('chat qwen', true); else await leafClick(`execute_tool ${spanWord}`, false);
  await sleep(2500);
  await shot('span');
  const key = spanWord === 'chat' ? 'VERDICT:' : '"verdict"';
  await page.evaluate((k) => { const els = [...document.querySelectorAll('*')].filter(e => e.children.length === 0 && e.textContent.includes(k)); if (els.length) els[els.length - 1].scrollIntoView({ block: 'center' }); }, key);
  await sleep(1500);
  await shot('span_detail');
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
