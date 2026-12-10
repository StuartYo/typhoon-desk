// usage: node video/render.js <w> <h> <out.png> <file.html|url> [out2.png file2.html ...]   (needs puppeteer-core; set CHROME to your Chrome path)
const puppeteer = require('puppeteer-core');
const path = require('path');
(async () => {
  const [w, h, ...rest] = process.argv.slice(2);
  const browser = await puppeteer.launch({ executablePath: process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: 'new', args: ['--no-sandbox', '--force-color-profile=srgb', '--lang=en-US', '--disable-features=LocalNetworkAccessChecks,BlockInsecurePrivateNetworkRequests,PrivateNetworkAccessSendPreflights,LocalNetworkAccessPermissionPrompt'], userDataDir: process.env.CHROME_PROFILE || require('os').tmpdir() + '/typhoon-desk-render' });
  const page = await browser.newPage();
  await page.setViewport({ width: +w, height: +h, deviceScaleFactor: +(process.env.DSF || 1) });
  for (let i = 0; i < rest.length; i += 2) {
    const out = rest[i], src = rest[i + 1];
    const url = /^https?:/.test(src) ? src : 'file:///' + path.resolve(src).replace(/\\/g, '/');
    await page.goto(url, { waitUntil: (process.env.UNTIL||'networkidle0'), timeout: 60000 });
    await new Promise(r => setTimeout(r, +(process.env.WAIT||300)));
    await page.screenshot({ path: out, fullPage: false });
    console.log('wrote', out);
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
