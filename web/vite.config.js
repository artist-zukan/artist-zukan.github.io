import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const { site } = JSON.parse(readFileSync(new URL('./.data/site.json', import.meta.url)))
export default defineConfig({ base: site.base, plugins: [react()] })
