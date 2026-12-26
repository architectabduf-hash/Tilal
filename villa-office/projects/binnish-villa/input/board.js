const {chromium}=require('playwright'),fs=require('fs');
const D={a:['أ','التقاطع','جسر أبيض يعبر فوق شريط حجري، والدرج عند نقطة التقاطع','158.6','116.3','15.7','290.7','hero','aerial'],
b:['ب','بيت الزيتونة','جناحان يحتضنان زيتونة، والدرج في أسطوانة تطل عليها','159.7','140.9','17.9','318.4','hero','aerial'],
c:['ج','الجدار الممتد','جدار حجري واحد يقود من المدخل إلى البستان، وكل الغرف جنوبه','158.9','151.5','25.7','336.2','hero','aerial']};
const F='/home/user/Tilal/villa-office/tools/fonts/';const u=(p,t)=>`data:${t};base64,`+fs.readFileSync(p).toString('base64');
(async()=>{const b=await chromium.launch();for(const k in D){const [n,t,s,g,f,bl,sum,i,j]=D[k],R=`${__dirname}/../concepts/${k}/`;
const fonts=fs.readdirSync(F).filter(x=>x.endsWith('.woff2')).map(x=>`@font-face{font-family:${/messiri/i.test(x)?'M':'P'};src:url(${u(F+x,'font/woff2')});font-weight:${(x.match(/(\d00)/)||[,400])[1]};${/arabic/.test(x)&&!/latin/.test(x)?'unicode-range:U+0600-06FF,U+FB50-FDFF,U+FE70-FEFF':'unicode-range:U+0000-024F,U+2000-22FF'}}`).join('');
const im=x=>`<img src="${u(R+x,'image/png')}">`;
const p=await b.newPage({viewport:{width:1200,height:600},deviceScaleFactor:2});
await p.setContent(`<style>${fonts}*{box-sizing:border-box;margin:0}body{direction:rtl;font-family:P;background:#f6f3ec;color:#26231e;padding:36px;width:1200px}
h1{display:flex;font:700 46px M;line-height:1.3}h1 b{color:#a4472d;margin-left:18px}h1+p{font-size:20px;margin:2px 0 20px;color:#5c554a}.r{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px}img{width:100%;display:block}
.pl{background:#fdfdfb;height:590px;padding:10px;text-align:center}.pl img{height:535px;object-fit:contain}.pl p{font-weight:600;font-size:18px;margin-bottom:4px}
.n{display:flex;justify-content:space-between;border-top:2px solid #26231e;padding-top:14px}.n div{font-size:16px;color:#5c554a}.n b{direction:rtl;font-family:P,sans-serif;display:block;font-size:27px;font-weight:600;color:#26231e}</style>
<h1><b>${n}</b>${t}</h1><p>${s}</p><div class=r>${im(`renders/base/${i}.png`)}${im(`renders/base/${j}.png`)}</div>
<div class=r><div class=pl><p>الطابق الأرضي</p>${im('drawings/png/10-plan-G.png')}</div><div class=pl><p>الطابق الأول</p>${im('drawings/png/11-plan-F.png')}</div></div>
<div class=n><div><b>${g} م²</b>الأرضي</div><div><b>${f} م²</b>الأول</div><div><b>${bl} م²</b>البلاكين</div><div><b>${sum} م²</b>المجموع (حدك 400)</div></div>`);
await p.waitForTimeout(400);await p.screenshot({path:`${R}board.png`,fullPage:true});}await b.close()})();
