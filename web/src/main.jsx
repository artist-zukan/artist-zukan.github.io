import { hydrateRoot } from 'react-dom/client'
import App from './App.jsx'
import './style.css'

hydrateRoot(document.getElementById('root'), <App first={JSON.parse(document.getElementById('first').textContent)} />)
