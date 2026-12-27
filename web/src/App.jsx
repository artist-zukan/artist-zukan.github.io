import { useCallback, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { BASE, getIndex, load, parse, titleOf } from './router.js'
import { Icon, Link, Nav } from './ui.jsx'
import { page } from './count.js'
import { About, Artist, Favorites, Home, Missing, News, Request, Years } from './pages.jsx'

const PAGES = { home: Home, artist: Artist, new: News, years: Years, favorites: Favorites, about: About, request: Request, 404: Missing }
const TABS = [['home', '', 'search', 'さがす'], ['years', 'years/', 'clock', '年表'], ['new', 'new/', 'note', '新作'], ['favorites', 'favorites/', 'heart', 'お気に入り'], ['about', 'about/', 'info', 'このサイト']]
const HEAD = { years: ['音楽年表', 'あの年の歌から、人をさがす'], new: ['新作', '月を選ぶと、前の作品へさかのぼれます'], favorites: ['お気に入り', '気になる人をすぐ開く'], about: ['このサイトについて', ''], request: ['掲載の申し込み', '無料です。直す・やめる依頼もこちらから'], 404: ['アーティスト図鑑', ''] }

export default function App({ first }) {
  const { site } = first
  const [view, setView] = useState({ route: first.route, data: first.data, n: 0 })
  const depth = useRef(0)
  const swap = useCallback(async (href, pop) => {
    const url = new URL(href, location.href), route = parse(url.pathname)
    let data
    try { data = await load(route) } catch { location.href = url.href; return }
    if (!pop) {
      history.replaceState({ ...history.state, y: scrollY }, '')
      history.pushState({}, '', url)
      depth.current++
    }
    const render = () => {
      flushSync(() => setView((v) => ({ route, data, n: v.n + 1 })))
      document.title = titleOf(route, data, site)
      page()
      scrollTo(0, pop ? history.state?.y ?? 0 : 0)
    }
    if (document.startViewTransition && !matchMedia('(prefers-reduced-motion: reduce)').matches) document.startViewTransition(render)
    else render()
  }, [site])
  useEffect(() => {
    history.scrollRestoration = 'manual'
    if (history.state?.y) scrollTo(0, history.state.y)
    let t
    const onScroll = () => { clearTimeout(t); t = setTimeout(() => history.replaceState({ ...history.state, y: scrollY }, ''), 120) }
    const onPop = () => { clearTimeout(t); depth.current = Math.max(0, depth.current - 1); swap(location.href, true) }
    addEventListener('scroll', onScroll, { passive: true }); addEventListener('popstate', onPop)
    getIndex().catch(() => {})
    return () => { removeEventListener('scroll', onScroll); removeEventListener('popstate', onPop) }
  }, [swap])
  const flip = () => {
    const dark = document.documentElement.classList.toggle('dark')
    try { localStorage.setItem('theme', dark ? 'dark' : 'light') } catch { /* 保存できない環境 */ }
  }
  const { route, data } = view, Page = PAGES[route.page], isArtist = route.page === 'artist'
  const [title, lead] = HEAD[route.page] ?? [site.name, site.tagline]
  return (
    <Nav.Provider value={{ go: swap, site }}>
      <header className={'top' + (isArtist ? ' slim' : '')}>
        {isArtist ? <>
          <a href={BASE} className="round" aria-label="一覧へ戻る" onClick={(e) => {
            if (e.metaKey || e.ctrlKey || e.shiftKey) return
            e.preventDefault(); depth.current ? history.back() : swap(BASE)
          }}><Icon name="back" /></a>
          <Link to="" className="brand">{site.name}</Link></>
          : <div className="grow"><h1>{title}</h1>{lead && <p>{lead}</p>}</div>}
        <button type="button" className="round" aria-label="明るい画面と暗い画面を切り替える" onClick={flip}>
          <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.500" fill="none" stroke="currentColor" strokeWidth="2" /><path d="M12 3.500a8.500 8.500 0 0 1 0 17z" fill="currentColor" /></svg></button>
      </header>
      {route.page === 'home' && <nav className="books" aria-label="図鑑を選ぶ"><span aria-current="page"><Icon name="note" />アーティスト</span><a href={BASE + 'livehouse/'}><Icon name="pin" />ライブハウス</a></nav>}
      <Page key={view.n} data={data} hydrating={view.n === 0} />
      <footer><p>ほかの図鑑: <a href={BASE + 'livehouse/'}>ライブハウス図鑑（デモ）</a></p><p>データ: Wikidata、MusicBrainz、Apple Music</p></footer>
      <nav className="tabs" aria-label="メイン">{TABS.map(([p, to, icon, label]) => (
        <Link key={p} to={to} aria-current={route.page === p ? 'page' : undefined}><Icon name={icon} size={22} fill={p === 'heart' && route.page === p} /><span>{label}</span></Link>))}</nav>
    </Nav.Provider>
  )
}
