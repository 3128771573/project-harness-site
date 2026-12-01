import test from 'node:test'
import assert from 'node:assert/strict'
import {readableAccent,backgroundPath} from '../src/utils/siteAppearance.js'
function lum(hex){const [r,g,b]=hex.match(/[a-f0-9]{2}/gi).map(x=>parseInt(x,16)/255).map(x=>x<=0.04045?x/12.92:((x+0.055)/1.055)**2.4);return .2126*r+.7152*g+.0722*b}
for(const color of ['#000000','#ffffff','#ffff00','#0000ff','#ff0000','#7c6df4','#0d9f82','#123456'])for(const dark of [false,true])test(`${color} remains readable in ${dark?'dark':'light'}`,()=>{
 const selected=readableAccent(color,dark),a=lum(selected),b=lum(dark?'#172328':'#f5f8f6')
 assert.match(selected,/^#[a-f0-9]{6}$/);assert.ok((Math.max(a,b)+.05)/(Math.min(a,b)+.05)>=4.5)
})
test('Background URLs are restricted to normalized local uploads',()=>{
 assert.equal(backgroundPath('/uploads/site-backgrounds/'+'a'.repeat(32)+'.webp'),'/uploads/site-backgrounds/'+'a'.repeat(32)+'.webp')
 for(const value of ['https://example.com/x.webp','/uploads/avatars/a.webp','/uploads/site-backgrounds/../a.webp',null])assert.equal(backgroundPath(value),'')
})
