// すべてのページを静的HTMLとして ../dist に書き出す（検索エンジンにも中身が見える）。
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { dirname } from 'node:path'
import { render, titleOf } from './.server/server.js'

const { site, index, news: released, lately, faces, gigs, years, artists } = JSON.parse(readFileSync('.data/site.json', 'utf8'))
const OUT = '../dist/', ROOT = site.origin + site.base
rmSync(OUT, { recursive: true, force: true })
cpSync('.client', OUT, { recursive: true })
const tpl = readFileSync('.client/index.html', 'utf8')
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
const js = (v) => JSON.stringify(v).replace(/</g, '\\u003c')
const write = (p, s) => { mkdirSync(dirname(OUT + p), { recursive: true }); writeFileSync(OUT + p, s) }
const page = (file, path, route, data, desc, { ld, noindex } = {}) => {
  const t = esc(titleOf(route, data, site)), d = esc(desc), u = esc(ROOT + path)
  const head = `<title>${t}</title><meta name="description" content="${d}">` +
    (noindex ? '<meta name="robots" content="noindex">' : `<link rel="canonical" href="${u}">`) +
    `<meta property="og:title" content="${t}"><meta property="og:description" content="${d}"><meta property="og:type" content="website"><meta property="og:url" content="${u}">` +
    (ld ? `<script type="application/ld+json">${js(ld)}</script>` : '')
  const first = { site, route, data }
  write(file, tpl.replace('<!--head-->', () => head).replace('<!--app-->', () => render(first))
    .replace('<!--data-->', () => `<script type="application/json" id="first">${js(first)}</script>`))
}

// 新作。入口は最近4か月、その前は月ごとに1ページ
const news = released.filter((r) => r.d >= lately).slice(0, 300), monthly = {}
for (const r of released) (monthly[r.d.slice(0, 7)] ??= []).push(r)
const months = Object.keys(monthly).sort().reverse()
const by = (f) => [...index].sort(f), prefs = {}
index.forEach((a) => { if (a.p) prefs[a.p] = (prefs[a.p] || 0) + 1 })
const newest = by((a, b) => b.d.localeCompare(a.d) || (b.u ?? 0) - (a.u ?? 0) || b.i - a.i)
const tagCount = {}
for (const a of index) for (const t of a.t ?? []) { const k = t.replace(/^元/, ''); tagCount[k] = (tagCount[k] ?? 0) + 1 }
const tags = Object.entries(tagCount).sort((a, b) => b[1] - a[1]).slice(0, 12).map(([t]) => t)
const decs = years.map((d) => d.dec)
const home = { decs, total: index.length, faces, gigs, tags, prefs: Object.entries(prefs).sort((a, b) => b[1] - a[1]), recent: [...newest.filter((a) => a.u), ...newest.filter((a) => !a.u)].slice(0, 10), list: newest.slice(0, 40),
  news: news.filter((r, i) => news.findIndex((x) => x.i === r.i) === i).slice(0, 6) }
write('index.json', JSON.stringify(index)); write('news.json', JSON.stringify({ months, items: news })); write('home.json', JSON.stringify(home))
page('index.html', '', { page: 'home' }, home, site.tagline)
page('new/index.html', 'new/', { page: 'new' }, { months, items: news }, '日本のシンガーソングライターを中心に、歌う人たちが最近リリースした新曲・アルバムを、日付順に。')
for (const m of months) {
  const data = { months, month: m, items: monthly[m] }, name = `${+m.slice(0, 4)}年${+m.slice(5)}月`
  write(`new/${m}/data.json`, JSON.stringify(data))
  page(`new/${m}/index.html`, `new/${m}/`, { page: 'new', month: m }, data, `${name}にリリースされた、日本のシンガーソングライターや歌手の新曲・アルバム。`)
}
// 入口には、年代ごとに違う人の歌を3曲ずつ
const hub = years.map((d) => {
  const songs = [], seen = new Set()
  for (const y of d.years) for (const h of y.h) if (!seen.has(h.i)) { seen.add(h.i); songs.push(`${h.t}（${d.who[h.i][0]}）`) }
  return { dec: d.dec, songs: [0, 1, 2].map((k) => songs[Math.floor(songs.length * k / 3)]).filter((s, k, all) => s && all.indexOf(s) === k) }
})
write('years.json', JSON.stringify(hub))
page('years/index.html', 'years/', { page: 'years' }, hub, '1960年代から今まで、日本の歌とアーティストを年ごとにたどる音楽年表。')
for (const d of years) {
  const data = { ...d, decs }, sample = hub.find((h) => h.dec === d.dec).songs.join('、')
  write(`years/${d.dec}/data.json`, JSON.stringify(data))
  page(`years/${d.dec}/index.html`, `years/${d.dec}/`, { page: 'years', dec: d.dec }, data, `${d.dec}年代によく知られた歌と、その時代に作品を出したアーティスト。${sample && `${sample}など。`}`)
}
page('about/index.html', 'about/', { page: 'about' }, null, `${site.name}の情報の集め方と、掲載・修正・削除の依頼方法。`)
if (site.entries?.link) page('request/index.html', 'request/', { page: 'request' }, null, 'アーティストの掲載・修正・削除の申し込み。', { noindex: true })
page('favorites/index.html', 'favorites/', { page: 'favorites' }, null, 'お気に入りのアーティスト', { noindex: true })
page('404.html', '404.html', { page: '404' }, null, 'ページが見つかりません', { noindex: true })
for (const a of artists) {
  write(`artist/${a.id}/data.json`, JSON.stringify(a))
  page(`artist/${a.id}/index.html`, `artist/${a.id}/`, { page: 'artist', id: String(a.id) }, a,
    `${a.name}${a.tags?.length ? `（${a.tags.join('、')}）` : ''}の公式サイト、SNS、YouTube、サブスクへのリンク${a.links.length}件と、リリース作品${a.releases.length}件のまとめ。`,
    { ld: { '@context': 'https://schema.org', '@type': 'MusicGroup', name: a.name, url: `${ROOT}artist/${a.id}/`, sameAs: a.links.map((l) => l.u) } })
}
write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
  ['', 'years/', ...decs.map((d) => `years/${d}/`), 'new/', 'about/', ...artists.map((a) => `artist/${a.id}/`)].map((u) => `<url><loc>${ROOT}${u}</loc></url>`).join('') + '</urlset>')
write('robots.txt', `User-agent: *\nAllow: /\nSitemap: ${ROOT}sitemap.xml\n`)
console.log(`${artists.length + years.length + months.length + 5}ページを書き出しました`)
