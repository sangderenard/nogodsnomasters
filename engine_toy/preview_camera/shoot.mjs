// node shoot.mjs <port> <stem> <out.png> [key=value ...]: load index.html?m=<stem>, save the canvas
import {chromium} from 'playwright';
const [,, port, stem, out, ...view] = process.argv;
const browser = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
const page = await browser.newPage({viewport: {width: 2048, height: 2048}});
page.on('pageerror', e => console.error(e));
await page.goto(`http://127.0.0.1:${port}/index.html?m=${stem}&${view.join('&')}`);
await page.waitForFunction(() => window.DONE, null, {timeout: 240000});
const lights = await page.evaluate(() => window.LIGHTS);
if (lights !== undefined) console.log(`emissive lights: ${lights}${lights > 100 ? ' (over Studio\'s 100)' : ''}`);
await (await page.$('canvas')).screenshot({path: out});
await browser.close();
