<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { ArrowRight, BookOpen, ChevronDown, FileText, FileUp, LogOut, Monitor, Plus, X } from '@lucide/vue'
import { repository, csrf, type DocumentData } from './api'
import RecentDocuments from './RecentDocuments.vue'
import Reader from './Reader.vue'
import sample from './sample.md?raw'
import { embedImages, nearbyImages, imageBridge } from './images'
declare global {
  interface Window {
    openMarkdown: (source: string, filename: string) => Promise<string>
    webkit?: { messageHandlers?: { desktop?: { postMessage(command: string): Promise<string> } } }
  }
}
const desktop = window.webkit?.messageHandlers?.desktop
const imageInput = ref<HTMLInputElement>()
const imageCount = ref(0)
let importedImages: Record<string, string> = {}
async function attachImages() {
  const files = Array.from(imageInput.value?.files || [])
  if (imageInput.value) imageInput.value.value = ''
  await run(async () => {
    const { source: text, count: attached } = await embedImages(source.value, files)
    if (!attached) throw Error('No selected image names match relative image links in this Markdown.')
    const existing = importedImages
    changeSource(text, filename.value)
    importedImages = existing
    imageCount.value = attached + Object.keys(existing).length
  })
}

const folderInput = ref<HTMLInputElement>()
const folderMarkdown = shallowRef<File[]>([])
const folderFiles = shallowRef<File[]>([])
async function pickFolder() {
  folderFiles.value = Array.from(folderInput.value?.files || [])
  if (folderInput.value) folderInput.value.value = ''
  folderMarkdown.value = folderFiles.value.filter(file => /\.(md|markdown)$/i.test(file.name))
  if (folderMarkdown.value.length === 1) await importFolderMarkdown(folderMarkdown.value[0])
  else if (!folderMarkdown.value.length) error.value = 'No Markdown files found in this folder.'
}
async function importFolderMarkdown(file: File) {
  await run(async () => {
    if (file.size > 1024 * 1024) throw Error('Choose a file up to 1 MiB.')
    const text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
    const result = await embedImages(text, folderFiles.value, file.webkitRelativePath)
    changeSource(result.source, file.name)
    imageCount.value = result.count
    folderMarkdown.value = []
    folderFiles.value = []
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
    selectWorkspace()
  })
}
function selectWorkspace() {
  localStorage.setItem('mdreviewer.workspace', workspace.value)
  void desktop?.postMessage(workspace.value)
}

const source = ref('')
const filename = ref('')
const busy = ref(false)
const error = ref('')
const dirty = ref(false)
const backupInput = ref<HTMLInputElement>()
const input = ref<HTMLInputElement>()
let requestId = crypto.randomUUID()

function changeSource(value: string, name = '') {
  importedImages = {}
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
    if (imageBridge) {
      const images = await nearbyImages(text)
      importedImages = Object.fromEntries(images)
      imageCount.value = images.size
    }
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
    current.value = id ? await repository.get(id) : await repository.create(source.value, filename.value, requestId, workspace.value, importedImages)
    changeSource('')
    history.pushState(null, '', '#' + current.value.id)
    window.scrollTo(0, 0)
  })
}
async function load() {
  const id = location.hash.slice(1)
  if (dirty.value && !confirm('Discard unsaved edits?')) {
    history.pushState(null, '', '#' + current.value!.id)
    return
  }
  dirty.value = false
  current.value = undefined
  await run(async () => {
    workspaces.value = await repository.workspaces()
    if (desktop) workspace.value = await desktop.postMessage('workspace')
    if (!workspaces.value.some(w => w.id === workspace.value)) workspace.value = (workspaces.value.find(w => w.name === 'Personal') ?? workspaces.value[0]).id
    if (id) current.value = await repository.get(id)
  })
}
function warn(event: BeforeUnloadEvent) {
  if (dirty.value || source.value) { event.preventDefault(); event.returnValue = true }
}
onMounted(() => {
  const loaded = load()
  window.openMarkdown = async (text, name) => {
    await loaded
    if (busy.value || dirty.value || source.value) return 'Finish the current edit or import first.'
    busy.value = true
    try {
      const images = await nearbyImages(text)
      current.value = await repository.create(text, name, crypto.randomUUID(), workspace.value, Object.fromEntries(images))
      changeSource('')
      history.pushState(null, '', '#' + current.value.id)
      window.scrollTo(0, 0)
      return ''
    } catch (e) { return (e as Error).message }
    finally { busy.value = false }
  }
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
      <label class="workspace-label">Workspace
        <span class="workspace-select">
          <select aria-label="Workspace" v-model="workspace" :disabled="busy" @change="selectWorkspace"><option v-for="w in workspaces" :key="w.id" :value="w.id">{{ w.name }}</option></select>
          <ChevronDown :size="16" aria-hidden="true" />
        </span>
      </label>
      <button class="workspace-create" :disabled="busy" @click="addWorkspace"><Plus :size="16" />New workspace</button>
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
          <button class="quiet" type="button" :disabled="busy" @click="folderInput?.click()">Choose folder with images</button>
          <button v-if="desktop" class="quiet" type="button" :disabled="busy || !!source" @click="desktop.postMessage('path')">Open by path…</button>
          <input ref="folderInput" hidden type="file" webkitdirectory multiple @change="pickFolder">
          <input ref="input" hidden type="file" accept=".md,.markdown,.txt,text/plain,text/markdown" @change="pick">
        </div>
        <label v-if="folderMarkdown.length">Choose Markdown in this folder
          <select @change="importFolderMarkdown(folderMarkdown[Number(($event.target as HTMLSelectElement).value)])">
            <option disabled selected>Select a file…</option>
            <option v-for="(file, index) in folderMarkdown" :key="file.webkitRelativePath" :value="index">{{ file.webkitRelativePath }}</option>
          </select>
        </label>
        <div v-if="filename" class="file">
          <FileText />{{ filename }}
          <button type="button" class="quiet" aria-label="Remove file" @click="changeSource('')"><X /></button>
        </div>
        <textarea aria-label="Markdown" :value="source" :readonly="!!filename || busy"
          placeholder="Paste Markdown or plain text here…" spellcheck="false"
          @input="changeSource(($event.target as HTMLTextAreaElement).value)"></textarea>
        <div class="row"><button type="button" class="quiet" :disabled="busy || !source" @click="imageInput?.click()">Attach companion images</button><small v-if="imageCount">{{ imageCount }} images included</small></div>
        <input ref="imageInput" type="file" hidden multiple accept="image/png,image/jpeg,image/gif,image/webp,image/avif,image/svg+xml,.svg" @change="attachImages">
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
