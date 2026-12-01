import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Discover app dependencies in the first HTML response, while bootstrap starts
// the authoritative API checks. Never preload private routes or the home on other paths.
function entryPreloads() {
  return {name:'entry-preloads',transformIndexHtml:{order:'post',handler(_html,context){
    const bundle=context.bundle
    if(!bundle)return []
    const main=Object.values(bundle).find(item=>item.type==='chunk'&&Object.keys(item.modules).some(id=>id.replaceAll('\\','/').endsWith('/src/main.js')))
    if(!main)throw new Error('Cannot find critical application chunk')
    const tags=[],seen=new Set(),css=new Set()
    function visit(file){
      if(seen.has(file))return
      seen.add(file)
      const chunk=bundle[file]
      if(chunk?.type!=='chunk')return
      tags.push({tag:'link',attrs:{rel:'modulepreload',crossorigin:'',href:'/'+file},injectTo:'head'})
      for(const name of chunk.viteMetadata?.importedCss||[])if(!css.has(name)){
        css.add(name);tags.push({tag:'link',attrs:{rel:'stylesheet',crossorigin:'',href:'/'+name},injectTo:'head'})
      }
      for(const name of chunk.imports)visit(name)
    }
    visit(main.fileName)
    return tags
  }}}
}

export default defineConfig({
  plugins: [vue(),entryPreloads()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true
      }
    }
  }
})
