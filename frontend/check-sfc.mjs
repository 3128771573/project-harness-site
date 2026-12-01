// 用 @vue/compiler-sfc 校验 SFC 语法（不启动 esbuild 子进程，绕开沙箱 spawn 限制）
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { parse, compileScript, compileTemplate } from 'vue/compiler-sfc'

const root = process.cwd()
const targets = process.argv.slice(2)
const files = []

function walk(dir) {
  for (const name of readdirSync(dir)) {
    const full = join(dir, name)
    if (statSync(full).isDirectory()) walk(full)
    else if (name.endsWith('.vue')) files.push(full)
  }
}

if (targets.length) {
  for (const t of targets) walk(join(root, t))
} else {
  walk(join(root, 'src'))
}

let failed = 0
for (const file of files) {
  const source = readFileSync(file, 'utf8')
  const { descriptor, errors } = parse(source, { filename: file })
  const problems = [...errors.map((e) => e.message)]
  if (descriptor.scriptSetup || descriptor.script) {
    try {
      compileScript(descriptor, { id: 'x' })
    } catch (e) {
      problems.push(`script: ${e.message}`)
    }
  }
  if (descriptor.template) {
    const result = compileTemplate({
      source: descriptor.template.content,
      filename: file,
      id: 'x',
    })
    problems.push(...result.errors.map((e) => `template: ${e.message || e}`))
  }
  if (problems.length) {
    failed += 1
    console.log(`FAIL ${file}`)
    for (const p of problems) console.log(`   ${p}`)
  }
}

console.log(`checked ${files.length} SFC, failed ${failed}`)
process.exit(failed ? 1 : 0)
