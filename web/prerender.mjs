// すべてのページを静的HTMLとして ../dist に書き出す（検索エンジンにも中身が見える）。
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { dirname } from 'node:path'
import { render, titleOf } from './.server/server.js'

const { site, index, news, faces, artists } = JSON.parse(readFileSync('.data/site.json', 'utf8'))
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

const by = (f) => [...index].sort(f), prefs = {}
index.forEach((a) => { if (a.p) prefs[a.p] = (prefs[a.p] || 0) + 1 })
const newest = by((a, b) => b.d.localeCompare(a.d) || b.i - a.i)
const tagCount = {}
for (const a of index) for (const t of a.t ?? []) { const k = t.replace(/^元/, ''); tagCount[k] = (tagCount[k] ?? 0) + 1 }
const tags = Object.entries(tagCount).sort((a, b) => b[1] - a[1]).slice(0, 12).map(([t]) => t)
const home = { total: index.length, faces, tags, prefs: Object.entries(prefs).sort((a, b) => b[1] - a[1]), recent: newest.slice(0, 10), list: newest.slice(0, 40),
  news: news.filter((r, i) => news.findIndex((x) => x.i === r.i) === i).slice(0, 6) }
write('index.json', JSON.stringify(index)); write('news.json', JSON.stringify(news)); write('home.json', JSON.stringify(home))
page('index.html', '', { page: 'home' }, home, site.tagline)
page('new/index.html', 'new/', { page: 'new' }, news, '日本のシンガーソングライターが最近リリースした新曲・アルバムを、日付順に。')
page('about/index.html', 'about/', { page: 'about' }, null, `${site.name}の情報の集め方と、掲載・修正・削除の依頼方法。`)
page('favorites/index.html', 'favorites/', { page: 'favorites' }, null, 'お気に入りのアーティスト', { noindex: true })
page('404.html', '404.html', { page: '404' }, null, 'ページが見つかりません', { noindex: true })
for (const a of artists) {
  write(`artist/${a.id}/data.json`, JSON.stringify(a))
  page(`artist/${a.id}/index.html`, `artist/${a.id}/`, { page: 'artist', id: String(a.id) }, a,
    `${a.name}${a.tags?.length ? `（${a.tags.join('、')}）` : ''}の公式サイト、SNS、YouTube、サブスクへのリンク${a.links.length}件と、リリース作品${a.releases.length}件のまとめ。`,
    { ld: { '@context': 'https://schema.org', '@type': 'MusicGroup', name: a.name, url: `${ROOT}artist/${a.id}/`, sameAs: a.links.map((l) => l.u) } })
}
write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
  ['', 'new/', 'about/', ...artists.map((a) => `artist/${a.id}/`)].map((u) => `<url><loc>${ROOT}${u}</loc></url>`).join('') + '</urlset>')
write('robots.txt', `User-agent: *\nAllow: /\nSitemap: ${ROOT}sitemap.xml\n`)
console.log(`${artists.length + 4}ページを書き出しました`)
