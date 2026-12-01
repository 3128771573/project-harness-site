export const CODE_BASE='/api/v1/code'
export async function publicCode(path,options={}){const r=await fetch(CODE_BASE+path,{cache:'no-store',...options});if(!r.ok){let message='读取失败，请重试';try{const d=await r.json();message=typeof d.detail==='string'?d.detail:message}catch{}throw Error(message)}return r.status===204?null:r.json()}
export function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
const keywords=new Set('auto break case char const continue default do double else enum extern float for goto if inline int long register restrict return short signed sizeof static struct switch typedef union unsigned void volatile while bool true false NULL include define import from def class function let var async await export public private new package fn use mut match impl print printf'.split(' '))
export function highlight(line){
 if(line.length>2000)return escapeHtml(line)
 return (line.match(/\/\/.*|\/\*.*|#[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b[A-Za-z_]\w*\b|\b\d+(?:\.\d+)?\b|[^]/g)||[]).map(t=>{
  let kind=t.startsWith('//')||t.startsWith('/*')?'comment':t[0]==='#'?'directive':t[0]==='"'||t[0]==="'"?'string':keywords.has(t)?'keyword':/^\d/.test(t)?'number':''
  return kind?`<span class="code-${kind}">${escapeHtml(t)}</span>`:escapeHtml(t)
 }).join('')
}
export async function copyText(value){
 try{await navigator.clipboard.writeText(value);return}catch{}
 const area=document.createElement('textarea');area.value=value;area.style.cssText='position:fixed;top:0;left:-9999px';document.body.append(area);area.select()
 const ok=document.execCommand('copy');area.remove();if(!ok)throw Error('复制失败，请选择代码后手动复制')
}
export function saveBlob(blob,name){const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
export function guideTemplate(){return {prerequisites:'示例使用标准 C，请先安装 C 编译器。\nWindows：安装带 GCC 的开发环境并将编译器加入 PATH。\nmacOS：在终端执行 xcode-select --install。\nLinux：使用发行版的软件管理器安装 GCC。\n运行 gcc --version（或 clang --version）确认安装成功。',windows:'gcc main.c -std=c11 -Wall -Wextra -o demo.exe\n.\\demo.exe',macos:'cc main.c -std=c11 -Wall -Wextra -o demo\n./demo',linux:'gcc main.c -std=c11 -Wall -Wextra -o demo\n./demo',expected:'请按实际示例填写预期输出、输入方法和退出方式。',troubleshooting:'找不到 gcc/cc：检查编译器是否安装及 PATH。\n找不到 main.c：请先在终端切换到项目目录。\n需要额外库：请按本项目依赖说明安装，并使用对应编译参数。'}}
export const guideNames={prerequisites:'1 · 准备环境与依赖',windows:'2 · Windows 运行命令',macos:'2 · macOS 运行命令',linux:'2 · Linux 运行命令',expected:'3 · 预期结果',troubleshooting:'常见问题'}
