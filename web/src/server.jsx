import { renderToString } from 'react-dom/server'
import App from './App.jsx'
export { titleOf } from './router.js'
export const render = (first) => renderToString(<App first={first} />)
