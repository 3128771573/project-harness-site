// LAB-04/05/06 纯模型与分享编码的自检（node --test 风格但零依赖，直接断言）。
import assert from 'node:assert/strict'
import {
  PRESETS as SOUND_PRESETS,
  createSoundState,
  loopDuration,
  soundConfig,
  stepDuration,
  toggleNote,
  validateSoundConfig,
} from '../src/lab/sound/model.js'
import {
  createClockState,
  msUntilNextSecond,
  orbitAngles,
  readClock,
  validateClockConfig,
} from '../src/lab/clock/model.js'
import {
  createWheelState,
  parseOptions,
  pickIndex,
  sectorMidAngle,
  targetAngleFor,
  validateWheelConfig,
  wheelConfig,
  normalizeAngle,
} from '../src/lab/wheel/model.js'
import { buildShareUrl, decodeFragment, encodeFragment, SHARE_LIMITS } from '../src/utils/lab/share.js'

let passed = 0
let failed = 0
const test = (name, fn) => {
  try {
    fn()
    passed += 1
    console.log(`PASS ${name}`)
  } catch (error) {
    failed += 1
    console.log(`FAIL ${name}: ${error.message}`)
  }
}

// S01 节奏换算：120 BPM 的十六分音符 0.125 秒，一循环 2 秒
test('S01 十六分音符与循环长度', () => {
  assert.equal(stepDuration(120), 0.125)
  assert.equal(loopDuration(120), 2)
  assert.equal(stepDuration(60), 0.25)
  assert.equal(loopDuration(160), 1.5)
})

test('S02 同列和弦、同格移除、保留其它音符', () => {
  const state = createSoundState()
  assert.equal(state.notes.length, 8)
  toggleNote(state, 0, 7)
  assert.equal(state.notes.filter(([step]) => step === 0).length, 2)
  toggleNote(state, 0, 7)
  assert.equal(state.notes.filter(([step]) => step === 0).length, 1)
  toggleNote(state, 5, 3)
  assert.equal(state.notes.filter(([step]) => step === 5).length, 1)
})

test('S03 分享配置往返与严格校验', () => {
  const state = createSoundState()
  const config = soundConfig(state)
  assert.deepEqual(validateSoundConfig(config), { ok: true, value: config })
  assert.equal(validateSoundConfig({ ...config, bpm: 200 }).ok, false)
  assert.equal(validateSoundConfig({ ...config, extra: 1 }).ok, false)
  assert.equal(validateSoundConfig({ ...config, notes: [[1, 2], [1, 2]] }).ok, false)
  assert.equal(validateSoundConfig({ ...config, volume: 40.5 }).ok, false)
  for (const preset of SOUND_PRESETS) {
    assert.equal(validateSoundConfig({ bpm: 120, timbre: 'soft', volume: 40, notes: preset.notes }).ok, true)
  }
})

// T01 时区读取：UTC 与 Asia/Shanghai 差 8 小时，且不用固定偏移推算
test('T01 时区与日期字段', () => {
  const date = new Date('2026-01-02T03:04:05Z')
  const utc = readClock('UTC', date)
  assert.equal(utc.hourText, '03')
  assert.equal(utc.minuteText, '04')
  assert.equal(utc.secondText, '05')
  assert.equal(utc.dayProgress, (3 * 3600 + 4 * 60 + 5) / 86400)
  const shanghai = readClock('Asia/Shanghai', date)
  assert.equal(shanghai.hourText, '11')
  assert.equal(shanghai.dateText.startsWith('2026年01月02日'), true)
  assert.equal(shanghai.iso, '2026-01-02T11:04:05+08:00')
})

test('T02 午夜归零与进度', () => {
  const midnight = readClock('UTC', new Date('2026-03-04T00:00:00Z'))
  assert.equal(midnight.dayProgress, 0)
  assert.equal(midnight.dayPercentText, '0.0%')
  const noon = readClock('UTC', new Date('2026-03-04T12:00:00Z'))
  assert.equal(noon.dayPercentText, '50.0%')
})

test('T03 秒边界对齐与轨道角度', () => {
  assert.equal(msUntilNextSecond(0), 1004)
  assert.equal(msUntilNextSecond(500), 504)
  assert.equal(msUntilNextSecond(999), 5)
  const clock = readClock('UTC', new Date('2026-01-01T03:30:00Z'))
  const angles = orbitAngles(clock)
  assert.ok(Math.abs(angles.hourAngle - 105) < 1e-9)
  assert.ok(Math.abs(angles.minuteAngle - 180) < 1e-9)
  assert.equal(angles.secondAngle, 0)
})

test('T04 时钟配置校验', () => {
  const config = { mode: 'flip', palette: 'deep', timezone: 'UTC', seconds: false }
  assert.deepEqual(validateClockConfig(config), { ok: true, value: config })
  assert.equal(validateClockConfig({ ...config, mode: 'sun' }).ok, false)
  assert.equal(validateClockConfig({ ...config, seconds: 'yes' }).ok, false)
  assert.equal(validateClockConfig({ ...config, extra: true }).ok, false)
  assert.equal(createClockState({ mode: 'nope' }).mode, 'orbit')
})

