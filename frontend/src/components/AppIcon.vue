<template><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path v-for="(path, i) in paths[name] || paths.grid" :key="i" :d="path" /></svg></template>
<script setup>
defineProps({ name: { type: String, default: 'grid' } })
const paths = {
  grid: ['M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z'],
  home: ['m3 10 9-7 9 7', 'M5 9v12h5v-7h4v7h5V9'],
  user: ['M20 21v-2a6 6 0 0 0-6-6h-4a6 6 0 0 0-6 6v2', 'M16 5a4 4 0 1 1-8 0 4 4 0 0 1 8 0'],
  users: ['M16 21v-2a5 5 0 0 0-5-5H8a5 5 0 0 0-5 5v2', 'M14 6a4 4 0 1 1-8 0 4 4 0 0 1 8 0', 'M17 3a4 4 0 0 1 0 8 M21 21v-2a5 5 0 0 0-3-4.6'],
  shield: ['m12 3 8 3v5c0 5-4 8-8 10-4-2-8-5-8-10V6z', 'm8 12 3 3 5-6'],
  monitor: ['M3 3h18v13H3z M8 21h8 M12 16v5', 'm6 10 3-3 3 5 3-4h3'],
  activity: ['M3 12h4l3-8 4 16 3-8h4'],
  file: ['M14 2H5v20h14V7z M14 2v6h5 M8 12h8 M8 16h6'],
  filter: ['M4 6h16 M7 12h10 M10 18h4'],
  bookmark: ['M6 4h12v17l-6-4-6 4z'],
  settings: ['M12 8a4 4 0 1 1 0 8 4 4 0 0 1 0-8', 'm10 2-.7 3-2 1.2-3-.8L2.5 9l2.3 2v2L2.5 15l1.8 3.6 3-.8 2 1.2.7 3h4l.7-3 2-1.2 3 .8 1.8-3.6-2.3-2v-2l2.3-2-1.8-3.6-3 .8-2-1.2L14 2z'],
  arrow: ['M5 12h14 m-5-5 5 5-5 5'], menu: ['M4 6h16 M4 12h16 M4 18h16'], close: ['m6 6 12 12 M18 6 6 18'],
  logout: ['M9 4H4v16h5 M9 12h12 m-4-4 4 4-4 4'],
  chevron: ['m9 5 7 7-7 7'], refresh: ['M20 7a9 9 0 1 0 1 9 M20 3v5h-5'],
  lock: ['M5 10h14v11H5z M8 10V6a4 4 0 0 1 8 0v4'],
  check: ['m5 12 4 4L19 6'], globe: ['M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M3 12h18 M12 3c5 5 5 13 0 18-5-5-5-13 0-18'],
  clock: ['M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M12 7v5l3 2'],
  search: ['M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0', 'm15 15 6 6'],
  copy: ['M9 8h12v13H9z', 'M15 8V3H3v13h6'],
  mail: ['M3 5h18v14H3z', 'm3 6 9 7 9-7'],
  github: ['M9 19c-4 1-4-2-6-2', 'M9 22v-4c0-1 .1-1.5.7-2-3-.3-6.2-1.5-6.2-6A4.7 4.7 0 0 1 5 6.5 4.4 4.4 0 0 1 5 3s1-.3 4 1.5a13 13 0 0 1 6 0C18 2.7 19 3 19 3a4.4 4.4 0 0 1 0 3.5 4.7 4.7 0 0 1 1.5 3.5c0 4.5-3.2 5.7-6.2 6 .6.5.7 1.3.7 2v4'],
  sun: ['M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0', 'M12 2v2 M12 20v2 M2 12h2 M20 12h2 m-3-7 1.4-1.4 M5.6 18.4 7 17 M3.6 3.6 5 5 m14 14 1.4 1.4'],
  moon: ['M20.5 13.5A8.5 8.5 0 0 1 10.5 3 8.5 8.5 0 1 0 20.5 13.5'],
  terminal: ['m4 5 6 6-6 6 M13 19h7'],
  layers: ['m12 3 10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5'],
  sparkles: ['m12 3 2.4 6.6L21 12l-6.6 2.4L12 21l-2.4-6.6L3 12l6.6-2.4z', 'M20 2v4 M18 4h4 M3 18v4 M1 20h4'],
}
</script>
