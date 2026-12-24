<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { ArrowRight, BookOpen, FileText, FileUp, LogOut, Monitor, Plus, X } from '@lucide/vue'
import { repository, csrf, type DocumentData } from './api'
import RecentDocuments from './RecentDocuments.vue'
import Reader from './Reader.vue'
import sample from './sample.md?raw'
import MarkdownIt from 'markdown-it'
const imageParser = new MarkdownIt('commonmark')
const imageInput = ref<HTMLInputElement>()
const imageCount = ref(0)
async function attachImages() {
  const files = Array.from(imageInput.value?.files || [])
  if (imageInput.value) imageInput.value.value = ''
  await run(async () => {
    const images = new Map<string, string>()
    for (const file of files) {
      if (!/^image\/(png|jpeg|gif|webp|avif)$/.test(file.type)) throw Error('Choose PNG, JPEG, GIF, WebP or AVIF images.')
      if (file.size > 700000) throw Error('Companion images must fit within the 1 MiB document limit.')
      const url = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader(); reader.onload = () => resolve(String(reader.result)); reader.onerror = reject; reader.readAsDataURL(file)
      })
      images.set(file.name, url)
    }
    let text = source.value
    let attached = 0
    for (const token of imageParser.parse(text, {})) {
      for (const child of token.children || []) {
        if (child.type !== 'image') continue
        const src = child.attrGet('src') || ''
        if (/^(?:[a-z]+:|\/\/)/i.test(src)) continue
        let name: string
        try { name = decodeURIComponent(src.split('/').pop() || '') } catch { continue }
        const image = images.get(name)
        if (image) { text = text.split(src).join(image); attached++ }
      }
    }
    if (!attached) throw Error('No selected image names match relative image links in this Markdown.')
    if (new Blob([text]).size > 1024 * 1024) throw Error('Markdown with embedded images exceeds 1 MiB. Use smaller images or web image URLs.')
    changeSource(text, filename.value)
    imageCount.value = attached
  })
}

defineProps<{ username: string, localMode: boolean }>()
const current = shallowRef<DocumentData>()
const workspaces = ref<{id: string; name: string}[]>([])
const workspace = ref(localStorage.getItem('mdreviewer.workspace') || '')
async function addWorkspace() {
  const name = prompt('Workspace name (for example, Personal or a project name)')
  if (!name?.trim()) return
  await run(async () => {
    const target = await repository.addWorkspace(name.trim())
    workspaces.value = await repository.workspaces()
    workspace.value = target.id
    localStorage.setItem('mdreviewer.workspace', workspace.value)
  })
}
function selectWorkspace() { localStorage.setItem('mdreviewer.workspace', workspace.value) }

const source = ref('')
const filename = ref('')
const busy = ref(false)
const error = ref('')
const dirty = ref(false)
const backupInput = ref<HTMLInputElement>()
const input = ref<HTMLInputElement>()
let requestId = crypto.randomUUID()

function changeSource(value: string, name = '') {
  imageCount.value = 0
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
    current.value = await repository.move(current.value, workspace.value)
    changeSource('')
    history.pushState(null, '', '#' + current.value.id)
    window.scrollTo(0, 0)
  })
}
function openDocument(id?: string) {
  if (id && source.value && !confirm('Discard the current import?')) return
  run(async () => {
    current.value = id ? await repository.get(id) : await repository.create(source.value, filename.value, requestId, workspace.value)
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
    workspaces.value = await repository.workspaces()
    if (!workspaces.value.some(w => w.id === workspace.value)) workspace.value = workspaces.value[0].id
    if (id) current.value = await repository.get(id)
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
    <a class="brand" href="/"><img src="/assets/mark.svg" alt="" width="34" height="34">MD Reviewer</a>
    <span class="local"><Monitor :size="16" /> Local workspace</span>
    <form v-if="!localMode" method="post" action="/logout/">
      <input type="hidden" name="csrfmiddlewaretoken" :value="csrf()">
      <span class="username">{{ username }}</span>
      <button class="quiet" title="Sign out" aria-label="Sign out"><LogOut :size="17" /></button>
    </form>
  </header>
  <Reader v-if="current" :key="current.version" v-model:doc="current" v-model:dirty="dirty" />
  <main v-else class="library">
    <div class="row workspace-picker">
      <label>Workspace <select aria-label="Workspace" v-model="workspace" :disabled="busy" @change="selectWorkspace"><option v-for="w in workspaces" :key="w.id" :value="w.id">{{ w.name }}</option></select></label>
      <button :disabled="busy" @click="addWorkspace">New workspace</button>
    </div>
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
        <div class="row"><button type="button" class="quiet" :disabled="busy || !source" @click="imageInput?.click()">Attach companion images</button><small v-if="imageCount">{{ imageCount }} images embedded</small></div>
        <input ref="imageInput" type="file" hidden multiple accept="image/png,image/jpeg,image/gif,image/webp,image/avif" @change="attachImages">
        <p class="hint">Markdown or UTF-8 text · Up to 1 MiB including embedded images</p>
        <p class="hint">Use <code>## Heading</code> for each review section. Plain text works too.</p>
        <p v-if="error" role="alert">{{ error }}</p>
        <div class="row">
          <button type="button" class="quiet" :disabled="busy" @click="!source && changeSource(sample)" v-if="!source"><BookOpen /> Try example</button>
          <button type="button" class="quiet" :disabled="busy" v-else @click="changeSource('')">Clear</button>
          <button class="primary" :disabled="busy || !source.trim()">Open document <ArrowRight /></button>
        </div>
      </form>
      <RecentDocuments v-if="workspace" :key="workspace" :workspace="workspace" :workspaces="workspaces" :busy="busy" @open="openDocument" />
    </div>
  </main>
</template>
