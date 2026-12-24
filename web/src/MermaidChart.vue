<script setup lang="ts">
import { ref, watch, useId } from 'vue'
const props = defineProps<{ source: string }>()
const svg = ref('')
const error = ref('')
const id = 'mermaid-' + useId().replace(/[^a-z0-9]/gi, '')
watch(() => props.source, async (source, _, cleanup) => {
  let current = true
  cleanup(() => { current = false })
  svg.value = ''; error.value = ''
  try {
    if (source.length > 50000) throw Error('Diagram exceeds the 50,000 character limit.')
    const { default: mermaid } = await import('mermaid')
    mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', maxTextSize: 50000,
      suppressErrorRendering: true, flowchart: { htmlLabels: false },
      secure: ['securityLevel', 'startOnLoad', 'maxTextSize', 'maxEdges', 'suppressErrorRendering', 'secure'] })
    const rendered = await mermaid.render(id, source)
    if (current) svg.value = rendered.svg
  } catch { if (current) error.value = 'Could not render this Mermaid diagram. Check its syntax.' }
}, { immediate: true })
</script>
<template>
  <figure class="mermaid-chart">
    <img v-if="svg" :src="'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg)" alt="Mermaid diagram">
    <p v-else role="status">{{ error || 'Rendering diagram…' }}</p>
    <details><summary>Diagram source</summary><pre><code>{{ source }}</code></pre></details>
  </figure>
</template>
