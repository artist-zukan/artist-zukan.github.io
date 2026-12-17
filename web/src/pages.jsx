import { useContext, useEffect, useMemo, useRef, useState } from 'react'
import { getIndex, indexNow } from './router.js'
import { Avatar, Icon, ICON, Link, Nav, Out, Sheet, morph, toggleFav, useFavs } from './ui.jsx'

const ROWS = ['あ', 'か', 'さ', 'た', 'な', 'は', 'ま', 'や', 'ら', 'わ', '他']
const hira = (s) => s.normalize('NFKC').toLowerCase().replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 96)).replace(/[\s・,.'’-]/g, '')
const hay = (a) => (a.h ??= [a.n, a.k, a.a, a.r, a.r.split(' ').reverse().join(' ')].map(hira).join('|'))
const talk = (a) => (a.j ??= hira(a.s ?? ''))
const key = (a) => (a.o ??= hira(a.k || a.r || a.n))
const kana = (a, b) => ROWS.indexOf(a.w) - ROWS.indexOf(b.w) || key(a).localeCompare(key(b), 'ja')
const SORTS = { new: (a, b) => b.d.localeCompare(a.d) || b.i - a.i, rel: (a, b) => b.y.localeCompare(a.y) || kana(a, b), kana }
const BLANK = { q: '', row: '', pref: '', genre: '', sort: 'new' }
const fromURL = () => {
  const p = new URLSearchParams(location.search), f = { ...BLANK }
  for (const k in f) if (p.get(k)) f[k] = p.get(k)
  if (!SORTS[f.sort]) f.sort = 'new'
  return f
}
const sub = (a) => [a.p, a.y && `最新作 ${a.y.slice(0, 4)}年`].filter(Boolean).join(' ・ ')

const Row = ({ a, hit }) => (
  <li><Link to={`artist/${a.i}/`} className="card row" onOpen={morph}>
    <Avatar id={a.i} name={a.n} icon={a.v} />
    <span className="grow"><b>{a.n}</b><small>{sub(a)}</small>{hit && <small className="hit">{hit}</small>}</span><Icon name="next" />
  </Link></li>
)
const Empty = ({ icon, title, text, children }) => (
  <div className="card empty"><span className="av av-m plain"><Icon name={icon} size={26} /></span><h3>{title}</h3><p>{text}</p>{children}</div>
)

function useIndex() {
  const [all, setAll] = useState(null), [failed, setFailed] = useState(false)
  useEffect(() => { let on = true; getIndex().then((v) => on && setAll(v), () => on && setFailed(true)); return () => { on = false } }, [])
  return [all ?? null, failed]
}

const KIND = { Album: 'アルバム', EP: 'EP', Single: 'シングル' }
const SEARCH = [['spotify', 'Spotify', 'https://open.spotify.com/search/'], ['apple', 'Apple Music', 'https://music.apple.com/jp/search?term='],
  ['ytmusic', 'YouTube Music', 'https://music.youtube.com/search?q='], ['amazon', 'Amazon Music', 'https://music.amazon.co.jp/search/'],
  ['youtube', 'YouTube', 'https://www.youtube.com/results?search_query=']]

function Listen({ title, query, links, album, onClose }) {
  const have = new Set(links.map((l) => l.t)), rest = SEARCH.filter(([t]) => !have.has(t))
  return (
    <Sheet title={title} onClose={onClose}>
      {links.length > 0 && <ul className="stack">{links.map((l) => <li key={l.u}><Out href={l.u} className="btn main wide">{l.l}で開く</Out></li>)}</ul>}
      {rest.length > 0 && <><p className="note">{links.length ? 'ほかは検索結果を開きます' : album ? `「${album.t}」の収録曲です。この曲の検索結果を開きます` : '直接のリンクはまだありません。検索結果を開きます'}</p>
        <ul className="stack two">{rest.map(([t, l, u]) => <li key={t}><Out href={u + encodeURIComponent(query)} className="btn wide">{l}</Out></li>)}</ul></>}
      {album?.l.length > 0 && <><p className="note">アルバムごと聴く</p><ul className="stack">{album.l.map((l) => <li key={l.u}><Out href={l.u} className="btn wide">{l.l}で開く</Out></li>)}</ul></>}
    </Sheet>
  )
}

const day = (d) => `${+d.slice(5, 7)}月${+d.slice(8)}日`
function NewsList({ items, withDate }) {
  const [sheet, setSheet] = useState(null)
  return <>
    <ul className="list">{items.map((r) => (
      <li key={`${r.i}-${r.t}-${r.d}`} className="card news">
        <Link to={`artist/${r.i}/`} onOpen={morph}><Avatar id={r.i} name={r.n} icon={r.v} />
          <span className="grow"><b>{r.t}</b><small>{r.n}</small><small>{withDate && <span className="mono">{day(r.d)}　</span>}{KIND[r.k] ?? r.k}</small></span></Link>
        <button type="button" className="btn small main" aria-label={`${r.t}をサブスクで聴く`} onClick={() => setSheet({ title: r.t, query: `${r.n} ${r.t}`, links: r.l })}>聴く</button>
      </li>))}</ul>
    {sheet && <Listen {...sheet} onClose={() => setSheet(null)} />}
  </>
}

export function News({ data }) {
  const [show, setShow] = useState(60)
  const days = []
  for (const r of data.slice(0, show)) (days.at(-1)?.[0] === r.d ? days.at(-1) : days[days.push([r.d, []]) - 1])[1].push(r)
  return (
    <main className="page"><section>
      {data.length ? days.map(([d, items]) => <div key={d}><h2 className="day">{d.slice(0, 4)}年{day(d)}</h2><NewsList items={items} /></div>)
        : <Empty icon="note" title="新作はまだありません" text="見つかりしだい、ここに並びます。" />}
      {data.length > show && <button type="button" className="btn wide more" onClick={() => setShow(show + 60)}>もっと見る</button>}
      <p className="note more">Apple Musicなどの配信日をもとに、毎日更新しています。再配信や別バージョンが含まれることがあります。</p></section></main>
  )
}

// 音楽年表。入口は年代の一覧、年代ごとに1ページ。年を選ぶと、その年の歌と人だけになる
const yearOf = (d) => { const y = +new URLSearchParams(location.search).get('y'); return d.years?.some((x) => x.y === y) ? y : 0 }
const Faces = ({ items, who }) => (
  <ul className="grid2">{items.map(([i, t]) => (
    <li key={i}><Link to={`artist/${i}/`} className="card mini" onOpen={morph}><Avatar id={i} name={who[i][0]} icon={who[i][1]} size="s" />
      <span className="grow"><b>{who[i][0]}</b><small>{t}</small></span></Link></li>))}</ul>
)
function Year({ d, who, one, play }) {
  const [every, setEvery] = useState(false)
  const first = one || every ? d.d : d.d.slice(0, 4), works = every ? d.w : d.w.slice(0, 24)
  return (
    <section className="year"><h2><span className="big-y">{d.y}</span>年</h2>
      {d.e && <dl className="events"><dt>できごと</dt><dd>{d.e.map((t) => <span key={t}>{t}</span>)}</dd>{d.b && <><dt>ブーム</dt><dd>{d.b}</dd></>}</dl>}
      {d.h.length > 0 && d.e && <h3>この年の歌</h3>}
      {d.h.length > 0 && <ul className="list">{d.h.map((h) => (
        <li key={h.i + h.t} className="card news"><Link to={`artist/${h.i}/`} onOpen={morph}><Avatar id={h.i} name={who[h.i][0]} icon={who[h.i][1]} />
          <span className="grow"><b>{h.t}</b><small>{who[h.i][0]}</small>{h.m && <small>{h.m}</small>}</span></Link>
          <button type="button" className="btn small main" aria-label={`${h.t}をサブスクで聴く`} onClick={() => play({ title: h.t, query: `${who[h.i][0]} ${h.t}`, links: h.l })}>聴く</button></li>))}</ul>}
      {d.d.length > 0 && <><h3>この年に最初の作品を出した人</h3><Faces items={first} who={who} />
        {!one && d.d.length > 4 && !every && <button type="button" className="btn wide" onClick={() => setEvery(true)}>ほか{d.d.length - 4}人を見る</button>}</>}
      {one && d.w.length > 0 && <><h3>この年に作品を出した人</h3><Faces items={works} who={who} />
        {works.length < d.w.length && <button type="button" className="btn wide" onClick={() => setEvery(true)}>残り{d.w.length - works.length}人を見る</button>}</>}
    </section>
  )
}
export function Years({ data, hydrating }) {
  const [y, setY] = useState(() => (hydrating ? 0 : yearOf(data))), [sheet, setSheet] = useState(null)
  useEffect(() => {
    if (hydrating) setY(yearOf(data))
    const on = document.querySelector('.chips [aria-current]'), box = on?.parentElement      // 選んでいる年代を、横に並んだ中で見える位置に
    if (box) box.scrollLeft = on.offsetLeft - (box.clientWidth - on.offsetWidth) / 2
  }, [])
  const pick = (v) => { history.replaceState(history.state, '', location.pathname + (v ? `?y=${v}` : '')); setY(v) }
  const note = <p className="note">歌は、よく知られたものから編集部が選んでいます。売上の順位ではありません。年は発売された年で、図鑑に載っている人の、集まっているデータの範囲です。できごととブームも、編集部がまとめたものです。</p>
  if (!data.years) return (
    <main className="page"><ul className="decades">{data.map((d) => (
      <li key={d.dec}><Link to={`years/${d.dec}/`} className="card decade"><span className="grow"><b><span className="big-y">{d.dec}</span>年代</b>
        {d.songs.map((s) => <small key={s}>{s}</small>)}</span><Icon name="next" /></Link></li>))}</ul>{note}</main>
  )
  return (
    <main className="page">
      <div className="filters"><div className="chips" role="group" aria-label="年代">{data.decs.map((d) => (
        <Link key={d} to={`years/${d}/`} className="chip" aria-current={d === data.dec ? 'page' : undefined}>{d}年代</Link>))}</div>
        <div className="chips" role="group" aria-label="年">{[0, ...data.years.map((x) => x.y)].map((v) => (
          <button key={v} type="button" className="chip" aria-pressed={y === v} onClick={() => pick(v)}>{v ? `${v}年` : 'ぜんぶ'}</button>))}</div></div>
      {data.years.filter((d) => !y || d.y === y).map((d) => <Year key={`${d.y}-${!!y}`} d={d} who={data.who} one={!!y} play={setSheet} />)}
      {note}
      {sheet && <Listen {...sheet} onClose={() => setSheet(null)} />}
    </main>
  )
}

export function Home({ data, hydrating }) {
  const { site } = useContext(Nav)
  const [loaded, failed] = useIndex()
  const all = loaded ?? (hydrating ? null : indexNow() ?? null)
  const [f, setF] = useState(() => (hydrating ? BLANK : fromURL()))
  const [show, setShow] = useState(() => (hydrating ? 40 : history.state?.show ?? 40))
  useEffect(() => { if (hydrating) { setF(fromURL()); setShow(history.state?.show ?? 40) } }, [])
  const set = (patch) => {
    const n = { ...f, ...patch }, u = new URLSearchParams()
    for (const k in n) if (n[k] && n[k] !== BLANK[k]) u.set(k, n[k])
    const s = u.toString()
    history.replaceState({ ...history.state, show: 40 }, '', location.pathname + (s ? '?' + s : ''))
    setShow(40); setF(n)
  }
  const more = () => { history.replaceState({ ...history.state, show: show + 40 }, ''); setShow(show + 40) }
  const filtering = !!(f.q || f.row || f.pref || f.genre)
  const list = useMemo(() => {
    if (!all) return null
    const q = hira(f.q)
    return all.filter((a) => (!f.row || a.w === f.row) && (!f.pref || a.p === f.pref) && (!f.genre || a.g.includes(f.genre)) && (!q || hay(a).includes(q) || talk(a).includes(q)))
      .sort((a, b) => (q ? hay(b).includes(q) - hay(a).includes(q) : 0) || SORTS[f.sort](a, b))
  }, [all, f])
  const rows = list ?? (filtering || f.sort !== 'new' ? [] : data.list)
  const total = list ? list.length : data.total
  return (
    <main className="page">
      <form role="search" className="searchbar" onSubmit={(e) => { e.preventDefault(); document.activeElement?.blur() }}>
        <input type="search" aria-label="名前やキーワードで検索" placeholder="名前やキーワード（例：看護師）" autoComplete="off" enterKeyHint="search"
          value={f.q} onChange={(e) => set({ q: e.target.value })} />
        <button type="submit" className="round main" aria-label="検索する"><Icon name="search" /></button>
      </form>
      <section aria-label="絞り込み" className="filters">
        <div className="chips" role="group" aria-label="五十音">
          {['', ...ROWS].map((r) => (
            <button key={r} type="button" className="chip" aria-pressed={f.row === r} onClick={() => set({ row: r })}>{r === '' ? 'すべて' : r === '他' ? 'その他' : r + '行'}</button>
          ))}
        </div>
        <div className="selects">
          {site.genres.length > 1 && <select aria-label="ジャンル" value={f.genre} onChange={(e) => set({ genre: e.target.value })}>
            <option value="">ジャンル：すべて</option>{site.genres.map((g) => <option key={g.key} value={g.key}>{g.label}</option>)}</select>}
          <select aria-label="出身地" value={f.pref} onChange={(e) => set({ pref: e.target.value })}>
            <option value="">出身地：全国</option>{data.prefs.map(([p, n]) => <option key={p} value={p}>{p}（{n}）</option>)}</select>
          <select aria-label="並び順" value={f.sort} onChange={(e) => set({ sort: e.target.value })}>
            <option value="new">並び：新着順</option><option value="rel">並び：最新作順</option><option value="kana">並び：五十音順</option></select>
        </div>
      </section>
      {data.tags?.length > 0 && <section aria-label="キーワード" className="kw"><h2>キーワードでさがす</h2>
        <div className="chips">{data.tags.map((t) => <button key={t} type="button" className="chip" aria-pressed={f.q === t} onClick={() => set({ ...BLANK, sort: f.sort, q: f.q === t ? '' : t })}>{t}</button>)}</div></section>}
      {!filtering && data.total > 0 && <>
        {data.faces?.length > 0 && <section><div className="head"><h2>クローズアップ</h2><span className="count">日替わり</span></div>
          <p className="note intro">自分の歌を作り、歌い続けている人たち。まだ知らない歌に出会えるかもしれません。</p>
          <ul className="list">{data.faces.map((a) => (
            <li key={a.i}><Link to={`artist/${a.i}/`} className="card row" onOpen={morph}><Avatar id={a.i} name={a.n} icon={a.v} size="m" />
              <span className="grow"><b>{a.n}</b><small>{a.t}</small></span><Icon name="next" /></Link></li>))}</ul></section>}
        {site.form && <section className="card join"><div className="grow"><h2>歌を作っている方へ</h2><p>有名かどうかは関係ありません。名前とリンクを送るだけで、無料で載せられます。</p></div><Out className="btn main" href={site.form}>掲載を申し込む</Out></section>}
        {data.decs?.length > 0 && <section><div className="head"><h2>年代でさがす</h2><span className="count">あの年の歌から</span></div>
          <div className="wraps">{data.decs.map((d) => <Link key={d} to={`years/${d}/`} className="chip">{d}年代</Link>)}</div></section>}
        <section><h2>新しく追加された人</h2>
          <ul className="rail">{data.recent.map((a) => (
            <li key={a.i}><Link to={`artist/${a.i}/`} className="card tile" onOpen={morph}><Avatar id={a.i} name={a.n} icon={a.v} size="l" />
              <b>{a.n}</b><small>{[a.p, a.y.slice(0, 4)].filter(Boolean).join(' ・ ')}</small></Link></li>))}</ul></section>
        {data.news.length > 0 && <section><div className="head"><h2>新作</h2><span className="count">最近リリースされた作品</span></div>
          <NewsList items={data.news} withDate /><Link to="new/" className="btn wide more">新作をもっと見る</Link></section>}
      </>}
      <section aria-label="アーティスト一覧">
        <div className="head"><h2>{filtering ? '見つかった人' : 'アーティスト一覧'}</h2><span className="count" aria-live="polite">{total}組</span></div>
        <ul className="list">{rows.slice(0, show).map((a) => <Row key={a.i} a={a} hit={f.q && talk(a).includes(hira(f.q)) ? a.t?.join('・') || 'この人の記事や言葉に一致' : a.t?.join('・')} />)}</ul>
        {!list && !rows.length && data.total > 0 && <p className="note">{failed ? '一覧を読み込めませんでした。通信を確認して、ページを開き直してください。' : '読み込んでいます…'}</p>}
        {list && !list.length && (filtering
          ? <Empty icon="search" title="見つかりませんでした" text="ひらがなやローマ字に変えるか、名前の一部だけで探してみてください。">
              <button type="button" className="btn main" onClick={() => set(BLANK)}>条件をリセット</button></Empty>
          : <Empty icon="note" title="まだ登録がありません" text="最初の収集が終わると、ここに並びます。" />)}
        {total > show && <button type="button" className="btn wide" disabled={!list} onClick={more}>もっと見る</button>}
      </section>
      {site.updated && <p className="note">{site.updated.replaceAll('-', '/')} 更新　毎日少しずつ増えています</p>}
    </main>
  )
}

// YouTube公式の操作用スクリプト。動画が画面に近づいた時に一度だけ読み込む
let api
const youtubeApi = () => (api ??= new Promise((ok, ng) => {
  if (window.YT?.Player) return ok(window.YT)
  window.onYouTubeIframeAPIReady = () => ok(window.YT)
  document.head.append(Object.assign(document.createElement('script'), { src: 'https://www.youtube.com/iframe_api', onerror: () => { api = null; ng() } }))
}))

// 新しい動画の一覧。UU（全部）は先頭にショートがあると外部サイトで開けないので、UULF（通常の動画だけ）を先に試す。
// どちらも開けない人は、YouTubeへのボタンだけにする。再生が許可されていない動画は、自動で次へ進む
const LISTS = ['UULF', 'UU']
function YouTube({ channel, origin }) {
  const ref = useRef(null), [n, setN] = useState(0), [video, setVideo] = useState('')
  useEffect(() => {
    if (!ref.current) return
    let live = true, skips = 0
    const now = (p) => { const v = p.getVideoData?.()?.video_id || ''; if (live && /^[\w-]{11}$/.test(v) && v !== 'videoseries') setVideo(v) }
    const empty = (p) => !p.getPlaylist?.()?.length
    const next = () => live && setN((x) => (x === n ? x + 1 : x))
    const seen = new IntersectionObserver(([x]) => {
      if (!x.isIntersecting) return
      seen.disconnect()
      youtubeApi().then((YT) => live && new YT.Player(ref.current, { events: {
        onReady: ({ target: p }) => { now(p); setTimeout(() => live && (empty(p) ? next() : now(p)), 1500) },
        onError: ({ target: p }) => { if (!live) return; if (empty(p)) next(); else if (skips++ < 10) p.nextVideo() },
        onStateChange: ({ target: p, data }) => { now(p); if (data === 1) skips = 0 },
      } })).catch(() => {})
    }, { rootMargin: '400px' })
    seen.observe(ref.current)
    return () => { live = false; seen.disconnect() }
  }, [channel, n])
  return <div className="video">
    {n < LISTS.length && <iframe key={n} ref={ref} id={`yt-${n}-${channel}`} className="yt" title="YouTubeの新しい動画" loading="lazy"
      src={`https://www.youtube-nocookie.com/embed/videoseries?list=${LISTS[n]}${channel.slice(2)}&enablejsapi=1&playsinline=1&origin=${encodeURIComponent(origin)}`}
      allow="autoplay; encrypted-media; fullscreen; picture-in-picture" referrerPolicy="strict-origin-when-cross-origin" allowFullScreen />}
    <Out className="btn wide" href={video && n < LISTS.length ? `https://www.youtube.com/watch?v=${video}` : `https://www.youtube.com/channel/${channel}`}><Icon name="video" />{video && n < LISTS.length ? 'この動画をYouTubeで見る' : 'YouTubeで見る'}</Out>
    <Out className="btn wide" href={`https://www.youtube.com/channel/${channel}/shorts`}><Icon name="video" />ショート動画をYouTubeで見る</Out>
  </div>
}

export function Artist({ data: a }) {
  const { site } = useContext(Nav)
  const [sheet, setSheet] = useState(null), [insta, setInsta] = useState(false), [every, setEvery] = useState(false)
  const fav = useFavs().includes(a.id)
  const subs = a.links.filter((l) => l.g === 'サブスク'), links = a.links.filter((l) => l.g !== 'サブスク')
  const twice = (t) => links.filter((l) => l.t === t).length > 1
  const rel = every ? a.releases : a.releases.slice(0, 12)
  const en = site.entries ?? {}
  const fix = site.form ? site.form + (en.page ? '?usp=pp_url' + [[en.kind, '載っている内容を直す'], [en.name, a.name], [en.kana, a.kana], [en.page, `${site.origin}${site.base}artist/${a.id}/`]].filter(([k, v]) => k && v).map(([k, v]) => `&${k}=${encodeURIComponent(v)}`).join('') : '') : `https://github.com/${site.repo}/issues/new?template=fix.yml&title=${encodeURIComponent(`修正・削除: ${a.name}（${a.id}）`)}`
  const e = a.embed
  return (
    <main className="page">
      <section aria-label="プロフィール" className="profile">
        <Avatar id={a.id} name={a.name} icon={a.icon} size="xl" style={{ viewTransitionName: 'hero' }} />
        {a.kana && <p className="yomi">{a.kana}</p>}
        <h1>{a.name}</h1>
        {a.aka.length > 0 && <p className="yomi aka">旧名義：{a.aka.join('、')}</p>}
        <p className="kw">{a.pref && <span><Icon name="pin" size={15} />{a.pref}出身</span>}{a.genres.map((g) => <span key={g}>{g}</span>)}</p>
      </section>
      <section aria-label="公式リンクとサブスク" className="actions">
        <div className="lead">
          <button type="button" className="btn main big" onClick={() => setSheet({ title: 'サブスクで聴く', query: a.name, links: subs })}><Icon name="phones" size={22} />サブスクで聴く</button>
          <button type="button" className="round big" aria-pressed={fav} aria-label={fav ? 'お気に入りから外す' : 'お気に入りに追加'} onClick={() => toggleFav(a.id)}><Icon name="heart" size={22} fill={fav} /></button>
        </div>
        <ul className="linkgrid">{links.map((l) => (
          <li key={l.u}><Out href={l.u} className="card linkbtn"><Icon name={ICON[l.t] ?? 'globe'} /><span><b>{l.l}</b>{(twice(l.t) || l.s[0] === '@') && <small>{l.s}</small>}</span></Out></li>))}</ul>
      </section>
      {(a.voice?.length > 0 || a.note || a.arts?.length > 0 || a.tags?.length > 0) && <section><h2>この人を知る</h2><div className="stack">
        {a.tags?.length > 0 && <div className="wraps">{a.tags.map((t) => <Link key={t} to={`?q=${encodeURIComponent(t)}`} className="chip">{t}</Link>)}</div>}
        {a.voice?.length > 0 && <dl className="card voice">{a.voice.map(([q, t]) => <div key={q}><dt>{q}</dt><dd>{t}</dd></div>)}<p className="note">本人の回答</p></dl>}
        {a.note && <div className="card voice"><p>{a.note}</p><p className="note">編集部のひとこと</p></div>}
        {a.arts?.map((x) => <Out key={x.u} href={x.u} className="card row"><Icon name="book" /><span className="grow"><b>{x.t}</b><small>{[x.m, x.y && `${x.y}年`].filter(Boolean).join(' ・ ')}</small></span><Icon name="next" /></Out>)}
      </div></section>}
      {a.units?.length > 0 && <section><h2>ほかの活動</h2><div className="stack">{a.units.map((u) => (
        <div key={u.n} className="card voice"><p><b>{u.n}</b></p>{u.d && <p>{u.d}</p>}
          <div className="wraps">{u.l.map((l) => <Out key={l.u} href={l.u} className="chip">{l.l}</Out>)}</div></div>))}</div></section>}
      {(e.spotify || e.youtube || e.instagram) && <section><h2>まずは聴いてみる</h2>
        <div className="embeds">
          {e.spotify && <iframe title="Spotifyプレーヤー" loading="lazy" height="352" src={`https://open.spotify.com/embed/artist/${e.spotify}`} allow="encrypted-media; fullscreen" />}
          {e.youtube && <YouTube key={e.youtube} channel={e.youtube} origin={site.origin} />}
          {e.instagram && (insta ? <div className="ig"><iframe title="Instagram" src={`https://www.instagram.com/${e.instagram}/embed/`} /></div>
            : <button type="button" className="btn wide" onClick={() => setInsta(true)}><Icon name="camera" />Instagramをここに表示</button>)}
        </div></section>}
      <section><div className="head"><h2>作品一覧</h2>{a.releases.length > 0 && <span className="count">{a.releases.length}作品</span>}</div>
        {a.releases.length ? <ul className="list">{rel.map((r, i) => (
          <li key={i} className="card"><div className="work"><div className="grow"><p><span className="mono">{r.y || '年不明'}</span><small>{KIND[r.k] ?? r.k}</small>{r.b && <small>{r.b} 名義</small>}</p><h3>{r.t}</h3></div>
            <button type="button" className={'btn small' + (r.l.length ? ' main' : '')} aria-label={`${r.t}をサブスクで聴く`} onClick={() => setSheet({ title: r.t, query: `${r.b ?? a.name} ${r.t}`, links: r.l })}>{r.l.length ? 'サブスク' : '探す'}</button></div>
            {r.s && <details className="songs"><summary>収録曲 {r.s.length}曲<Icon name="next" size={16} /></summary><ol>{r.s.map((t, n) => (
              <li key={n}><button type="button" aria-label={`${t}を聴く`} onClick={() => setSheet({ title: t, query: `${r.b ?? a.name} ${t}`, links: [], album: r })}><span className="mono">{n + 1}</span><span className="grow">{t}</span></button></li>))}</ol></details>}</li>))}</ul>
          : <p className="note">リリース情報はまだ集まっていません。</p>}
        {rel.length < a.releases.length && <button type="button" className="btn wide" onClick={() => setEvery(true)}>残り{a.releases.length - rel.length}作品を見る</button>}
      </section>
      <p className="note">{a.updated.replaceAll('-', '/')} 確認　<Out href={fix}>この情報を直す・消す</Out></p>
      {sheet && <Listen {...sheet} onClose={() => setSheet(null)} />}
    </main>
  )
}

export function Favorites() {
  const [all, failed] = useIndex(), ids = useFavs()
  const list = all && ids.map((i) => all.find((a) => a.i === i)).filter(Boolean)
  return (
    <main className="page"><section>
      {failed ? <p className="note">一覧を読み込めませんでした。通信を確認して、ページを開き直してください。</p>
        : !list ? <p className="note">読み込んでいます…</p>
        : list.length ? <ul className="list">{list.map((a) => <Row key={a.i} a={a} />)}</ul>
        : <Empty icon="heart" title="まだありません" text="アーティストのページでハートを押すと、ここに並びます。"><Link to="" className="btn main">さがしに行く</Link></Empty>}
      <p className="note">お気に入りは、この端末のブラウザにだけ保存されます。</p></section></main>
  )
}

export function About() {
  const { site } = useContext(Nav)
  return (
    <main className="page prose">
      <p>{site.name}は、日本のアーティストの公式サイト、SNS、YouTube、サブスクのリンクと、リリース作品をまとめる非公式のサイトです。いまはシンガーソングライターを中心に、毎日少しずつ追加しています。</p>
      <p>有名かどうかより、自分の歌を作り、歌い続けているかを大切にしています。大きく取り上げられる機会が少ない人ほど、出会える場所でありたいと考えています。</p>
      <section><h2>情報の集め方</h2><p><Out href="https://www.wikidata.org/">Wikidata</Out>と<Out href="https://musicbrainz.org/">MusicBrainz</Out>という公開データベースと、Apple Musicの公開検索から自動で集めています。載せる人は、日本語版Wikipediaの紹介文などをもとに自動で選んでいます。誤りや抜けが含まれることがあります。画像は保存せず、Spotifyなどの各サービスが公開しているものを表示しています。</p></section>
      <section id="request"><h2>掲載・修正・削除の依頼</h2>
        <p>アーティストご本人や事務所の方は、フォームから無料で依頼できます。内容を確認してから反映するので、数日かかることがあります。連絡先は公開しません。</p>
        <p className="lead"><Out className="btn main" href={site.form || `https://github.com/${site.repo}/issues/new/choose`}>掲載・修正・削除のフォームを開く</Out></p>
        {site.mail && <p>フォームが使いにくい場合は、メールでもお送りください。<br /><a href={`mailto:${site.mail}?subject=${encodeURIComponent('アーティスト図鑑について')}`}>{site.mail}</a></p>}</section>
      <section><h2>お願い</h2>
        <p>このサイトは、アーティストを応援するためのものです。気持ちよく使っていただくために、次のような内容は送らないでください。</p>
        <ul><li>誹謗中傷、嫌がらせ、脅し</li><li>なりすましや、うその情報</li><li>本人が公開していない個人情報</li><li>宣伝や営業など、サイトに関係のないもの</li></ul>
        <p>当てはまるものには返信せず、掲載もしません。悪質な場合は、記録を残したうえで、サービスの運営会社や警察などに通報・相談することがあります。</p></section>
    </main>
  )
}
export const Missing = () => (
  <main className="page"><Empty icon="search" title="ページが見つかりません" text="移動したか、掲載を終えた可能性があります。"><Link to="" className="btn main">名前でさがす</Link></Empty></main>
)
