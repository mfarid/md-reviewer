<script setup lang="ts">
import type { Coverage } from './api'

const props = defineProps<{ counts: Coverage; compact?: boolean }>()
function percent(n: number) {
  const total = props.counts.total
  if (!total || !n) return '0%'
  const value = Math.round(n * 100 / total)
  if (!value) return '<1%'
  return value === 100 && n < total ? '>99%' : value + '%'
}
</script>
<template>
  <span class="line-progress" :class="{ compact }"
    title="Nonblank lines in reviewed sections or commented paragraphs. Overlapping lines count once.">
    <progress aria-label="Line coverage" :value="counts.covered" :max="counts.total || 1"></progress>
    <strong>{{ percent(counts.covered) }} covered</strong>
    <span v-if="!compact">{{ counts.covered }} of {{ counts.total }} lines</span>
    <span>{{ percent(counts.reviewed) }} reviewed</span>
    <span>{{ percent(counts.commented) }} commented</span>
    <slot />
  </span>
</template>
