import chromium from '@sparticuz/chromium';
import puppeteer from 'puppeteer-core';
const url = process.argv[2], out = process.argv[3];
const exe = await chromium.executablePath();
const browser = await puppeteer.launch({
  executablePath: exe, headless: 'shell',
  args: [...chromium.args, '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  defaultViewport: { width: 1280, height: 800 },
});
const page = await browser.newPage();
const logs = [];
page.on('console', m => logs.push('[console.' + m.type() + '] ' + m.text()));
page.on('pageerror', e => logs.push('[pageerror] ' + e.message));
await page.goto(url, { waitUntil: 'load' });
if (process.argv[4]) { await page.click(process.argv[4]); }
await new Promise(r => setTimeout(r, 6000));
const status = await page.$eval('#stats', e => e.textContent).catch(() => 'n/a');
await page.screenshot({ path: out });
console.log('STATUS:', status);
console.log(logs.slice(0, 30).join('\n'));
await browser.close();
