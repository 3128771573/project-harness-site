import { defineStore } from 'pinia'
import { refreshSiteAppearance } from '../utils/siteAppearance'

const STORAGE_KEY = 'harness-theme'
let transitionTimer

function getSystemTheme() {
  if (typeof window !== 'undefined' && window.matchMedia) {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  }
  return 'light'
}

export const useThemeStore = defineStore('theme', {
  state: () => ({
    // 'light' | 'dark' | 'system'
    theme: 'system',
    systemTheme: getSystemTheme(),
  }),

  getters: {
    /** 实际生效的主题（system 解析后） */
    effectiveTheme: (state) => {
      if (state.theme === 'system') return state.systemTheme
      return state.theme
    },
  },

  actions: {
    /** 初始化：读取 localStorage + 应用主题到 html */
    init() {
      let saved = null
      try {
        const raw = localStorage.getItem(STORAGE_KEY)
        if (raw) {
          const parsed = JSON.parse(raw)
          if (['light', 'dark', 'system'].includes(parsed.theme)) {
            saved = parsed.theme
          }
        }
      } catch { /* ignore */ }
      this.theme = saved || (window.location.pathname === '/' ? 'dark' : 'system')
      this.apply()
    },

    /** 应用当前主题到 <html data-theme> */
    apply() {
      const root = document.documentElement
      const changed = root.getAttribute('data-theme') !== this.effectiveTheme
      const initialized = root.classList.contains('theme-initialized')
      root.classList.add('theme-initialized')
      const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
      if (!initialized || reduced) {
        clearTimeout(transitionTimer)
        root.classList.remove('theme-transition')
      } else if (changed) {
        // Enable color transitions before changing the palette. Keep the class on
        // rapid changes so CSS can retarget from the currently displayed colors.
        clearTimeout(transitionTimer)
        root.classList.add('theme-transition')
        transitionTimer = setTimeout(() => root.classList.remove('theme-transition'), 650)
      }
      document.documentElement.setAttribute('data-theme', this.effectiveTheme)
      refreshSiteAppearance()
    },

    /** 切换主题 */
    setTheme(theme) {
      if (!['light', 'dark', 'system'].includes(theme)) return
      this.theme = theme
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify({ theme }))
      } catch { /* ignore */ }
      this.apply()
    },

    /** 监听系统主题变化（仅在 system 模式生效） */
    watchSystem() {
      if (typeof window === 'undefined' || !window.matchMedia) return
      const mq = window.matchMedia('(prefers-color-scheme: dark)')
      this.systemTheme = mq.matches ? 'dark' : 'light'
      const handler = () => {
        this.systemTheme = mq.matches ? 'dark' : 'light'
        if (this.theme === 'system') this.apply()
      }
      if (mq.addEventListener) {
        mq.addEventListener('change', handler)
      } else if (mq.addListener) {
        mq.addListener(handler)
      }
      this._systemHandler = handler
    },
  },
})
