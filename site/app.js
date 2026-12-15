(async()=>{
const $=i=>document.getElementById(i),all=await (await fetch('index.json')).json();
const hira=s=>s.normalize('NFKC').toLowerCase().replace(/[ァ-ヶ]/g,c=>String.fromCharCode(c.charCodeAt(0)-96)).replace(/[\s・,.'’\-]/g,'');
all.forEach(a=>{a.h=[a.n,a.k,a.r,a.r.split(' ').reverse().join(' ')].map(hira).join('|')});
const rows=['全','あ','か','さ','た','な','は','ま','や','ら','わ','他'];
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const P=new URLSearchParams(location.search);let row=rows.includes(P.get('row'))?P.get('row'):'全',show=60;
const prefs=new Map();all.forEach(a=>a.p&&prefs.set(a.p,(prefs.get(a.p)||0)+1));
[...prefs].sort((a,b)=>b[1]-a[1]).forEach(([p,n])=>$('pref').add(new Option(`${p}（${n}）`,p)));
$('q').value=P.get('q')||'';['pref','sort','genre'].forEach(k=>{if(P.get(k)&&[...$(k).options].some(o=>o.value===P.get(k)))$(k).value=P.get(k)});
const has=new Set(all.map(a=>a.w));
$('rows').innerHTML=rows.map(r=>`<button type="button" data-r="${r}"${r!=='全'&&!has.has(r)?' disabled':''}>${r}</button>`).join('');
const key=a=>hira(a.k||a.r||a.n);
const sorts={kana:(a,b)=>rows.indexOf(a.w)-rows.indexOf(b.w)||key(a).localeCompare(key(b),'ja'),new:(a,b)=>b.d.localeCompare(a.d)||b.i-a.i,rel:(a,b)=>b.y.localeCompare(a.y)||sorts.kana(a,b)};
function draw(){
 const q=hira($('q').value),p=$('pref').value,g=$('genre').value,s=$('sort').value;
 const r=all.filter(a=>(row==='全'||a.w===row)&&(!p||a.p===p)&&(!g||a.g.includes(g))&&(!q||a.h.includes(q))).sort(sorts[s]);
 $('rows').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.r===row));
 $('count').textContent=r.length+'組';$('more').hidden=r.length<=show;
 $('list').innerHTML=r.slice(0,show).map(a=>`<li><a href="artist/${a.i}/"><span class="av" aria-hidden="true">${esc([...a.n][0])}${a.v?`<img src="${esc(a.v)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">`:''}</span><span><b>${esc(a.n)}</b><small>${esc([a.p&&a.p+'出身',a.c&&`作品${a.c}`,a.y&&`最新${a.y}年`].filter(Boolean).join('・'))}</small><small>${esc(a.s.slice(0,4).join(' / '))}${a.s.length>4?' ほか':''}</small></span></a></li>`).join('')||'<li class="none">見つかりませんでした。別の表記や、よみがなの一部で試してください。</li>';
 const u=new URLSearchParams();if($('q').value)u.set('q',$('q').value);if(row!=='全')u.set('row',row);if(p)u.set('pref',p);if(g)u.set('genre',g);if(s!=='kana')u.set('sort',s);
 history.replaceState(0,'',u.size?'?'+u:location.pathname);
}
const reset=()=>{show=60;draw()};
$('rows').onclick=e=>{const b=e.target.closest('button');if(b){row=b.dataset.r;reset()}};
$('q').oninput=()=>{row='全';reset()};['pref','sort','genre'].forEach(k=>$(k).onchange=reset);
$('more').onclick=()=>{show+=60;draw()};draw();
})();
