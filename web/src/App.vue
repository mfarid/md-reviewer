<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { ChevronDown, FolderOpen, FileUp, LogOut, Monitor, Plus, Route } from '@lucide/vue'
import { repository, csrf, type DocumentData } from './api'
import RecentDocuments from './RecentDocuments.vue'
import Reader from './Reader.vue'
import { embedImages, nearbyImages } from './images'
declare global {
  interface Window {
    openMarkdown: (source: string, filename: string) => Promise<string>
    webkit?: { messageHandlers?: { desktop?: { postMessage(command: string): Promise<string> } } }
  }
}
const desktop = window.webkit?.messageHandlers?.desktop
const dragging = ref(false)
const folderInput = ref<HTMLInputElement>()
const folderMarkdown = shallowRef<File[]>([])
const folderFiles = shallowRef<File[]>([])
async function pickFolder() {
  error.value = ''
  folderFiles.value = Array.from(folderInput.value?.files || [])
  if (folderInput.value) folderInput.value.value = ''
  folderMarkdown.value = folderFiles.value.filter(file => /\.(md|markdown)$/i.test(file.name))
  if (folderMarkdown.value.length === 1) await importFile(folderMarkdown.value[0], true)
  else if (!folderMarkdown.value.length) {
    folderFiles.value = []
    error.value = 'No Markdown files found in this folder.'
  }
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

const busy = ref(false)
const error = ref('')
const dirty = ref(false)
const backupInput = ref<HTMLInputElement>()
const input = ref<HTMLInputElement>()
async function run(task: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try { await task() }
  catch (e) { error.value = (e as Error).message }
  finally { busy.value = false }
}
function showDocument(doc: DocumentData) {
  folderMarkdown.value = []
  folderFiles.value = []
  current.value = doc
  history.pushState(null, '', '#' + doc.id)
  window.scrollTo(0, 0)
}
async function createReview(text: string, name: string, folder = false) {
  const images = folder ? {} : Object.fromEntries(await nearbyImages(text))
  showDocument(await repository.create(text, name, crypto.randomUUID(), workspace.value, images))
}
function importFile(file: File, folder = false) {
  if (busy.value) return
  return run(async () => {
    if (!/\.(md|markdown|txt)$/i.test(file.name)) throw Error('Choose a .md, .markdown or .txt file.')
    if (file.size > 1024 * 1024) throw Error('Choose a file up to 1 MiB.')
    let text
    try {
      text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
    } catch { throw Error('Choose a UTF-8 Markdown or plain text file.') }
    if (!text.trim() || text.includes('\0')) throw Error('Choose a nonempty text file.')
    if (folder) text = (await embedImages(text, folderFiles.value, file.webkitRelativePath)).source
    await createReview(text, file.name, folder)
  })
}
function pick() {
  const file = input.value?.files?.[0]
  if (!file) return
  input.value!.value = ''
  importFile(file)
}
function drop(event: DragEvent) {
  dragging.value = false
  if (busy.value) return
  const files = event.dataTransfer?.files
  if (files?.length !== 1) {
    error.value = 'Drop one file at a time, or use Open folder.'
    return
  }
  importFile(files[0])
}
function restore() {
  const file = backupInput.value?.files?.[0]
  if (!file) return
  backupInput.value!.value = ''
  run(async () => {
    if (file.size > 20 * 1024 * 1024) throw Error('Choose a JSON backup up to 20 MiB.')
    const doc = await repository.restore(file)
    showDocument(await repository.move(doc, workspace.value))
  })
}
function openDocument(id: string) {
  run(async () => showDocument(await repository.get(id)))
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
  if (dirty.value) { event.preventDefault(); event.returnValue = true }
}
onMounted(() => {
  const loaded = load()
  window.openMarkdown = async (text, name) => {
    await loaded
    if (busy.value || dirty.value) return 'Finish the current edit or import first.'
    busy.value = true
    try {
      await createReview(text, name)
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
      <section class="card import" aria-labelledby="import-title" :aria-busy="busy">
        <h2 id="import-title">New document</h2>
        <div class="drop-zone" :class="{ dragging }"
          @dragover.prevent="dragging = !busy" @dragleave="dragging = false" @drop.prevent="drop">
          <FileUp :size="32" :stroke-width="1.65" aria-hidden="true" />
          <strong>{{ dragging ? 'Release to open' : 'Drop a Markdown file here' }}</strong>
          <small>.md, .markdown or .txt · Up to 1 MiB</small>
          <button class="primary" :disabled="busy" @click="input?.click()">Choose file</button>
        </div>
        <input ref="input" hidden type="file" accept=".md,.markdown,.txt" @change="pick">
        <input ref="folderInput" hidden type="file" webkitdirectory multiple @change="pickFolder">
        <div class="import-actions">
          <button class="quiet" :disabled="busy" @click="folderInput?.click()"><FolderOpen />Open folder</button>
          <button v-if="desktop" class="quiet" :disabled="busy" @click="desktop.postMessage('path')"><Route />Open by path <kbd>⌘O</kbd></button>
        </div>
        <label v-if="folderMarkdown.length > 1" class="folder-choice">Choose a Markdown file
          <select :disabled="busy" @change="importFile(folderMarkdown[Number(($event.target as HTMLSelectElement).value)], true)">
            <option disabled selected>Select a file…</option>
            <option v-for="(file, i) in folderMarkdown" :key="file.webkitRelativePath" :value="i">{{ file.webkitRelativePath }}</option>
          </select>
        </label>
        <p v-if="error" role="alert">{{ error }}</p>
      </section>
      <RecentDocuments v-if="workspace" :key="workspace" :workspace="workspace" :workspaces="workspaces" :busy="busy" @open="openDocument" />
    </div>
  </main>
</template>
