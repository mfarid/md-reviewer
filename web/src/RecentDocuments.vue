<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { FileText, MessageSquare, Search, X } from '@lucide/vue'
import { repository, type Recent } from './api'
import LineProgress from './LineProgress.vue'

const props = defineProps<{ documents: Recent[]; busy: boolean }>()
defineEmits<{ open: [id: string] }>()
const query = ref('')
const contents = ref(false)
const matches = ref(new Set<string>())
const waiting = ref(false)
const error = ref('')
const search = ref<HTMLInputElement>()
const term = computed(() => query.value.trim().toLowerCase())
const results = computed(() => props.documents.filter(d =>
  d.title.toLowerCase().includes(term.value) || matches.value.has(d.id)))

watch([term, contents], ([value, includeText], _, cleanup) => {
  matches.value = new Set()
  error.value = ''
  waiting.value = Boolean(includeText && value)
  if (!waiting.value) return
  let current = true
  const timer = setTimeout(async () => {
    try {
      const ids = await repository.search(query.value.trim())
      if (current) matches.value = new Set(ids)
    } catch {
      if (current) error.value = 'Could not search document text. Showing title matches only.'
    } finally {
      if (current) waiting.value = false
    }
  }, 220)
  cleanup(() => { current = false; clearTimeout(timer) })
})
</script>
<template>
  <section class="recent">
    <div class="row">
      <h2>Recent documents</h2>
      <small role="status">{{ waiting ? 'Searching…' : term ? results.length + ' of ' + documents.length : documents.length }}</small>
    </div>
    <div class="search-box">
      <Search :size="17" />
      <input ref="search" type="search" v-model="query" maxlength="200" aria-label="Search documents"
        :placeholder="contents ? 'Search titles and text…' : 'Search document titles…'">
      <button v-if="query" aria-label="Clear document search" @click="query = ''; search?.focus()"><X /></button>
    </div>
    <label class="check search-option"><input type="checkbox" v-model="contents">Include document text</label>
    <p v-if="error" role="alert">{{ error }}</p>
    <div v-if="!results.length && !waiting && !busy" class="empty">
      <FileText :size="30" />
      <strong>{{ term ? 'No matching documents' : 'No documents yet' }}</strong>
      <p>{{ term ? 'Try another search or clear the filter.' : 'Your documents and comments will be saved on this Mac.' }}</p>
    </div>
    <button v-for="d in results" :key="d.id" :disabled="busy" class="recent-item" @click="$emit('open', d.id)">
      <span class="row">
        <strong>{{ d.title }}</strong>
        <span class="count"><MessageSquare :size="13" /> {{ d.comment_count }}</span>
      </span>
      <small>{{ d.section_count }} section{{ d.section_count === 1 ? '' : 's' }}
        · {{ new Date(d.updated_at).toLocaleDateString() }}</small>
      <LineProgress v-if="d.coverage" :counts="d.coverage" compact />
    </button>
  </section>
</template>
