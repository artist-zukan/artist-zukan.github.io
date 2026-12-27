import { useContext, useEffect, useMemo, useRef, useState } from 'react'
import { BASE, getIndex, indexNow } from './router.js'
import { played } from './count.js'
import qrcode from 'qrcode-generator'
import { Avatar, Icon, ICON, Link, Nav, Out, Photo, Sheet, morph, toggleFav, useFavs } from './ui.jsx'

const ROWS = ['あ', 'か', 'さ', 'た', 'な', 'は', 'ま', 'や', 'ら', 'わ', '他']
const hira = (s) => s.normalize('NFKC').toLowerCase().replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 96)).replace(/[\s・,.'’-]/g, '')
// 英字で始まる名前は、五十音の行のほかに頭文字（A〜Z）からも探せる
const initial = (a) => (a.e ??= a.n.normalize('NFKD').match(/^[^\p{L}\p{N}]*([A-Za-z])/u)?.[1].toUpperCase() ?? '')
const inRow = (a, row) => (row === '英' ? !!initial(a) : /^[A-Z]$/.test(row) ? initial(a) === row : a.w === row)
const hay = (a) => (a.h ??= [a.n, a.k, a.a, a.r, a.r.split(' ').reverse().join(' ')].map(hira).join('|'))
const talk = (a) => (a.j ??= hira(a.s ?? ''))
const key = (a) => (a.o ??= hira(a.k || a.r || a.n))
const kana = (a, b) => ROWS.indexOf(a.w) - ROWS.indexOf(b.w) || key(a).localeCompare(key(b), 'ja')
const SORTS = { new: (a, b) => b.d.localeCompare(a.d) || (b.u ?? 0) - (a.u ?? 0) || b.i - a.i, rel: (a, b) => b.y.localeCompare(a.y) || kana(a, b), kana }
const BLANK = { q: '', row: '', pref: '', genre: '', now: '', sort: 'new' }
const REGIONS = {
  '北海道・東北': ['北海道', '青森県', '岩手県', '宮城県', '秋田県', '山形県', '福島県'],
  関東: ['茨城県', '栃木県', '群馬県', '埼玉県', '千葉県', '東京都', '神奈川県'],
  中部: ['新潟県', '富山県', '石川県', '福井県', '山梨県', '長野県', '岐阜県', '静岡県', '愛知県'],
  近畿: ['三重県', '滋賀県', '京都府', '大阪府', '兵庫県', '奈良県', '和歌山県'],
  '中国・四国': ['鳥取県', '島根県', '岡山県', '広島県', '山口県', '徳島県', '香川県', '愛媛県', '高知県'],
  '九州・沖縄': ['福岡県', '佐賀県', '長崎県', '熊本県', '大分県', '宮崎県', '鹿児島県', '沖縄県'],
}
const inPlace = (p, sel) => !sel || p === sel || !!REGIONS[sel]?.includes(p)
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
    <span className="grow"><b>{a.n}</b>{a.old && <small>旧名義：{a.old.join('、')}</small>}<small>{sub(a)}</small>{hit && <small className="hit">{hit}</small>}</span><Icon name="next" />
  </Link></li>
)
// 一覧の見せ方: 名前を読む「リスト」と、写真が並ぶ「タイル」。選んだほうを、この端末で覚えておく
const Tile = ({ a }) => (
  <li><Link to={`artist/${a.i}/`} className="cube" onOpen={morph}><Avatar id={a.i} name={a.n} icon={a.v} size="cube" /><b>{a.n}</b></Link></li>
)
const keep = { get: () => { try { return localStorage.getItem('view') === 'tile' } catch { return false } }, set: (v) => { try { localStorage.setItem('view', v ? 'tile' : 'list') } catch { /* 保存できない環境 */ } } }
function useTiles(hydrating) {
  const [tiles, setTiles] = useState(() => (hydrating ? false : keep.get()))
  useEffect(() => { if (hydrating) setTiles(keep.get()) }, [])
  return [tiles, (v) => { keep.set(v); setTiles(v) }]
}
const ViewSwitch = ({ tiles, onChange }) => (
  <div className="switch" role="group" aria-label="並べ方">{[[false, 'rows', 'リスト'], [true, 'tiles', 'タイル']].map(([v, icon, label]) => (
    <button key={icon} type="button" aria-pressed={tiles === v} onClick={() => onChange(v)}><Icon name={icon} size={18} />{label}</button>))}</div>
)
const Empty = ({ icon, title, text, children }) => (
  <div className="card empty"><span className="av av-m plain"><Icon name={icon} size={26} /></span><h3>{title}</h3><p>{text}</p>{children}</div>
)

function useIndex() {
  const [all, setAll] = useState(null), [failed, setFailed] = useState(false)
  useEffect(() => { let on = true; getIndex().then((v) => on && setAll(v), () => on && setFailed(true)); return () => { on = false } }, [])
  return [all ?? null, failed]
}

/** 作品や曲に関わった人。名前を押すと、その人が関わったほかの作品のある人を探せる。 */
const Credits = ({ c }) => c?.length > 0 && <dl className="credit">{c.map(([k, names]) => <div key={k}><dt>{k}</dt><dd>{names.map((n, i) => (
  <span key={n}>{i > 0 && '、'}{n.length <= 30 ? <Link to={`?q=${encodeURIComponent(n)}`}>{n}</Link> : n}</span>))}</dd></div>)}</dl>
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

const TICKETS = [['イープラス', 'https://eplus.jp/sf/search?keyword='], ['チケットぴあ', 'https://t.pia.jp/pia/search_all.do?kw='], ['ローチケ', 'https://l-tike.com/search/?keyword=']]
const when = (d) => `${+d.slice(0, 4)}年${+d.slice(5, 7)}月${+d.slice(8)}日（${'日月火水木金土'[new Date(d + 'T00:00:00Z').getUTCDay()]}）`
/** 1つの予定。会場の住所、地図、ライブハウスのサイトへ飛べる。 */
function Gig({ g, who }) {
  const [today, setToday] = useState(false)
  useEffect(() => setToday(new Date(Date.now() + 9 * 36e5).toISOString().slice(0, 10) === g.d), [g.d])
  return (
    <li className="card gig"><p><span className="mono">{when(g.d)}</span>{today && <b className="now">きょう</b>}</p>
      {who && <p><Link to={`artist/${g.i}/`} onOpen={morph}><b>{g.n}</b></Link></p>}<h3>{g.t}</h3>
      {g.m && <p className="note">{g.m}</p>}
      <p className="hall"><Icon name="pin" size={16} /><span>{g.v ? <><b>{[g.p, g.v].filter(Boolean).join(' ')}</b>{g.ad && <small>{g.ad}</small>}</> : '会場は公式の案内で確かめてください'}</span></p>
      <div className="wraps">{g.u && <Out href={g.u} className="chip go">チケット・詳細</Out>}
        {g.v && <Out href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent([g.v, g.ad || g.p].filter(Boolean).join(' '))}`} className="chip">地図</Out>}
        {g.vu && <Out href={g.vu} className="chip">ライブハウスのサイト</Out>}</div></li>
  )
}

/** ライブの予定、いまの活動の形、チケット探し。予定が登録されていない人は、探す入口だけ出す。 */
function Live({ a }) {
  const [sheet, setSheet] = useState(false), l = a.live
  const x = a.links.find((v) => v.t === 'x')
  return (
    <section><h2>ライブ</h2><div className="stack">
      {l.style && <div className="card voice"><p><b>いまの活動</b><br />{l.style}</p></div>}
      {l.st?.map((x) => <Out key={x.u + x.w} href={x.u || undefined} className="card row"><Icon name="video" /><span className="grow"><b>{x.a}で配信</b><small>{x.w || '時間は本人の告知で確かめてください'}</small></span>{x.u && <Icon name="next" />}</Out>)}
      {l.ev?.length > 0 && <ul className="list">{l.ev.map((g) => <Gig key={g.d + g.t} g={g} />)}</ul>}
      {l.page && <Out href={l.page} className="btn wide"><Icon name="clock" />{/^https:\/\/x\.com\//.test(l.page) ? '最新の告知を本人のXで見る' : '公式のライブ予定を見る'}</Out>}
      <button type="button" className="btn wide" onClick={() => setSheet(true)}><Icon name="ticket" />チケットをさがす</button>
      {l.c && <p className="note">{l.c.replaceAll('-', '/')} に確認。日時や会場は変わることがあるので、出かける前に公式の案内を確かめてください。</p>}
    </div>
    {sheet && <Sheet title="チケットをさがす" onClose={() => setSheet(false)}>
      <p className="note">「{a.name}」の検索結果を開きます。同じ名前の別の人が出ることもあります。小さなライブや路上ライブは、本人のSNSがいちばん早くて確かです。</p>
      <ul className="stack">{x && <li><Out href={x.u} className="btn main wide">本人のXで最新の告知を見る</Out></li>}{TICKETS.map(([n, u]) => <li key={n}><Out href={u + encodeURIComponent(a.name)} className="btn wide">{n}</Out></li>)}
        <li><Out href={`https://www.google.com/search?q=${encodeURIComponent(`${a.name} ライブ チケット`)}`} className="btn wide">Googleでさがす</Out></li></ul></Sheet>}
    </section>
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
  const [show, setShow] = useState(60), { items, months, month } = data
  useEffect(() => setShow(60), [month])
  const days = [], years = [...new Set(months.map((m) => m.slice(0, 4)))], y = month?.slice(0, 4) ?? years[0]
  for (const r of items.slice(0, show)) (days.at(-1)?.[0] === r.d ? days.at(-1) : days[days.push([r.d, []]) - 1])[1].push(r)
  const k = months.indexOf(month), older = months[month ? k + 1 : 4]
  const label = (m) => `${+m.slice(0, 4)}年${+m.slice(5)}月`
  return (
    <main className="page">
      <nav aria-label="月を選ぶ" className="filters">
        <div className="chips"><Link to="new/" className="chip" aria-current={month ? undefined : 'page'}>最近4か月</Link>{years.map((x) => (
          <Link key={x} to={`new/${months.find((m) => m.startsWith(x))}/`} className="chip" aria-current={month && x === y ? 'page' : undefined}>{x}年</Link>))}</div>
        <div className="chips">{months.filter((m) => m.startsWith(y)).map((m) => (
          <Link key={m} to={`new/${m}/`} className="chip" aria-current={m === month ? 'page' : undefined}>{+m.slice(5)}月</Link>))}</div></nav>
      <section>
        {month && <div className="head"><h2>{label(month)}の作品</h2><span className="count">{items.length}作品</span></div>}
        {items.length ? days.map(([d, rs]) => <div key={d}><h2 className="day">{d.slice(0, 4)}年{day(d)}</h2><NewsList items={rs} /></div>)
          : <Empty icon="note" title="新作はまだありません" text="見つかりしだい、ここに並びます。" />}
        {items.length > show ? <button type="button" className="btn wide more" onClick={() => setShow(show + 60)}>もっと見る（残り{items.length - show}作品）</button>
          : older ? <Link to={`new/${older}/`} className="btn wide more">{label(older)}の作品へ</Link> : <Link to="years/" className="btn wide more">もっと前は、音楽年表へ</Link>}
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
      {d.m && <><h3>ドラマ・映画・CMと歌</h3><ul className="list">{d.m.map((m) => (
        <li key={m.w + m.t} className="card tie"><p className="tie-w"><small>{m.k}</small><b>{/^(CM|スポーツ|合唱)$/.test(m.k) ? m.w : `「${m.w}」`}</b></p>
          {m.p && <p className="tie-p">{m.p}</p>}
          {m.t && <div className="tie-s">{m.i ? <Link to={`artist/${m.i}/`} onOpen={morph}><Avatar id={m.i} name={who[m.i][0]} icon={who[m.i][1]} size="s" />
            <span className="grow"><b>{m.t}</b><small>{who[m.i][0]}</small></span></Link>
            : <><span className="av av-s plain"><Icon name="note" size={18} /></span><span className="grow"><b>{m.t}</b><small>{m.n}</small></span></>}
            <button type="button" className="btn small main" aria-label={`${m.t}をサブスクで聴く`} onClick={() => play({ title: m.t, query: `${m.n} ${m.t}`, links: m.l })}>聴く</button></div>}
          <p className="note">{m.o}</p></li>))}</ul></>}
      {d.h.length > 0 && (d.e || d.m) && <h3>この年の歌</h3>}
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
  useEffect(() => { if (hydrating) setY(yearOf(data)) }, [])
  useEffect(() => {
    for (const on of document.querySelectorAll('.chips [aria-current], .chips [aria-pressed=true]')) on.parentElement.scrollLeft = on.offsetLeft - (on.parentElement.clientWidth - on.offsetWidth) / 2      // 選んでいるものを見える位置に
  }, [y])
  const pick = (v) => { history.replaceState(history.state, '', location.pathname + (v ? `?y=${v}` : '')); setY(v) }
  const note = <p className="note">歌は、よく知られたものから編集部が選んでいます。売上の順位ではありません。年は発売された年で、図鑑に載っている人の、集まっているデータの範囲です。できごとやブーム、ドラマなどの紹介も、編集部がまとめたものです。</p>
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

// ライブハウス図鑑とのつながり。番号ごとに、歌ったお店（hall は livehouse/halls.js の id）
const STAGES = { 100: [{ hall: 'koenji-high', name: '高円寺HIGH', date: '2026年12月23日', title: 'ワンマンライブ「uta no yukue」' }] }

export function Home({ data, hydrating }) {
  const { site } = useContext(Nav)
  const [loaded, failed] = useIndex()
  const all = loaded ?? (hydrating ? null : indexNow() ?? null)
  const [f, setF] = useState(() => (hydrating ? BLANK : fromURL()))
  const [tiles, setTiles] = useTiles(hydrating)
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
  const [gigs, setGigs] = useState(false)
  const latin = /^[A-Z]$/.test(f.row)
  const filtering = !!(f.q || f.row || f.pref || f.genre || f.now)
  const list = useMemo(() => {
    if (!all) return null
    const q = hira(f.q)
    return all.filter((a) => (!f.row || inRow(a, f.row)) && inPlace(a.p, f.pref) && (!f.genre || a.g.includes(f.genre)) && (!f.now || a.u) && (!q || hay(a).includes(q) || talk(a).includes(q)))
      .sort((a, b) => (q ? hay(b).includes(q) - hay(a).includes(q) : 0) || SORTS[f.sort](a, b))
  }, [all, f])
  const today = new Intl.DateTimeFormat('ja-JP', { timeZone: 'Asia/Tokyo', month: '2-digit', day: '2-digit' }).format(new Date()).replace('/', '-')
  const bday = useMemo(() => (all ? all.filter((a) => a.b === today) : []), [all, today])
  const soon = useMemo(() => {     // この先7日のお誕生日（日本時間）
    if (!all) return []
    const md = (n) => new Intl.DateTimeFormat('ja-JP', { timeZone: 'Asia/Tokyo', month: '2-digit', day: '2-digit' }).format(new Date(Date.now() + n * 864e5)).replace('/', '-')
    const days = [1, 2, 3, 4, 5, 6, 7].map(md)
    return all.filter((a) => days.includes(a.b)).sort((x, y) => days.indexOf(x.b) - days.indexOf(y.b))
  }, [all, today])
  const rows = list ?? (filtering || f.sort !== 'new' ? [] : data.list)
  const total = list ? list.length : data.total
  const shown = tiles ? show * 1.5 : show
  return (
    <main className="page">
      <form role="search" className="searchbar" onSubmit={(e) => { e.preventDefault(); document.activeElement?.blur() }}>
        <input type="search" aria-label="名前やキーワードで検索" placeholder="名前やキーワード（例：路上ライブ）" autoComplete="off" enterKeyHint="search"
          value={f.q} onChange={(e) => set({ q: e.target.value })} />
        {f.q && <button type="button" className="clear" aria-label="入力を消す" onMouseDown={(e) => e.preventDefault()} onClick={(e) => { set({ q: '' }); e.currentTarget.closest('form').querySelector('input').focus() }}><Icon name="close" /></button>}
        <button type="submit" className="round main" aria-label="検索する"><Icon name="search" /></button>
      </form>
      <section aria-label="絞り込み" className="filters">
        <div className="chips" role="group" aria-label="頭文字">
          {['', ...ROWS].map((r) => (
            <button key={r} type="button" className="chip" aria-pressed={f.row === r} onClick={() => set({ row: r })}>{r === '' ? 'すべて' : r === '他' ? 'その他' : r + '行'}</button>
          ))}
          <button type="button" className="chip" aria-pressed={f.row === '英' || latin} aria-expanded={f.row === '英' || latin} onClick={() => set({ row: '英' })}>A–Z</button>
        </div>
        {(f.row === '英' || latin) && <div className="chips" role="group" aria-label="英字の頭文字">
          {[...'ABCDEFGHIJKLMNOPQRSTUVWXYZ'].filter((c) => !all || c === f.row || all.some((a) => initial(a) === c)).map((c) => (
            <button key={c} type="button" className="chip" aria-label={`${c}で始まる名前`} aria-pressed={f.row === c} onClick={() => set({ row: f.row === c ? '英' : c })}>{c}</button>))}</div>}
        <div className="selects">
          {site.genres.length > 1 && <select aria-label="ジャンル" value={f.genre} onChange={(e) => set({ genre: e.target.value })}>
            <option value="">ジャンル：すべて</option>{site.genres.map((g) => <option key={g.key} value={g.key}>{g.label}</option>)}</select>}
          <select aria-label="出身地" value={f.pref} onChange={(e) => set({ pref: e.target.value })}>
            <option value="">出身地：全国</option>{Object.entries(REGIONS).map(([r, ps]) => {
              const here = data.prefs.filter(([p]) => ps.includes(p)), n = here.reduce((t, [, c]) => t + c, 0)
              return n > 0 && <optgroup key={r} label={r}><option value={r}>{r}すべて（{n}）</option>{here.map(([p, c]) => <option key={p} value={p}>{p}（{c}）</option>)}</optgroup>
            })}</select>
          <select aria-label="活動" value={f.now} onChange={(e) => set({ now: e.target.value })}>
            <option value="">活動：すべて</option><option value="1">いま活動中</option></select>
          <select aria-label="並び順" value={f.sort} onChange={(e) => set({ sort: e.target.value })}>
            <option value="new">並び：新着順</option><option value="rel">並び：最新作順</option><option value="kana">並び：五十音順</option></select>
        </div>
      </section>
      {data.tags?.length > 0 && <section aria-label="キーワード" className="kw"><h2>キーワードでさがす</h2>
        <div className="chips">{data.tags.map((t) => <button key={t} type="button" className="chip" aria-pressed={f.q === t} onClick={() => set({ ...BLANK, sort: f.sort, q: f.q === t ? '' : t })}>{t}</button>)}</div></section>}
      {!filtering && data.total > 0 && <>
        {bday.length > 0 && <section className="bday"><div className="head"><h2>今日がお誕生日 🎂</h2><span className="count">{+today.slice(0, 2)}月{+today.slice(3)}日</span></div>
          <p className="note intro">おめでとうございます！ みんなでお祝いしましょう 🎉</p>
          <ul className="list">{bday.map((a) => (
            <li key={a.i}><Link to={`artist/${a.i}/`} className="card row" onOpen={morph}><Avatar id={a.i} name={a.n} icon={a.v} size="m" />
              <span className="grow"><b>{a.n}</b><small>{a.p}</small></span><Icon name="next" /></Link></li>))}</ul></section>}
        {soon.length > 0 && <section className="bday"><div className="head"><h2>もうすぐお誕生日</h2><span className="count">この先1週間</span></div>
          <ul className="list">{soon.map((a) => (
            <li key={a.i}><Link to={`artist/${a.i}/`} className="card row" onOpen={morph}><Avatar id={a.i} name={a.n} icon={a.v} size="m" />
              <span className="grow"><b>{a.n}</b><small>{+a.b.slice(0, 2)}月{+a.b.slice(3)}日</small></span><Icon name="next" /></Link></li>))}</ul></section>}
        {data.faces?.length > 0 && <section><div className="head"><h2>クローズアップ</h2><span className="count">日替わり</span></div>
          <p className="note intro">自分の歌を作り、歌い続けている人たち。まだ知らない歌に出会えるかもしれません。</p>
          <ul className="list">{data.faces.map((a) => (
            <li key={a.i}><Link to={`artist/${a.i}/`} className="card row" onOpen={morph}><Avatar id={a.i} name={a.n} icon={a.v} size="m" />
              <span className="grow"><b>{a.n}</b><small>{a.t}</small></span><Icon name="next" /></Link></li>))}</ul></section>}
        {data.gigs?.length > 0 && <section><div className="head"><h2>これからのライブ</h2><span className="count">{data.gigs.length}件</span></div>
          <ul className="list">{data.gigs.slice(0, gigs ? 60 : 4).map((g) => <Gig key={g.i + g.d + g.t} g={g} who />)}</ul>
          {!gigs && data.gigs.length > 4 && <button type="button" className="btn wide" onClick={() => setGigs(true)}>ほかのライブも見る</button>}</section>}
        {site.form && <section className="card join"><div className="grow"><h2>歌を作っている方へ</h2><p>有名かどうかは関係ありません。名前とリンクを送るだけで、無料で載せられます。グッズや通販のページ、ライブの予定もどうぞ。</p></div><Apply>掲載を申し込む</Apply></section>}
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
        <div className="head"><h2>{filtering ? '見つかった人' : 'アーティスト一覧'} <span className="count" aria-live="polite">{total}組</span></h2><ViewSwitch tiles={tiles} onChange={setTiles} /></div>
        {tiles ? <ul className="cubes">{rows.slice(0, shown).map((a) => <Tile key={a.i} a={a} />)}</ul> : <ul className="list">{rows.slice(0, show).map((a) => <Row key={a.i} a={a} hit={f.q && talk(a).includes(hira(f.q)) ? a.t?.join('・') || 'この人の記事・言葉・クレジットに一致' : a.t?.join('・')} />)}</ul>}
        {!list && !rows.length && data.total > 0 && <p className="note">{failed ? '一覧を読み込めませんでした。通信を確認して、ページを開き直してください。' : '読み込んでいます…'}</p>}
        {list && !list.length && (filtering
          ? <Empty icon="search" title="見つかりませんでした" text="ひらがなやローマ字に変えるか、名前の一部だけで探してみてください。">
              <button type="button" className="btn main" onClick={() => set(BLANK)}>条件をリセット</button></Empty>
          : <Empty icon="note" title="まだ登録がありません" text="最初の収集が終わると、ここに並びます。" />)}
        {total > shown && <button type="button" className="btn wide" disabled={!list} onClick={more}>もっと見る</button>}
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

const Apply = ({ children }) => {
  const { site } = useContext(Nav)
  return site.entries?.link ? <Link to="request/" className="btn main">{children}</Link> : <Out className="btn main" href={site.form}>{children}</Out>
}
const KINDS = ['新しく載せる', '載っている内容を直す', '掲載をやめる（削除）']
/** 入力した内容を書き込んだ状態でGoogleフォームを開くURL。 */
const formUrl = (site, v) => {
  const q = new URLSearchParams({ usp: 'pp_url' })
  for (const k in v) if (v[k] && site.entries?.[k]) q.set(site.entries[k], v[k])
  return `${site.form}?${q}`
}
const toUrl = (s) => { const t = s.trim(); return !t ? '' : /^https?:\/\//i.test(t) ? t : /^[\w-]+(\.[\w-]+)+(\/|$)/.test(t) ? 'https://' + t : null }

/** 申し込みの前半。リンクは＋で好きなだけ足せる。連絡先と同意は、次に開くGoogleフォームで入力する。 */
export function Request() {
  const { site } = useContext(Nav), keys = useRef(3), last = useRef(null)
  const [f, setF] = useState({ kind: KINDS[0], name: '', kana: '', pref: '', page: '' })
  const [links, setLinks] = useState([{ k: 0, v: '' }, { k: 1, v: '' }, { k: 2, v: '' }])
  useEffect(() => {
    const q = new URLSearchParams(location.search), id = q.get('id')
    if (/^\d+$/.test(id ?? '')) setF((x) => ({ ...x, kind: KINDS[1], name: q.get('name') ?? '', kana: q.get('kana') ?? '', page: `${site.origin}${site.base}artist/${id}/` }))
  }, [site])
  const [shop, setShop] = useState(''), [gig, setGig] = useState(''), [cast, setCast] = useState({ u: '', w: '' })
  const put = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const edit = (k, v) => setLinks((ls) => ls.map((l) => (l.k === k ? { ...l, v } : l)))
  const add = (vs = ['']) => { setLinks((ls) => [...ls, ...vs.map((v) => ({ k: keys.current++, v }))]); setTimeout(() => last.current?.focus(), 0) }
  const paste = (k) => (e) => {       // まとめて貼ったら、1つずつの欄に分ける
    const vs = e.clipboardData.getData('text').split(/\s+/).filter(Boolean)
    if (vs.length < 2) return
    e.preventDefault()
    setLinks((ls) => { const free = [...vs], out = ls.map((l) => ((l.k === k || (!l.v && ls.indexOf(l) > ls.findIndex((x) => x.k === k))) && free.length ? { ...l, v: free.shift() } : l)); return [...out, ...free.map((v) => ({ k: keys.current++, v }))] })
  }
  const stop = f.kind === KINDS[2], urls = links.map((l) => toUrl(l.v)), bad = [...urls, toUrl(shop), toUrl(gig), toUrl(cast.u)].includes(null)
  const lack = !f.name.trim() || !f.kana.trim() ? 'アーティスト名とよみがなを入れてください。' : f.kind === KINDS[0] && !urls.some(Boolean) ? 'リンクを1つ以上入れてください。'
    : f.kind !== KINDS[0] && !f.page.trim() ? '掲載ページのURLを入れてください。' : bad && !stop ? '赤い欄のURLを確かめてください。' : ''
  const href = formUrl(site, { ...f, page: f.kind === KINDS[0] ? '' : f.page, link: stop ? '' : [...new Set(urls.filter(Boolean)), toUrl(shop) && `グッズ ${toUrl(shop)}`, toUrl(gig) && `ライブ ${toUrl(gig)}`, toUrl(cast.u) && `配信 ${toUrl(cast.u)} ${cast.w.trim()}`.trim()].filter(Boolean).join('\n') })
  return (
    <main className="page prose">
      <form className="ask" onSubmit={(e) => e.preventDefault()}>
        <fieldset><legend>依頼の内容</legend><div className="wraps">{KINDS.map((k) => (
          <button key={k} type="button" className="chip" aria-pressed={f.kind === k} onClick={() => setF({ ...f, kind: k })}>{k}</button>))}</div></fieldset>
        {f.kind !== KINDS[0] && <label>掲載ページのURL<input type="url" inputMode="url" value={f.page} onChange={put('page')} placeholder={`${site.origin}${site.base}artist/…`} /></label>}
        <label>アーティスト名<input value={f.name} onChange={put('name')} autoComplete="off" /></label>
        <label>よみがな（ひらがな）<input value={f.kana} onChange={put('kana')} autoComplete="off" /></label>
        {!stop && <><label>出身の都道府県<small>公開してよい方だけ</small><input value={f.pref} onChange={put('pref')} autoComplete="off" /></label>
          <fieldset><legend>リンク</legend><p className="note">公式サイト、X、Instagram、YouTube、Spotify、Apple Musicなど。1つの欄に1つずつ入れてください。</p>
            <ul className="urls">{links.map((l, i) => (
              <li key={l.k}><input ref={i === links.length - 1 ? last : null} type="url" inputMode="url" autoCapitalize="none" aria-label={`リンク${i + 1}`} aria-invalid={toUrl(l.v) === null} placeholder="https://"
                value={l.v} onChange={(e) => edit(l.k, e.target.value)} onPaste={paste(l.k)} />
                {links.length > 1 && <button type="button" className="round" aria-label={`リンク${i + 1}の欄を消す`} onClick={() => setLinks(links.filter((x) => x.k !== l.k))}><Icon name="close" /></button>}</li>))}</ul>
            <button type="button" className="btn wide" onClick={() => add()}><Icon name="plus" />リンクの欄を足す</button></fieldset>
          <label>グッズ・通販のページ<small>BASE、STORES、SUZURI、BOOTHなど。なければ空のままで</small><input type="url" inputMode="url" autoCapitalize="none" aria-invalid={toUrl(shop) === null} placeholder="https://" value={shop} onChange={(e) => setShop(e.target.value)} /></label>
          <label>ライブの予定・チケットのページ<small>なければ空のままで</small><input type="url" inputMode="url" autoCapitalize="none" aria-invalid={toUrl(gig) === null} placeholder="https://" value={gig} onChange={(e) => setGig(e.target.value)} /></label>
          <label>配信アプリのページ<small>SHOWROOM、17LIVE、Pococha、ツイキャス、TikTokなど。なければ空のままで</small><input type="url" inputMode="url" autoCapitalize="none" aria-invalid={toUrl(cast.u) === null} placeholder="https://" value={cast.u} onChange={(e) => setCast({ ...cast, u: e.target.value })} /></label>
          {cast.u && <label>いつ配信していますか<input value={cast.w} maxLength={60} placeholder="例：毎週水曜 21時ごろ" onChange={(e) => setCast({ ...cast, w: e.target.value })} /></label>}</>}
        <div><p className="note">次に開くGoogleフォームに、ここまでの内容が入っています。連絡先と公開への同意を入れて、送信してください。まだ送信されていません。</p>
          {lack ? <button type="button" className="btn main big wide" disabled>{lack}</button> : <Out className="btn main big wide" href={href}>続きを入力する</Out>}</div>
      </form>
    </main>
  )
}

export function Artist({ data: a }) {
  const { site } = useContext(Nav)
  const [sheet, setSheet] = useState(null), [insta, setInsta] = useState(false), [every, setEvery] = useState(false), [ties, setTies] = useState(false), [big, setBig] = useState(false)
  const fav = useFavs().includes(a.id)
  const subs = a.links.filter((l) => l.g === 'サブスク'), links = a.links.filter((l) => l.g !== 'サブスク')
  const twice = (t) => links.filter((l) => l.t === t).length > 1
  const rel = every ? a.releases : a.releases.slice(0, 12)
  const en = site.entries ?? {}
  const fix = site.entries?.link ? `${site.base}request/?${new URLSearchParams({ id: a.id, name: a.name, kana: a.kana })}`
    : formUrl(site, { kind: KINDS[1], name: a.name, kana: a.kana, page: `${site.origin}${site.base}artist/${a.id}/` })
  const e = a.embed
  return (
    <main className="page">
      <section aria-label="プロフィール" className="profile">
        {a.icon ? <button type="button" className="zoom" aria-label={`${a.name}の画像を大きく見る`} onClick={() => setBig(true)}><Avatar id={a.id} name={a.name} icon={a.icon} size="xl" style={{ viewTransitionName: 'hero' }} /></button> : <Avatar id={a.id} name={a.name} icon={a.icon} size="xl" style={{ viewTransitionName: 'hero' }} />}
        {a.kana && <p className="yomi">{a.kana}</p>}
        <h1>{a.name}</h1>
        {a.aka.length > 0 && <p className="yomi aka">旧名義：{a.aka.join('、')}</p>}
        {a.roles?.length > 0 && <p className="roles">{a.roles.join(' ・ ')}</p>}{a.craft && <p className="roles">{a.craft}</p>}
        <p className="kw">{a.pref && <span><Icon name="pin" size={15} />{a.pref}出身</span>}{a.genres.map((g) => <span key={g}>{g}</span>)}</p>
        {a.intro && <p className="intro">{a.intro}</p>}
      </section>
      <section aria-label="公式リンクとサブスク" className="actions">
        <div className="lead">
          <button type="button" className="btn main big" onClick={() => setSheet({ title: 'サブスクで聴く', query: a.name, links: subs })}><Icon name="phones" size={22} />サブスクで聴く</button>
          <button type="button" className="round big" aria-pressed={fav} aria-label={fav ? 'お気に入りから外す' : 'お気に入りに追加'} onClick={() => toggleFav(a.id)}><Icon name="heart" size={22} fill={fav} /></button>
        </div>
        <ul className="linkgrid">{links.map((l) => (
          <li key={l.u}><Out href={l.u} className="card linkbtn"><Icon name={ICON[l.t] ?? 'globe'} /><span><b>{l.l}</b>{(twice(l.t) || l.s[0] === '@') && <small>{l.s}</small>}</span></Out></li>))}</ul>
      </section>
      {a.live && <Live a={a} />}
      {a.radio?.length > 0 && <section><h2>ラジオ</h2><div className="stack">{a.radio.map((x) => (
        <div key={x.t} className="card voice"><p><b>{x.t}</b></p><p>{[x.s, x.w].filter(Boolean).join('　')}</p>
          <div className="wraps">{x.r && <Out href={`https://radiko.jp/#!/search/live?key=${encodeURIComponent(x.t)}&filter=&start_day=&end_day=&region_id=all&page_idx=0`} className="chip">radikoで番組をさがす</Out>}
            {x.r && <Out href={`https://radiko.jp/#!/search/timeshift?key=${encodeURIComponent(x.t)}&filter=&start_day=&end_day=&region_id=all&page_idx=0`} className="chip">過去1週間の放送</Out>}
            {x.r && <Out href={x.r} className="chip">放送局を開く</Out>}{x.u && <Out href={x.u} className="chip">番組のページ</Out>}</div></div>))}
        <p className="note">radikoは、放送地域の外ではプレミアム会員で聴けます。過去1週間の放送は、タイムフリーで聴けます。</p></div></section>}
      {(a.voice?.length > 0 || a.note || a.arts?.length > 0 || a.tags?.length > 0) && <section><h2>この人を知る</h2><div className="stack">
        {a.tags?.length > 0 && <div className="wraps">{a.tags.map((t) => <Link key={t} to={`?q=${encodeURIComponent(t)}`} className="chip">{t}</Link>)}</div>}
        {a.voice?.length > 0 && <dl className="card voice">{a.voice.map(([q, t]) => <div key={q}><dt>{q}</dt><dd>{t}</dd></div>)}<p className="note">本人の回答</p></dl>}
        {a.note && <div className="card voice"><p>{a.note}</p><p className="note">編集部のひとこと</p></div>}
        {a.arts?.map((x) => <Out key={x.u} href={x.u} className="card row"><Icon name="book" /><span className="grow"><b>{x.t}</b><small>{[x.m, x.y && `${x.y}年`].filter(Boolean).join(' ・ ')}</small></span><Icon name="next" /></Out>)}
      </div></section>}
      {STAGES[a.id] && <section><h2>歌った場所</h2><div className="stack">{STAGES[a.id].map((x) => (
        <a key={x.hall + x.date} href={`${BASE}livehouse/#${x.hall}`} className="card row"><Icon name="pin" /><span className="grow"><b>{x.name}</b><small>{x.date}　{x.title}</small></span><Icon name="next" /></a>))}</div></section>}
      {a.units?.length > 0 && <section><h2>つながり</h2><div className="stack">{(ties ? a.units : a.units.slice(0, 6)).map((u) => (u.p && !u.l.length
        ? <Link key={u.n} to={`artist/${u.p}/`} className="card row" onOpen={morph}><Avatar id={u.p} name={u.n} icon="" size="s" /><span className="grow"><b>{u.n}</b><small>{u.d}</small></span><Icon name="next" /></Link>
        : <div key={u.n} className="card voice"><p><b>{u.n}</b></p>{u.d && <p>{u.d}</p>}
          <div className="wraps">{u.p && <Link to={`artist/${u.p}/`} className="chip" onOpen={morph}>{u.n}のページへ</Link>}{u.l.map((l) => <Out key={l.u} href={l.u} className="chip">{l.l}</Out>)}</div></div>))}{!ties && a.units.length > 6 && <button type="button" className="btn wide" onClick={() => setTies(true)}>残り{a.units.length - 6}組を見る</button>}</div></section>}
      {(e.spotify || e.youtube || e.instagram || a.videos?.length > 0) && <section><h2>まずは聴いてみる</h2>
        <div className="embeds">
          {a.videos?.length > 0 && <div className="video"><YouTubeQueue ids={a.videos.map((x) => x.v)} />
            {a.videos.length > 1 && <p className="note">続けて再生：{a.videos.slice(0, 2).map((x) => x.t).filter(Boolean).join(' → ')}</p>}</div>}
          {e.spotify && <iframe title="Spotifyプレーヤー" loading="lazy" height="352" src={`https://open.spotify.com/embed/artist/${e.spotify}`} allow="encrypted-media; fullscreen" />}
          {e.youtube && <YouTube key={e.youtube} channel={e.youtube} origin={site.origin} />}
          {e.instagram && (insta ? <div className="ig"><iframe title="Instagram" src={`https://www.instagram.com/${e.instagram}/embed/`} /></div>
            : <button type="button" className="btn wide" onClick={() => setInsta(true)}><Icon name="camera" />Instagramをここに表示</button>)}
        </div></section>}
      <section><div className="head"><h2>作品一覧</h2>{a.releases.length > 0 && <span className="count">{a.releases.length}作品</span>}</div>
        {a.releases.length ? <ul className="list">{rel.map((r, i) => (
          <li key={i} className="card"><div className="work"><div className="grow"><p><span className="mono">{r.y || '年不明'}</span><small>{KIND[r.k] ?? r.k}</small>{r.b && <small>{r.b} 名義</small>}</p><h3>{r.t}</h3>{r.tu && <p className="tu">{r.tu}</p>}</div>
            <button type="button" className={'btn small' + (r.l.length || r.a ? ' main' : '')} aria-label={`${r.t}をサブスクで聴く`} onClick={() => setSheet({ title: r.t, query: `${r.b ?? a.name} ${r.t}`, links: r.l, album: r.a })}>{r.l.length || r.a ? 'サブスク' : '探す'}</button></div>
            <Credits c={r.c} />
            {r.s && <details className="songs"><summary>収録曲 {r.s.length}曲<Icon name="next" size={16} /></summary><ol>{r.s.map((t, n) => (
              <li key={n}><button type="button" aria-label={`${t}を聴く`} onClick={() => setSheet({ title: t, query: `${r.b ?? a.name} ${t}`, links: [], album: r })}><span className="mono">{n + 1}</span><span className="grow">{t}</span></button><Credits c={r.sc?.[n]} /></li>))}</ol></details>}</li>))}</ul>
          : <p className="note">リリース情報はまだ集まっていません。</p>}
        {rel.length < a.releases.length && <button type="button" className="btn wide" onClick={() => setEvery(true)}>残り{a.releases.length - rel.length}作品を見る</button>}
      </section>
      {a.guest?.length > 0 && <section><h2>参加・提供した曲</h2><ul className="list">{a.guest.map((x) => (
        <li key={x.t} className="card"><div className="work"><div className="grow"><p>{(x.d || x.y) && <span className="mono">{x.d ? `${x.d.replaceAll('-', '/')} 発売` : x.y}</span>}<small>{x.k}</small>{x.r && <small>{x.r}</small>}</p><h3>{x.t}</h3><small>{x.b}</small>{x.o && <p className="tu">{x.o}</p>}</div>
          <button type="button" className="btn small main" aria-label={`${x.t}をサブスクで聴く`} onClick={() => setSheet({ title: x.t, query: `${x.b.replace(/（.*/, '')} ${x.t.replace(/\s*feat.*/i, '')}`, links: x.u ? [{ t: 'youtube', l: 'YouTube', u: x.u }] : [] })}>聴く</button></div></li>))}</ul></section>}
      {a.only?.length > 0 && <section><h2>ここだけで聴ける曲</h2><div className="stack">{a.only.map((x) => <Out key={x.u} href={x.u} className="card row"><Icon name="video" /><span className="grow"><b>{x.t}</b><small>{[x.w, x.y && `${x.y}年`].filter(Boolean).join(' ・ ')}</small></span><Icon name="next" /></Out>)}</div></section>}
      {a.related?.length > 0 && <section><h2>関連する動画</h2><p className="note">本人以外の方が作った動画や、本人の曲にまつわる動画です。</p><div className="stack">{a.related.map((x) => (
        <Out key={x.v} href={`https://www.youtube.com/watch?v=${x.v}`} className="card row"><img className="thumb" src={`https://i.ytimg.com/vi/${x.v}/mqdefault.jpg`} alt="" loading="lazy" width="96" height="54" />
          <span className="grow"><b>{x.t || 'YouTubeの動画'}</b><small>{[x.c, x.n].filter(Boolean).join(' ・ ')}</small></span><Icon name="next" /></Out>))}</div></section>}
      <PageQR id={a.id} name={a.name} />
      <p className="note">{a.updated.replaceAll('-', '/')} 確認　{site.entries?.link ? <a href={fix}>この情報を直す・消す</a> : <Out href={fix}>この情報を直す・消す</Out>}</p>
      {big && <Photo src={a.icon} name={a.name} onClose={() => setBig(false)} />}
      {sheet && <Listen {...sheet} onClose={() => setSheet(null)} />}
    </main>
  )
}

export function Favorites({ hydrating }) {
  const [tiles, setTiles] = useTiles(hydrating)
  const [all, failed] = useIndex(), ids = useFavs()
  const list = all && ids.map((i) => all.find((a) => a.i === i)).filter(Boolean)
  return (
    <main className="page"><section>
      {failed ? <p className="note">一覧を読み込めませんでした。通信を確認して、ページを開き直してください。</p>
        : !list ? <p className="note">読み込んでいます…</p>
        : list.length ? <><div className="head"><span className="count">{list.length}組</span><ViewSwitch tiles={tiles} onChange={setTiles} /></div>
          {tiles ? <ul className="cubes">{list.map((a) => <Tile key={a.i} a={a} />)}</ul> : <ul className="list">{list.map((a) => <Row key={a.i} a={a} />)}</ul>}</>
        : <Empty icon="heart" title="まだありません" text="アーティストのページでハートを押すと、ここに並びます。"><Link to="" className="btn main">さがしに行く</Link></Empty>}
      <p className="note">お気に入りは、この端末のブラウザにだけ保存されます。</p></section></main>
  )
}

// 上はふつうの問い合わせ、下はフォームと同じ項目。長すぎると本文を捨てるメールアプリがあるので、言葉は短くする（変換後2000字まで）
const MAIL = `■お問い合わせ
名前：
連絡先：
内容：


■掲載の依頼（必要な方だけ）
依頼（載せる・直す・やめる）：
アーティスト名：
よみがな：
出身の都道府県：
リンク：

グッズ・通販：
ライブの予定：
配信アプリと時間：
歌い始めたきっかけ：
最初に聴いてほしい曲と理由：
ステージを降りると：
クレジット：
掲載ページのURL：
申し込む方（本人・スタッフ・保護者）：
公開への同意（はい・いいえ）：
`
/** メールでの依頼。書く欄が入った状態でメールアプリを開く。開かない端末のために、書式のコピーも用意する。 */
function MailForm({ to }) {
  const [done, setDone] = useState(false)
  return <>
    <p>お問い合わせや、フォームが使いにくい場合は、メールでもお送りください。ボタンを押すと、書く欄が入った状態でメールが開きます。</p>
    <p className="lead"><a className="btn" href={`mailto:${to}?subject=${encodeURIComponent('アーティスト図鑑へのお問い合わせ')}&body=${encodeURIComponent(MAIL.replace(/\n/g, '\r\n'))}`}><Icon name="chat" />メールを書く</a>
      <button type="button" className="btn" onClick={() => navigator.clipboard?.writeText(MAIL).then(() => setDone(true), () => {})}>{done ? 'コピーしました' : '書く欄をコピー'}</button></p>
    <p className="note">宛先：{to}<br />本文が空のまま開いたときは、「書く欄をコピー」を押して、本文に貼り付けてください。ふつうのお問い合わせは上の「お問い合わせ」だけでかまいません。掲載の依頼は、下の欄も書いてください。リンクは1行に1つ、クレジットは「作品名／役割／名前」の形で、スペシャルサンクスもどうぞ。連絡先と「申し込む方」は公開しません。</p></>
}

export function About() {
  const { site } = useContext(Nav)
  return (
    <main className="page prose">
      <p>{site.name}は、日本のアーティストの公式サイト、SNS、YouTube、サブスクのリンクと、リリース作品をまとめる非公式のサイトです。自分の内面を、自分で曲づくりに関わって表現するシンガーソングライターが中心です。ほかの作家の曲を歌うシンガー、アイドル、バンドやユニットも、ジャンルを分けて載せています。毎日少しずつ追加しています。</p>
      <p>有名かどうかより、自分の歌と向き合い、歌い続けているかを大切にしています。大きく取り上げられる機会が少ない人ほど、出会える場所でありたいと考えています。</p>
      <p>長く歌ってきた方も、亡くなった方も載せています。音楽は、対等に生き続けるものだからです。そのうえで、今歌っている人やこれからの人が埋もれないように、トップではそうした人を先に紹介します。</p>
      <p>作品には、作詞・作曲・編曲、録音、ジャケットのデザインや写真など、関わった方のクレジットも、分かる範囲で載せていきます。</p>
      <section><h2>情報の集め方</h2><p><Out href="https://www.wikidata.org/">Wikidata</Out>と<Out href="https://musicbrainz.org/">MusicBrainz</Out>という公開データベースと、Apple Musicの公開検索から自動で集めています。クレジットとバンドのメンバーは、おもにMusicBrainzによるものです。載せる人は、日本語版Wikipediaの紹介文などをもとに自動で選んでいます。誤りや抜けが含まれることがあります。画像は保存せず、Spotifyなどの各サービスが公開しているものを表示しています。</p></section>
      <section id="request"><h2>掲載・修正・削除の依頼</h2>
        <p>アーティストご本人や事務所の方は、フォームから無料で依頼できます。内容を確認してから反映するので、数日かかることがあります。連絡先は公開しません。</p>
        <p><b>載せられるもの</b></p><ul><li>公式サイト、SNS、YouTube、サブスク</li><li>グッズや通販のページ（BASE、STORES、SUZURI、BOOTH、自分のサイトの通販など）</li><li>ライブの予定ページや、チケットのページ</li><li>配信アプリのページと、いつ配信しているか（SHOWROOM、17LIVE、Pococha、ツイキャス、TikTokなど）</li><li>歌い始めたきっかけなど、ご本人の言葉</li><li>作品のクレジット（編曲、演奏、ジャケットのデザイン、写真、スペシャルサンクスなど。メールでお送りください。載せる方の了承をとってからお願いします）</li></ul>
        <p>どれも、フォームの「リンク」の欄に1行に1つずつ書いてください。通販は「グッズ https://…」、ライブは「ライブ https://…」、配信アプリは「配信 https://… 毎週水曜21時ごろ」のように書くと、正しい場所に載ります。</p>
        <p className="lead"><Apply>掲載・修正・削除のフォームを開く</Apply></p>
        {site.mail && <MailForm to={site.mail} />}</section>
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

// おすすめ動画。書いた順に続けて再生し、字幕は最初は消しておく（見たい人はプレーヤーのCCで出せる）
function YouTubeQueue({ ids }) {
  const ref = useRef(null), last = useRef(''), cur = useRef(ids[0])
  useEffect(() => {
    const send = (func, args = []) => ref.current?.contentWindow?.postMessage(JSON.stringify({ event: 'command', func, args }), '*')
    const onMsg = (e) => {
      if (e.source !== ref.current?.contentWindow) return
      let m; try { m = JSON.parse(e.data) } catch { return }
      const st = m.event === 'onStateChange' ? m.info : m.info?.playerState
      if (st === 1 || st === 3) { send('unloadModule', ['captions']); send('setOption', ['captions', 'track', {}]) }
      const vid = m.info?.videoData?.video_id || (typeof m.info?.playlistIndex === 'number' ? ids[m.info.playlistIndex] : '')
      if (vid) cur.current = vid
      if (st === 1 && cur.current && cur.current !== last.current) { last.current = cur.current; played(cur.current) }
    }
    addEventListener('message', onMsg)
    return () => removeEventListener('message', onMsg)
  }, [ids])
  const listen = () => ref.current?.contentWindow?.postMessage(JSON.stringify({ event: 'listening', id: 1, channel: 'widget' }), '*')
  const q = `playsinline=1&enablejsapi=1&cc_load_policy=0&hl=ja${ids.length > 1 ? `&playlist=${ids.join(',')}` : ''}`
  return <iframe ref={ref} className="yt" title="おすすめの動画" loading="lazy" onLoad={listen}
    src={`https://www.youtube-nocookie.com/embed/${ids[0]}?${q}`}
    allow="autoplay; encrypted-media; fullscreen; picture-in-picture" referrerPolicy="strict-origin-when-cross-origin" allowFullScreen />
}

// このページのQRコード。チラシや物販に貼って、紙からこのページに来てもらう
export function PageQR({ id, name }) {
  const url = `https://artist-zukan.github.io/artist/${id}/`
  const svg = useMemo(() => { const q = qrcode(0, 'M'); q.addData(url); q.make(); return q.createSvgTag({ cellSize: 6, margin: 4, scalable: true }) }, [url])
  const save = () => {
    const img = new Image()
    img.onload = () => {
      const c = document.createElement('canvas'); c.width = c.height = 1024
      const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 1024, 1024); g.drawImage(img, 0, 0, 1024, 1024)
      const a = document.createElement('a'); a.download = `${name}_アーティスト図鑑_QR.png`; a.href = c.toDataURL('image/png'); a.click()
    }
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg)
  }
  return <section className="qr"><h2>このページのQRコード</h2>
    <p className="note">チラシや物販に貼ると、スマホのカメラでこのページを開けます。</p>
    <div className="qrbox" dangerouslySetInnerHTML={{ __html: svg }} />
    <button type="button" className="btn" onClick={save}>画像で保存</button></section>
}
