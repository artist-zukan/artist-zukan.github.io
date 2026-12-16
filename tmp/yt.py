import glob,json,re,mimetypes,os
from playwright.sync_api import sync_playwright
chs={}
for f in sorted(glob.glob('data/artists/*.json')):
    a=json.load(open(f))
    for l in a['links']:
        m=re.search(r'youtube\.com/channel/(UC[\w-]{22})',l['url'])
        if m: chs.setdefault(a['id'],(a['name'],m[1]))
JS='''lists=>Promise.all(lists.map(list=>new Promise(ok=>{const d=document.createElement('iframe');d.width=300;d.height=170;
 d.src='https://www.youtube-nocookie.com/embed/videoseries?list='+list+'&enablejsapi=1&origin='+encodeURIComponent(location.origin);document.body.prepend(d);
 const end=v=>{d.remove();ok(v)};setTimeout(()=>end(-1),15000);
 const t=new YT.Player(d,{events:{onReady:()=>setTimeout(()=>end((t.getPlaylist()||[]).length),1200)}})})))'''
O='https://artist-zukan.github.io'
def serve(r):
    p='dist'+r.request.url[len(O):].split('?')[0]
    if p.endswith('/'): p+='index.html'
    r.fulfill(path=p,content_type=mimetypes.guess_type(p)[0] or 'text/html') if os.path.exists(p) else r.fulfill(status=404,body='')
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome'); g=b.new_page(viewport={'width':393,'height':852},locale='ja-JP'); g.route(O+'/**',serve)
    err=[]; g.on('pageerror',lambda e:err.append(str(e)))
    def page(i):
        g.goto(f'{O}/artist/{i}/'); v=g.locator('.video'); v.scroll_into_view_if_needed(); g.wait_for_timeout(9000)
        print('PAGE',i,chs[i][0],'枠',g.locator('iframe.yt').evaluate_all('x=>x.map(e=>e.src.match(/list=(UULF|UU)/)[1])'),v.locator('a').inner_text(),v.locator('a').get_attribute('href'),flush=True)
    page(98); g.screenshot(path='a.png')
    g.goto(O+'/about/'); g.evaluate("()=>new Promise(r=>{window.onYouTubeIframeAPIReady=r;const s=document.createElement('script');s.src='https://www.youtube.com/iframe_api';document.head.append(s)})")
    ids=list(chs); res={}
    for k in range(0,len(ids),4):
        part=ids[k:k+4]; r=g.evaluate(JS,[x+chs[i][1][2:] for i in part for x in ('UULF','UU')])
        for n,i in enumerate(part): res[i]=(r[2*n],r[2*n+1])
    from collections import Counter
    print('RES',Counter((('UULF○' if a>0 else 'UULF×'),('UU○' if c>0 else 'UU×')) for a,c in res.values()))
    bad=[i for i in res if res[i][0]<=0]
    for i in bad: print('RES',i,chs[i],res[i])
    for i in bad[:4]: page(i)
    print('RES err',err); b.close()
