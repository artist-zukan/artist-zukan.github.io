// 小さなルーター。どのURLも静的HTMLとして存在し、2ページ目以降はデータだけを読んで切り替える。
export const BASE = import.meta.env.BASE_URL
const cache = new Map()

const getJSON = (path) => {
  if (!cache.has(path)) {
    const p = fetch(BASE + path).then((r) => { if (!r.ok) throw new Error(r.status); return r.json() })
    p.then((v) => { p.value = v }, () => cache.delete(path))
    cache.set(path, p)
  }
  return cache.get(path)
}
export const getIndex = () => getJSON('index.json')
export const indexNow = () => cache.get('index.json')?.value

export function parse(pathname) {
  const p = pathname.startsWith(BASE) ? pathname.slice(BASE.length) : pathname.replace(/^\//, '')
  const m = p.match(/^artist\/(\d+)\/?$/)
  if (m) return { page: 'artist', id: m[1] }
  const y = p.match(/^years(?:\/(\d{4}))?\/?$/)
  if (y) return y[1] ? { page: 'years', dec: +y[1] } : { page: 'years' }
  const n = p.match(/^new(?:\/(\d{4}-\d{2}))?\/?$/)
  if (n) return n[1] ? { page: 'new', month: n[1] } : { page: 'new' }
  if (/^favorites\/?$/.test(p)) return { page: 'favorites' }
  if (/^about\/?$/.test(p)) return { page: 'about' }
  if (/^request\/?$/.test(p)) return { page: 'request' }
  return p === '' || p === 'index.html' ? { page: 'home' } : { page: '404' }
}
export const load = (route) =>
  route.page === 'artist' ? getJSON(`artist/${route.id}/data.json`)
    : route.page === 'years' ? getJSON(route.dec ? `years/${route.dec}/data.json` : 'years.json')
    : route.page === 'home' ? getJSON('home.json') : route.page === 'new' ? getJSON(route.month ? `new/${route.month}/data.json` : 'news.json') : Promise.resolve(null)
export const titleOf = (route, data, site) =>
  ({ artist: () => `${data.name}のSNS・サブスク・作品リンク | ${site.name}`,
     years: () => `${route.dec ? `${route.dec}年代の歌とアーティスト` : '音楽年表'} | ${site.name}`,
     new: () => `${route.month ? `${+route.month.slice(0, 4)}年${+route.month.slice(5)}月の` : 'シンガーソングライターの'}新作・新曲 | ${site.name}`, favorites: () => `お気に入り | ${site.name}`, about: () => `このサイトについて | ${site.name}`, request: () => `掲載・修正・削除の申し込み | ${site.name}`,
     404: () => `ページが見つかりません | ${site.name}` }[route.page]
    || (() => `${site.name} | シンガーソングライターのSNS・サブスクリンク集`))()
