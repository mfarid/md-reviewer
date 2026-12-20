<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Comparison, DocumentData } from './api'
import { changeName, hasChange, sectionText, summary } from './compare'
import { parseDocument } from './markdown'
import TextDifference from './TextDifference.vue'

const props = defineProps<{
  base: DocumentData; title: string; source: string; number: number; report: Comparison | null; initial?: number
}>()
const sections = computed(() => parseDocument(props.source).sections)
const selected = ref(props.initial === undefined ? 'full' : String(props.initial))
const selection = computed(() => {
  if (selected.value === 'full' || !props.report) return {before: props.base.source, after: props.source}
  const removed = selected.value.startsWith('old-')
  const i = Number(selected.value.replace('old-', ''))
  const old = removed ? i : props.report.sections[i].previous
  return {
    before: old === null ? '' : sectionText(props.base.source, props.base.sections[old]),
    after: removed ? '' : sectionText(props.source, sections.value[i]),
  }
})
const carried = computed(() => props.report?.sections.filter(m => m.inherited).length)
const groups = computed(() => props.report?.sections.map((match, i) => ({match, i, label: sections.value[i].label})) ?? [])
</script>
<template>
  <section class="revision-report">
    <p v-if="base.title !== title" class="notice">Title changed from “{{ base.title }}” to “{{ title }}”.</p>
    <template v-if="report">
      <strong>{{ summary(report) }}</strong>
      <p class="hint">{{ carried }} approval{{ carried === 1 ? '' : 's' }} carried forward · {{ report.reattached }} comment{{ report.reattached === 1 ? '' : 's' }} reattached · {{ report.unplaced }} unplaced</p>
      <p v-if="report.duplicate_ids.length || report.ambiguous_paths" class="notice">
        {{ report.duplicate_ids.length ? 'Repeated IDs — ' + report.duplicate_ids.join(', ') + '.' : '' }}
        {{ report.ambiguous_paths ? 'Repeated heading paths.' : '' }} Ambiguous sections count as separate removals and additions.
      </p>
      <div class="report-grid">
        <div class="report-list" aria-label="Revision changes">
          <button :aria-pressed="selected === 'full'" @click="selected = 'full'">Full source</button>
          <button v-for="{match, i, label} in groups.filter(r => hasChange(r.match))" :key="i"
            :aria-pressed="selected === String(i)" @click="selected = String(i)">
            <span>{{ label }}</span><small>{{ changeName(match) }}{{ match.moved ? ' · ' + (match.previous! + 1) + ' → ' + (i + 1) : '' }}</small>
          </button>
          <button v-for="i in report.removed" :key="'old-' + i" :aria-pressed="selected === 'old-' + i"
            @click="selected = 'old-' + i"><span>{{ base.sections[i].label }}</span><small>Removed · {{ i + 1 }}</small></button>
          <details v-if="groups.some(r => !hasChange(r.match))">
            <summary>Unchanged ({{ groups.filter(r => !hasChange(r.match)).length }})</summary>
            <button v-for="{i, label} in groups.filter(r => !hasChange(r.match))" :key="i"
              :aria-pressed="selected === String(i)" @click="selected = String(i)">{{ label }}</button>
          </details>
        </div>
        <TextDifference v-bind="selection" :from="base.number" :to="number" />
      </div>
    </template>
    <TextDifference v-else :before="base.source" :after="source" :from="base.number" :to="number" />
  </section>
</template>
