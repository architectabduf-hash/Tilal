const {chromium}=require('playwright'),fs=require('fs');
const D={a:['أ','جسر الريح','طابق علوي ممتد شمال-جنوب، ولكل غرفة نافذة مائلة تلتقط الهواء الغربي','159.8','119.0','5.4','284.2'],
b:['ب','فناء النسيم','فناء زيتونة مفتوح للغرب يلتقط الهواء ويوزعه على الغرف','159.9','139.7','18.6','318.2'],
c:['ج','البيت المتدرّج','ثلاث كتل متدرجة: شباك غربي ونافذة جنوبية للمجلس والمعيشة وكل غرفة نوم','159.7','159.7','18.4','337.8']};
const H=['المجلس','المعيشة','الطعام','الجناح','غرفة نوم','الجلسة','الصالة'];
const F='/home/user/Tilal/villa-office/tools/fonts/';const u=(p,t)=>`data:${t};base64,`+fs.readFileSync(p).toString('base64');
(async()=>{const b=await chromium.launch();for(const k in D){const [n,t,s,g,f,bl,sum]=D[k],R=`${__dirname}/../concepts/${k}/`;
const fonts=fs.readdirSync(F).filter(x=>x.endsWith('.woff2')).map(x=>`@font-face{font-family:${/messiri/i.test(x)?'M':'P'};src:url(${u(F+x,'font/woff2')});font-weight:${(x.match(/(\d00)/)||[,400])[1]};${/arabic/.test(x)&&!/latin/.test(x)?'unicode-range:U+0600-06FF,U+FB50-FDFF,U+FE70-FEFF':'unicode-range:U+0000-024F,U+2000-22FF'}}`).join('');
const im=x=>`<img src="${u(R+x,'image/png')}">`;
const rows=fs.readFileSync(R+'reports/climate.md','utf8').split('\n').filter(l=>l.startsWith('| ')&&H.some(h=>l.startsWith('| '+h))).map(l=>l.split('|').slice(1,-1).map(x=>x.trim()));
const tb='<table><tr><th>الفراغ<th>الطابق<th>الريح الغربية<th>مدخل الهواء الغربي في الغرفة<th>شمس 21 ديسمبر<th>شمس 21 يوليو</tr>'+rows.map(r=>`<tr><td>${r[0]}<td>${r[1].replace('الطابق ','')}<td>${r[6]}<td>${+r[4]?r[4]+' م²':'من الفراغ المجاور'}<td>${r[2]}<td>${r[3]}</tr>`).join('')+'</table><p class=f>الشمس بوحدة م²·ساعة: مساحة الزجاج المشمس مضروبة في ساعات الشمس. الأشجار غير محسوبة.</p>';
const p=await b.newPage({viewport:{width:1300,height:600},deviceScaleFactor:2});
await p.setContent(`<style>${fonts}*{box-sizing:border-box;margin:0}body{direction:rtl;font-family:P;background:#f6f3ec;color:#26231e;padding:36px;width:1300px}
h1{display:flex;font:700 46px M;line-height:1.3}h1 b{color:#a4472d;margin-left:18px}h1+p{font-size:20px;margin:2px 0 20px;color:#5c554a}.r{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px}img{width:100%;display:block}
.r3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px;margin-bottom:14px}table{width:100%;border-collapse:collapse;font-size:17px;margin:6px 0}th{text-align:right;font-weight:600;border-bottom:2px solid #26231e;padding:6px}td{padding:5px 6px;border-bottom:1px solid #d9d2c3}.f{font-size:14px;color:#5c554a;margin-bottom:18px}.pl{background:#fdfdfb;height:720px;padding:10px;text-align:center}.pl img{height:665px;object-fit:contain}.pl p{font-weight:600;font-size:18px;margin-bottom:4px}
.n{display:flex;justify-content:space-between;border-top:2px solid #26231e;padding-top:14px}.n div{font-size:16px;color:#5c554a}.n b{direction:rtl;font-family:P,sans-serif;display:block;font-size:27px;font-weight:600;color:#26231e}</style>
<h1><b>${n}</b>${t}</h1><p>${s}</p><div class=r3>${['hero','west','aerial'].map(x=>im(`renders/base/${x}.png`)).join('')}</div>
<div class=r><div class=pl><p>الطابق الأرضي</p>${im('drawings/png/10-plan-G.png')}</div><div class=pl><p>الطابق الأول</p>${im('drawings/png/11-plan-F.png')}</div></div>
${tb}<div class=n><div><b>${g} م²</b>الأرضي</div><div><b>${f} م²</b>الأول</div><div><b>${bl} م²</b>البلاكين</div><div><b>${sum} م²</b>المجموع (حدك 400)</div></div>`);
await p.waitForTimeout(400);await p.screenshot({path:`${R}board.png`,fullPage:true});}await b.close()})();
