<template>
  <svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <g v-if="kind==='sun'||kind==='partly'" class="weather-sun" :transform="kind==='partly'?'translate(-8 -8) scale(.88)':''"><circle cx="32" cy="30" r="11"/><path d="M32 8v5m0 34v5M10 30h5m34 0h5M16 14l4 4m24 24 4 4M16 46l4-4m24-24 4-4"/></g>
    <path v-if="kind==='moon'" class="weather-moon" d="M48 36A19 19 0 0 1 27 13a20 20 0 1 0 21 23Z"/>
    <path v-if="!['sun','moon'].includes(kind)" class="weather-cloud" d="M17 45a10 10 0 0 1-1-20 15 15 0 0 1 28-3 12 12 0 1 1 5 23Z"/>
    <path v-if="kind==='rain'" class="weather-rain" d="m22 51-3 7m14-7-3 7m14-7-3 7"/>
    <path v-if="kind==='thunder'" class="weather-sun" d="m34 44-8 10h8l-5 9"/>
    <path v-if="kind==='snow'" class="weather-rain" d="M22 52v8m-4-4h8m14-4v8m-4-4h8"/>
    <path v-if="kind==='fog'" class="weather-fog" d="M14 51h36M20 57h25"/>
  </svg>
</template>
<script setup>defineProps({kind:{type:String,default:'cloud'}})</script>
<style scoped>svg{display:block;width:100%;height:100%;overflow:visible}.weather-sun{color:#e5a833;fill:#e5a83314}.weather-moon{color:#a39bdc;fill:#a39bdc14}.weather-cloud{color:var(--lab-muted);fill:color-mix(in srgb,var(--lab-muted) 9%,transparent)}.weather-rain{color:#58a7d4}.weather-fog{color:var(--lab-muted)}</style>
