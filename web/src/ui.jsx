import { createContext, useContext, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { BASE, load, parse } from './router.js'

export const Nav = createContext({ go: () => {}, site: {} })

const P = {
  link: 'M10 14a4 4 0 0 0 5.700 0l3-3a4 4 0 0 0-5.700-5.700l-1 1M14 10a4 4 0 0 0-5.700 0l-3 3a4 4 0 0 0 5.700 5.700l1-1',
  search: 'M11 4a7 7 0 1 1 0 14 7 7 0 0 1 0-14m5 12 4.5 4.5',
  back: 'M20 12H5m6-7-7 7 7 7', next: 'm9 5 7 7-7 7', close: 'M6 6l12 12M18 6 6 18', plus: 'M12 5v14M5 12h14', bag: 'M5 8h14l1 12H4zM8.500 10V7a3.500 3.500 0 0 1 7 0v3', ticket: 'M4 7h16v3.500a1.500 1.500 0 0 0 0 3V17H4v-3.500a1.500 1.500 0 0 0 0-3zM14 7v10',
  pin: 'M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.800 12 21 12 21m0-9.500a2 2 0 1 0 0-4 2 2 0 0 0 0 4',
  phones: 'M4 18v-5a8 8 0 0 1 16 0v5M4 14h3v6H5.500A1.500 1.500 0 0 1 4 18.500m16-4.500h-3v6h1.500a1.500 1.500 0 0 0 1.500-1.500',
  globe: 'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18M3.500 12h17M12 3c5 5 5 13 0 18-5-5-5-13 0-18',
  chat: 'M4 5h16v11H11l-5 4v-4H4z', camera: 'M4 7.500h4L9.500 5h5L16 7.500h4V19H4zM12 10a3 3 0 1 1 0 6 3 3 0 0 1 0-6',
  video: 'M3.500 6h17v12h-17zM10.500 9.500v5l4-2.500z', note: 'M9 18V6l10-2v12M9 18a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0m10-2a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0',
  book: 'M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zm0 13a3 3 0 0 1 3-3h11', info: 'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18m0 8v5.500m0-9v.1',
  clock: 'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18m0 4.500V12l3.500 2',
  rows: 'M4 6h16M4 12h16M4 18h16', tiles: 'M4 4h6.500v6.500H4zM13.500 4H20v6.500h-6.500zM4 13.500h6.500V20H4zM13.500 13.500H20V20h-6.500z',
  heart: 'M12 20S4 15 4 9.300A4.300 4.300 0 0 1 12 7a4.300 4.300 0 0 1 8 2.300C20 15 12 20 12 20',
}
export const Icon = ({ name, size = 20, fill }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill={fill ? 'currentColor' : 'none'} stroke="currentColor"
    strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={P[name]} /></svg>
)
export const ICON = { official: 'globe', shop: 'bag', blog: 'book', note: 'book', ameblo: 'book', fanclub: 'heart', x: 'chat', threads: 'chat',
  facebook: 'chat', instagram: 'camera', tiktok: 'note', youtube: 'video', niconico: 'video', twitch: 'video', showroom: 'video', '17live': 'video', pococha: 'video', twitcasting: 'video', whowatch: 'video', mixch: 'video', bigo: 'video', iriam: 'video', standfm: 'note', spoon: 'note', wikipedia: 'book', litlink: 'link', linkcore: 'link', linktree: 'link', linkfire: 'link' }

export function Link({ to, children, onOpen, ...rest }) {
  const { go } = useContext(Nav)
  const href = BASE + to
  const warm = () => { load(parse(href)).catch(() => {}) }
  return (
    <a href={href} {...rest} onPointerDown={warm} onMouseEnter={warm} onClick={(e) => {
      if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
      e.preventDefault(); onOpen?.(e); go(href)
    }}>{children}</a>
  )
}
export const Out = ({ href, children, ...rest }) => <a href={href} target="_blank" rel="noopener" {...rest}>{children}</a>

export function Avatar({ id, name, icon, size = 'm', style }) {
  return (
    <span className={`av av-${size} tone${id % 3}`} style={style} aria-hidden="true">{[...name][0]}
      {icon && <img src={icon} alt="" loading="lazy" referrerPolicy="no-referrer" ref={(el) => { if (el?.complete && !el.naturalWidth) el.hidden = true }}
        onError={(e) => { e.currentTarget.hidden = true }} />}
    </span>
  )
}
export const morph = (e) => {
  document.querySelectorAll('.av').forEach((el) => { el.style.viewTransitionName = '' })
  const av = e.currentTarget.querySelector('.av')
  if (av) av.style.viewTransitionName = 'hero'
}

export function Sheet({ title, onClose, children }) {
  const ref = useRef(null)
  useEffect(() => { const d = ref.current; d.showModal(); return () => d.close() }, [])
  return (
    <dialog ref={ref} className="sheet" aria-label={title} onClose={onClose} onClick={(e) => { if (e.target === ref.current) ref.current.close() }}>
      <div className="sheet-in">
        <div className="sheet-head"><h2>{title}</h2>
          <button type="button" className="round" aria-label="閉じる" onClick={() => ref.current.close()}><Icon name="close" /></button></div>
        {children}
      </div>
    </dialog>
  )
}

// 画像を大きく見る。大きい版が無ければ、元の大きさのまま出す
const large = (u) => u.replace('/250x250-', '/1000x1000-').replace('/image/ab67616100005174', '/image/ab6761610000e5eb').replace('/image/ab67616d00001e02', '/image/ab67616d0000b273')
export function Photo({ src, name, onClose }) {
  const ref = useRef(null), [u, setU] = useState(large(src))
  useEffect(() => { const d = ref.current; d.showModal(); return () => d.close() }, [])
  return (
    <dialog ref={ref} className="photo" aria-label={`${name}の画像`} onClose={onClose} onClick={() => ref.current.close()}>
      <img src={u} alt={name} referrerPolicy="no-referrer" onError={() => u !== src && setU(src)} />
      <button type="button" className="round" aria-label="閉じる"><Icon name="close" /></button>
    </dialog>
  )
}

// お気に入り（この端末のブラウザにだけ残る）
const KEY = 'favorites', NONE = []
let favs = null
const subs = new Set()
const read = () => {
  if (!favs) { try { favs = JSON.parse(localStorage.getItem(KEY)) } catch { /* 保存できない環境 */ } if (!Array.isArray(favs)) favs = NONE }
  return favs
}
const subscribe = (f) => { subs.add(f); return () => subs.delete(f) }
export const useFavs = () => useSyncExternalStore(subscribe, read, () => NONE)
export const toggleFav = (id) => {
  favs = read().includes(id) ? favs.filter((x) => x !== id) : [id, ...favs]
  try { localStorage.setItem(KEY, JSON.stringify(favs)) } catch { /* 同上 */ }
  subs.forEach((f) => f())
}
