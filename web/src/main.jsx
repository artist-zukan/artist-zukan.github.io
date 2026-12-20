import { hydrateRoot } from 'react-dom/client'
import App from './App.jsx'
import './style.css'
import { startCount } from './count.js'

hydrateRoot(document.getElementById('root'), <App first={JSON.parse(document.getElementById('first').textContent)} />)
startCount()

// PCでは、横に続く欄をマウスでつかんで動かせるようにする。動かした直後のクリックでは、ページを開かない
let grab = null
addEventListener('pointerdown', (e) => {
  const box = e.pointerType === 'mouse' && e.button === 0 && e.target.closest('.rail, .chips')
  grab = box && box.scrollWidth > box.clientWidth ? { box, x: e.clientX, left: box.scrollLeft, moved: false } : null
})
addEventListener('pointermove', (e) => {
  if (!grab) return
  const d = e.clientX - grab.x
  if (Math.abs(d) > 5) { grab.moved = true; grab.box.classList.add('grab') }
  if (grab.moved) grab.box.scrollLeft = grab.left - d
})
const drop = () => { const g = grab; grab = null; if (g?.moved) { g.box.classList.remove('grab'); addEventListener('click', stop, true); setTimeout(() => removeEventListener('click', stop, true)) } }
const stop = (e) => { e.preventDefault(); e.stopPropagation() }
addEventListener('pointerup', drop); addEventListener('pointercancel', drop)
addEventListener('dragstart', (e) => { if (e.target.closest?.('.rail, .chips')) e.preventDefault() })
