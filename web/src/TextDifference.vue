<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue'
import type { DiffMode, Part } from './diff'

const props = defineProps<{ before: string; after: string; from: number; to: number }>()
const mode = ref<DiffMode | 'Side by side'>('Lines')
const spaces = ref(false)
const parts = shallowRef<Part[]>([])
const loading = ref(false)
const failed = ref(false)
const modes = computed(() => props.before.length + props.after.length <= 24000
  ? ['Lines', 'Words', 'Side by side'] as const : ['Lines', 'Side by side'] as const)

watch(() => [props.before, props.after, mode.value] as const, ([before, after, view], _, cleanup) => {
  parts.value = []
  failed.value = loading.value = false
  if (view === 'Side by side') return
  if (view === 'Words' && before.length + after.length > 24000) { mode.value = 'Lines'; return }
  loading.value = true
  let worker: Worker
  try { worker = new Worker(new URL('./compare.worker.ts', import.meta.url), { type: 'module' }) }
  catch { failed.value = true; loading.value = false; return }
  const timer = setTimeout(() => finish(null), 1800)
  function stop() {
    clearTimeout(timer)
    worker.terminate()
  }
  function finish(value: Part[] | null) {
    stop()
    failed.value = value === null
    loading.value = false
    parts.value = value ?? []
  }
  cleanup(stop)
  worker.onerror = () => finish(null)
  worker.onmessage = e => finish(e.data)
  worker.postMessage({ before, after, mode: view })
}, { immediate: true })

function display(part: Part) {
  let text = part.value
  if (spaces.value) text = text.replace(/ /g, '·').replace(/\t/g, '→   ').replace(/\n/g, '↵\n')
  if (mode.value === 'Lines' && part.kind !== 'same' && !text.endsWith('\n')) text += ' ⟨no final newline⟩\n'
  return text
}
</script>
<template>
  <div class="diff-view">
    <div class="actions diff-modes">
      <button v-for="name in modes" :key="name" class="quiet" :aria-pressed="mode === name" @click="mode = name">{{ name }}</button>
      <label v-if="mode !== 'Side by side' && !failed" class="check push"><input type="checkbox" v-model="spaces">Show whitespace</label>
    </div>
    <p v-if="loading" role="status">Comparing text…</p>
    <template v-else-if="failed || mode === 'Side by side'">
      <p class="notice" v-if="failed">Highlights unavailable for this comparison. Both sources are shown below.</p>
      <div class="compare">
        <label>Original · v{{ from }}<textarea readonly :value="before" spellcheck="false"></textarea></label>
        <label>Revision · v{{ to }}<textarea readonly :value="after" spellcheck="false"></textarea></label>
      </div>
    </template>
    <template v-else>
      <div class="diff-key"><span class="deleted">− Removed · v{{ from }}</span><span class="added">+ Added · v{{ to }}</span></div>
      <pre class="diff-text" :class="{ unified: mode === 'Lines' }" tabindex="0"><span v-for="(part, i) in parts" :key="i" :class="part.kind">{{ display(part) }}</span></pre>
    </template>
  </div>
</template>
