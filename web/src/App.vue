<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { ArrowRight, BookOpen, FileText, FileUp, LogOut, MessageSquare, Monitor, Plus, X } from '@lucide/vue'
import { repository, csrf, type DocumentData, type Recent } from './api'
import Reader from './Reader.vue'
import sample from './sample.md?raw'

defineProps<{ username: string }>()
const current = shallowRef<DocumentData>()
const recent = ref<Recent[]>([])
const source = ref('')
const filename = ref('')
const busy = ref(false)
const error = ref('')
const dirty = ref(false)
const backupInput = ref<HTMLInputElement>()
const input = ref<HTMLInputElement>()
let requestId = crypto.randomUUID()

function changeSource(value: string, name = '') {
  source.value = value
  filename.value = name
  requestId = crypto.randomUUID()
  error.value = ''
}
async function run(task: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try { await task() }
  catch (e) { error.value = (e as Error).message }
  finally { busy.value = false }
}
function pick() {
  const file = input.value?.files?.[0]
  if (!file) return
  input.value!.value = ''
  run(async () => {
    if (file.size > 1024 * 1024) throw Error('Choose a file up to 1 MiB.')
    let text
    try {
      text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
    } catch { throw Error('Choose a UTF-8 Markdown or plain text file.') }
    if (!text.trim() || text.includes('\0')) throw Error('Choose a nonempty text file.')
    changeSource(text, file.name)
  })
}
function restore() {
  const file = backupInput.value?.files?.[0]
  if (!file) return
  backupInput.value!.value = ''
  if (source.value && !confirm('Discard the current import?')) return
  run(async () => {
    if (file.size > 20 * 1024 * 1024) throw Error('Choose a JSON backup up to 20 MiB.')
    current.value = await repository.restore(file)
    changeSource('')
    history.pushState(null, '', '#' + current.value.id)
    window.scrollTo(0, 0)
  })
}
function openDocument(id?: string) {
  if (id && source.value && !confirm('Discard the current import?')) return
  run(async () => {
    current.value = id ? await repository.get(id) : await repository.create(source.value, filename.value, requestId)
    changeSource('')
    history.pushState(null, '', '#' + current.value.id)
    window.scrollTo(0, 0)
  })
}
function load() {
  const id = location.hash.slice(1)
  if (dirty.value && !confirm('Discard unsaved edits?')) {
    history.pushState(null, '', '#' + current.value!.id)
    return
  }
  dirty.value = false
  current.value = undefined
  run(async () => {
    recent.value = await repository.list()
    if (id && recent.value.some(d => d.id === id)) current.value = await repository.get(id)
  })
}
function warn(event: BeforeUnloadEvent) {
  if (dirty.value || source.value) { event.preventDefault(); event.returnValue = true }
}
onMounted(() => {
  load()
  window.addEventListener('popstate', load)
  window.addEventListener('beforeunload', warn)
})
onBeforeUnmount(() => {
  window.removeEventListener('popstate', load)
  window.removeEventListener('beforeunload', warn)
})
</script>

<template>
  <header class="sitebar">
    <a class="brand" href="/"><img src="/assets/mark.svg" alt="" width="34" height="34">MD Reader</a>
    <span class="local"><Monitor :size="16" /> Local workspace</span>
    <form method="post" action="/logout/">
      <input type="hidden" name="csrfmiddlewaretoken" :value="csrf()">
      <span class="username">{{ username }}</span>
      <button class="quiet" title="Sign out" aria-label="Sign out"><LogOut :size="17" /></button>
    </form>
  </header>
  <Reader v-if="current" :key="current.version" v-model:doc="current" v-model:dirty="dirty" />
  <main v-else class="library">
    <div class="eyebrow">Workspace</div>
    <div class="row library-title">
      <h1>Documents</h1>
      <button class="quiet" :disabled="busy" @click="backupInput?.click()">Restore JSON as new document</button>
      <input type="file" hidden ref="backupInput" accept=".json,application/json" @change="restore">
    </div>
    <div class="columns">
      <form class="card import" @submit.prevent="openDocument()">
        <div class="row">
          <h2><Plus />New document</h2>
          <button class="quiet" type="button" :disabled="busy" @click="input?.click()"><FileUp /> Choose file</button>
          <input ref="input" hidden type="file" accept=".md,.markdown,.txt,text/plain,text/markdown" @change="pick">
        </div>
        <div v-if="filename" class="file">
          <FileText />{{ filename }}
          <button type="button" class="quiet" aria-label="Remove file" @click="changeSource('')"><X /></button>
        </div>
        <textarea aria-label="Markdown" :value="source" :readonly="!!filename || busy"
          placeholder="Paste Markdown or plain text here…" spellcheck="false"
          @input="changeSource(($event.target as HTMLTextAreaElement).value)"></textarea>
        <p class="hint">Markdown or UTF-8 text · Up to 1 MiB</p>
        <p class="hint">Use <code>## Heading</code> for each review section. Plain text works too.</p>
        <p v-if="error" role="alert">{{ error }}</p>
        <div class="row">
          <button type="button" class="quiet" :disabled="busy" @click="!source && changeSource(sample)" v-if="!source"><BookOpen /> Try example</button>
          <button type="button" class="quiet" :disabled="busy" v-else @click="changeSource('')">Clear</button>
          <button class="primary" :disabled="busy || !source.trim()">Open document <ArrowRight /></button>
        </div>
      </form>
      <section class="recent">
        <h2>Recent documents</h2>
        <div v-if="!recent.length && !busy" class="empty">
          <FileText :size="30" />
          <strong>No documents yet</strong>
          <p>Your documents and comments will be saved on this Mac.</p>
        </div>
        <button v-for="d in recent" :key="d.id" :disabled="busy" class="recent-item" @click="openDocument(d.id)">
          <FileText /><span><strong>{{ d.title }}</strong>
            <small>{{ d.section_count }} section{{ d.section_count === 1 ? '' : 's' }}
              · {{ new Date(d.updated_at).toLocaleDateString() }}</small></span>
          <span class="count"><MessageSquare :size="14" /> {{ d.comment_count }}</span>
        </button>
      </section>
    </div>
  </main>
</template>
