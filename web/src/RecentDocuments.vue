<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { FileText, MessageSquare, Search, X } from '@lucide/vue'
import { repository, type Recent } from './api'
import LineProgress from './LineProgress.vue'

const props = defineProps<{ workspace: string; workspaces: {id: string; name: string}[]; busy: boolean }>()
defineEmits<{ open: [id: string] }>()
const query = ref('')
const contents = ref(false)
const results = ref<Recent[]>([])
const count = ref(0)
const page = ref(1)
const waiting = ref(false)
const error = ref('')
const search = ref<HTMLInputElement>()
const term = computed(() => query.value.trim())
const refresh = ref(0)
watch([term, contents], () => { page.value = 1 }, { flush: 'sync' })
watch([term, contents, page, refresh], (_, __, cleanup) => {
  let current = true
  waiting.value = true
  error.value = ''
  const timer = setTimeout(async () => {
    try {
      const data = await repository.page(props.workspace, page.value, term.value, contents.value)
      if (current) { results.value = data.results; count.value = data.count; page.value = Math.min(page.value, Math.max(1, Math.ceil(data.count / 20))) }
    } catch (e) { if (current) error.value = (e as Error).message }
    finally { if (current) waiting.value = false }
  }, 220)
  cleanup(() => { current = false; clearTimeout(timer) })
}, { immediate: true })
async function remove(d: Recent) {
  if (!confirm('Remove “' + d.title + '” and all its reviews and history? The original file on disk will remain.')) return
  try { await repository.remove(await repository.get(d.id)); refresh.value++ }
  catch (e) { error.value = (e as Error).message }
}
async function move(d: Recent, event: Event) {
  const select = event.target as HTMLSelectElement
  const target = select.value
  select.value = ''
  if (!target) return
  try { await repository.move(await repository.get(d.id), target); refresh.value++ }
  catch (e) { error.value = (e as Error).message }
}
</script>
<template>
  <section class="recent">
    <div class="row">
      <h2>Recent documents</h2>
      <small role="status">{{ waiting ? 'Searching…' : count + ' documents' }}</small>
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
    <div v-for="d in results" :key="d.id" class="recent-item">
    <button :disabled="busy || waiting" class="document-open" @click="$emit('open', d.id)">
      <span class="row">
        <strong>{{ d.title }}</strong>
        <span class="count"><MessageSquare :size="13" /> {{ d.comment_count }}</span>
      </span>
      <small>{{ d.section_count }} section{{ d.section_count === 1 ? '' : 's' }}
        · {{ new Date(d.updated_at).toLocaleDateString() }}</small>
      <LineProgress v-if="d.coverage" :counts="d.coverage" compact />
    </button>
    <div class="row document-actions">
      <select aria-label="Move document to workspace" :disabled="busy || waiting" @change="move(d, $event)">
        <option value="">Move to…</option><option v-for="w in workspaces.filter(w => w.id !== workspace)" :key="w.id" :value="w.id">{{ w.name }}</option>
      </select>
      <button :disabled="busy || waiting" @click="remove(d)">Remove</button>
    </div>
    </div>
    <div class="row pager">
      <button :disabled="page <= 1 || waiting" @click="page--">Previous</button>
      <small>Page {{ page }} of {{ Math.max(1, Math.ceil(count / 20)) }}</small>
      <button :disabled="page * 20 >= count || waiting" @click="page++">Next</button>
    </div>
  </section>
</template>
