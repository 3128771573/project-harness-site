import { test } from 'node:test'
import { readdirSync, readFileSync } from 'node:fs'
import { Script } from 'node:vm'

for (const file of readdirSync(new URL('../public/play/', import.meta.url)).filter(f=>f.endsWith('.html'))) {
  test(`${file}: inline scripts parse (public assets bypass Vite transforms)`, () => {
    const html=readFileSync(new URL(`../public/play/${file}`, import.meta.url),'utf8')
    for(const [index,match] of [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].entries()) {
      new Script(match[1], { filename:`${file}:script-${index+1}` })
    }
  })
}
