// node shot.js in.svg|html out.png [width]
const { chromium } = require('playwright'); const fs = require('fs'), path = require('path');
(async () => { const [i, o, w = 1600] = process.argv.slice(2); const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: +w, height: 300 } });
  if (i.endsWith('.svg')) { const F = path.join(__dirname, 'fonts'); const css = [400, 600].map(k => `@font-face{font-family:'IBM Plex Sans Arabic';font-weight:${k};src:url(data:font/woff2;base64,${fs.readFileSync(`${F}/ibm-plex-sans-arabic-arabic-${k}-normal.woff2`, 'base64')});unicode-range:U+0600-06FF,U+200C-200E}@font-face{font-family:'IBM Plex Sans Arabic';font-weight:${k};src:url(data:font/woff2;base64,${fs.readFileSync(`${F}/ibm-plex-sans-arabic-latin-${k}-normal.woff2`, 'base64')});unicode-range:U+0000-00FF,U+2000-206F}`).join('');
    await p.setContent(`<style>${css}body{margin:0;background:#fff}svg{width:100%;display:block}</style>` + fs.readFileSync(i, 'utf8')); await p.evaluate(() => document.fonts.ready) }
  else await p.goto('file://' + path.resolve(i));
  await p.waitForTimeout(300); await p.screenshot({ path: o, fullPage: true }); await b.close() })();
