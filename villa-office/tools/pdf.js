// node pdf.js in.html out.pdf — fails on missing images or content that overflows a page
const { chromium } = require('playwright');
(async () => {
  const [i, o] = process.argv.slice(2);
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1588, height: 1123 } });
  await p.goto('file://' + i, { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready);
  const bad = await p.evaluate(() => {
    const out = [...document.images].filter(x => !x.naturalWidth).map(x => 'صورة مفقودة: ' + x.getAttribute('src'));
    document.querySelectorAll('.p:not(.cv):not(.full)').forEach((s, n) => {
      const lim = s.querySelector('.ft').getBoundingClientRect().top, t = s.querySelector('h2')?.textContent;
      for (const e of s.querySelectorAll('p,li,tr,h3,.sw')) if (e.getBoundingClientRect().bottom > lim) { out.push(`نص يتجاوز الصفحة: ${t}`); break }
    });
    const h = document.querySelector('.cv h1'); if (h && h.scrollWidth > h.parentElement.clientWidth + 2) out.push('عنوان الغلاف أعرض من مكانه');
    return out });
  if (bad.length) { console.error(bad.join('\n')); await b.close(); process.exit(1) }
  await p.pdf({ path: o, width: '420mm', height: '297mm', printBackground: true, preferCSSPageSize: true }); await b.close();
})();
