// 数え取り（GoatCounter）。誰が押したかは記録せず、「どのページ」「どの曲」が何回、だけを数える。
// 数は1日2回のサイト更新で取り込み、ランキングなどに使う。
const END = 'https://artist-zukan.goatcounter.com/count'
const wait = []

export function startCount() {
  if (typeof window === 'undefined' || location.hostname === 'localhost' || location.hostname === '127.0.0.1') return
  window.goatcounter = { no_onload: true, allow_local: false }
  const s = document.createElement('script')
  s.async = true; s.src = 'https://gc.zgo.at/count.js'; s.dataset.goatcounter = END
  s.onload = () => { page(); while (wait.length) send(wait.shift()) }
  document.head.appendChild(s)
  addEventListener('click', onClick, true)
}

function send(v) {
  const g = window.goatcounter
  if (g?.count) g.count(v); else wait.push(v)
}

const here = () => (location.pathname.match(/artist\/(\d+)/) || [])[1] || ''
const clean = (t) => (t || '').replace(/\s+/g, ' ').trim().slice(0, 80)

// ページを開いた（画面の切り替えも含む）
export function page() { send({ path: location.pathname, title: document.title }) }

// 動画が再生された
export function played(id) { if (id) send({ path: `play/${here()}/${id}`, title: '再生', event: true }) }

// 外のサイト（サブスク、SNSなど）へのリンクが押された
function onClick(e) {
  const a = e.target.closest?.('a[target=_blank]')
  if (!a) return
  const card = a.closest('.card'), song = card?.querySelector('h3')?.textContent
  const label = clean(a.textContent) || a.hostname
  if (song) send({ path: `listen/${here()}/${clean(song)}`, title: label, event: true })
  else send({ path: `link/${here()}/${a.hostname}`, title: label, event: true })
}
