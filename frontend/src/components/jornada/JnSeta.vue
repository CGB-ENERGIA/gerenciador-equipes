<template>
  <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="{ esq: 'M10 3 5 8l5 5', baixo: 'M3 6l5 5 5-5', x: 'M4 4l8 8M12 4l-8 8' }[lado] || 'M6 3l5 5-5 5'" /></svg>
</template>

<script setup>
defineProps({ lado: { type: String, default: 'dir' } })
</script>
