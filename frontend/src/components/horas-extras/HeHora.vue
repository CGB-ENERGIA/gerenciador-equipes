<template>
  <span v-if="m < 0" class="neg">{{ fmt(m) }}</span>
  <template v-else>{{ fmt(m) }}</template>
</template>

<script setup>
import { fmt } from '../../utils/he/formato'

defineProps({ m: { type: Number, default: 0 } })
</script>
