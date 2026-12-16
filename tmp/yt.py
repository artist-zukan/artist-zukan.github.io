import glob,json,re,random
from playwright.sync_api import sync_playwright
chs=['UCsMM4PIYeepd2CViKRRtClA']
for f in sorted(glob.glob('data/artists/*.json')):
    for l in json.load(open(f))['links']:
        m=re.search(r'youtube\.com/channel/(UC[\w-]{22})',l['url'])
        if m and m[1] not in chs: chs.append(m[1])
chs=chs[:1]+random.Random(1).sample(chs[1:],5)
JS='''([list,play])=>new Promise(async ok=>{
 if(!window.YT?.Player){await new Promise(r=>{window.onYouTubeIframeAPIReady=r;const s=document.createElement('script');s.src='https://www.youtube.com/iframe_api';document.head.append(s)})}
 const d=document.createElement('iframe');d.width=360;d.height=203;d.allow='autoplay; encrypted-media';d.referrerPolicy='strict-origin-when-cross-origin';
 d.src='https://www.youtube-nocookie.com/embed/videoseries?list='+list+'&enablejsapi=1&playsinline=1&mute=1&origin='+encodeURIComponent(location.origin);document.body.prepend(d);
 const log=[];let t;const vd=()=>{try{const v=t.getVideoData();return v.video_id+' '+v.title+' err='+v.errorCode}catch(e){return ''+e}};
 t=new YT.Player(d,{events:{onReady:()=>{log.push('ready n='+(t.getPlaylist()||[]).length+' '+(t.getPlaylist()||[]).slice(0,6)+' | '+vd());if(play)t.playVideo()},
  onError:e=>{log.push('ERROR '+e.data+' '+vd()+' idx='+t.getPlaylistIndex());if(log.length<12)t.nextVideo()},onStateChange:e=>log.push('state '+e.data+' '+vd())}});
 setTimeout(()=>{log.push('end '+vd());d.remove();ok(log)},14000)})'''
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',args=['--autoplay-policy=no-user-gesture-required']); g=b.new_page(viewport={'width':393,'height':852},locale='ja-JP')
    g.goto('https://artist-zukan.github.io/about/')
    for c in chs:
        for pre in ('UU','UULF','UUSH'):
            if pre=='UUSH' and c!=chs[0]: continue
            try: r=g.evaluate(JS,[pre+c[2:],True])
            except Exception as e: r=[str(e)[:300]]
            print('##',pre,c); [print('   ',x) for x in r]
            fr=[f for f in g.frames if 'youtube' in f.url]
    g.goto('https://artist-zukan.github.io/artist/98/'); g.locator('iframe.yt').scroll_into_view_if_needed(); g.wait_for_timeout(5000)
    f=next(f for f in g.frames if 'nocookie' in f.url); print('PAGE',f.locator('body').inner_text()[:400])
    try: f.locator('.ytp-large-play-button, button[aria-label*="再生"]').first.click(timeout=4000)
    except Exception as e: print('click',str(e)[:200])
    g.wait_for_timeout(9000); print('AFTER',f.locator('body').inner_text()[:500]); g.screenshot(path='a.png'); b.close()