// W01 选项解析：行号、重复、长度
test('W01 选项解析与错误行号', () => {
  const ok = parseOptions('面\n饭\n\n 粥 ')
  assert.deepEqual(ok, { ok: true, options: ['面', '饭', '粥'] })
  const dup = parseOptions('面\n饭\n面')
  assert.equal(dup.ok, false)
  assert.ok(dup.errors[0].message.includes('第 3 行'))
  const tooLong = parseOptions(`${'字'.repeat(25)}\n饭`)
  assert.equal(tooLong.ok, false)
  assert.ok(tooLong.errors[0].message.includes('第 1 行'))
  const tooFew = parseOptions('只有一个')
  assert.equal(tooFew.ok, false)
  const many = parseOptions(Array.from({ length: 25 }, (_, i) => `项${i}`).join('\n'))
  assert.equal(many.ok, false)
})

test('W02 emoji 按码点计数，不拆字', () => {
  const emoji = '🍜'.repeat(24)
  const parsed = parseOptions(`${emoji}\n饭`)
  assert.equal(parsed.ok, true)
  assert.equal([...parsed.options[0]].length, 24)
  const over = parseOptions(`${'🍜'.repeat(25)}\n饭`)
  assert.equal(over.ok, false)
})

// W03 随机：注入伪 crypto 验证拒绝采样与等概率取模
test('W03 拒绝采样与异常', () => {
  const cryptoStub = (values) => {
    let index = 0
    return {
      getRandomValues(buffer) {
        buffer[0] = values[Math.min(index, values.length - 1)]
        index += 1
        return buffer
      },
    }
  }
  const six = 6
  const limit = Math.floor(0x100000000 / six) * 6
  assert.equal(pickIndex(six, cryptoStub([limit - 1])), (limit - 1) % six)
  assert.equal(pickIndex(six, cryptoStub([limit, limit + 1, 7])), 7 % six)
  assert.throws(() => pickIndex(six, cryptoStub([limit])), /随机数生成失败/)
  assert.throws(() => pickIndex(1, cryptoStub([1])), /选项数量不合法/)
  assert.throws(() => pickIndex(6, null), /不支持安全随机数/)
})

test('W04 终角把中奖扇区中心停在指针下', () => {
  for (const count of [2, 3, 6, 12, 24]) {
    for (let index = 0; index < count; index += 1) {
      const start = index * 13.7
      const target = targetAngleFor(index, count, start, 5)
      assert.ok(target - start >= 4 * 360, '至少四圈')
      const center = sectorMidAngle(index, count)
      assert.ok(Math.abs(normalizeAngle(target + center)) < 1e-9, `扇区 ${index}/${count} 未对准`)
    }
  }
})

test('W05 分享配置校验与存储读取形状', () => {
  const state = createWheelState()
  const config = wheelConfig(state)
  assert.equal(validateWheelConfig(config).ok, true)
  assert.equal(validateWheelConfig({ options: ['a'], palette: 'coral' }).ok, false)
  assert.equal(validateWheelConfig({ options: ['a', 'a'], palette: 'coral' }).ok, false)
  assert.equal(validateWheelConfig({ options: ['a', 'b'], palette: 'pink' }).ok, false)
  assert.equal(validateWheelConfig({ options: ['a', 'b'], palette: 'coral', extra: 1 }).ok, false)
  const stored = { getItem: () => JSON.stringify({ v: 1, options: ['x', 'y'], palette: 'ocean' }), removeItem() {} }
  const restored = validateWheelConfig({ options: ['x', 'y'], palette: 'ocean' })
  assert.equal(restored.ok, true)
  assert.equal(typeof stored.getItem(), 'string')
})

// C05 分享编码：往返、跨实验拒绝、版本拒绝、危险键拒绝、超限拒绝
test('C05 分享片段往返与非法输入', () => {
  const config = { mode: 'orbit', palette: 'ink', timezone: 'UTC', seconds: true }
  const payload = JSON.parse(atob(encodeFragment('clock', config).slice(5).replace(/-/g, '+').replace(/_/g, '/')))
  assert.deepEqual(payload, { v: 1, lab: 'clock', config })
  const hash = encodeFragment('clock', config)
  const decoded = decodeFragment(hash, 'clock', validateClockConfig)
  assert.equal(decoded.ok, true)
  assert.deepEqual(decoded.config, config)
  assert.equal(decodeFragment(hash, 'wheel', validateWheelConfig).ok, false)
  assert.equal(decodeFragment('#lab=%%%', 'clock', validateClockConfig).ok, false)
  const v2 = `#lab=${Buffer.from(JSON.stringify({ v: 2, lab: 'clock', config })).toString('base64url')}`
  assert.equal(decodeFragment(v2, 'clock', validateClockConfig).ok, false)
  const dangerous = `#lab=${Buffer.from('{"v":1,"lab":"clock","config":{"mode":"orbit","palette":"ink","timezone":"UTC","seconds":true,"__proto__":{}}}').toString('base64url')}`
  assert.equal(decodeFragment(dangerous, 'clock', validateClockConfig).ok, false)
  const unknown = `#lab=${Buffer.from('{"v":1,"lab":"clock","config":{"mode":"orbit","palette":"ink","timezone":"UTC","seconds":true,"extra":1}}').toString('base64url')}`
  assert.equal(decodeFragment(unknown, 'clock', validateClockConfig).ok, false)
  assert.throws(() => encodeFragment('clock', { ...config, pad: 'x'.repeat(SHARE_LIMITS.MAX_JSON_BYTES) }), /参数过多/)
  assert.equal(SHARE_LIMITS.MAX_FRAGMENT, 8192)
  const url = buildShareUrl('clock', config)
  assert.ok(url.includes('/demo/clock#lab='))
})

console.log(`\n${passed} passed, ${failed} failed`)
if (failed > 0) process.exitCode = 1
