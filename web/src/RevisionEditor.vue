<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { repository, type DocumentData, type Comparison } from './api'
import { parseDocument } from './markdown'
import { incomplete } from './compare'
import { download } from './feedback'
import RevisionReport from './RevisionReport.vue'
import example from './sample.md?raw'
import revision from './sample-revision.md?raw'

const props = defineProps<{ doc: DocumentData; busy: boolean; unfinished: number; requests: string }>()
const editor = defineModel<string>('editor')
const emit = defineEmits<{ commit: [source: string]; flush: []; close: [] }>()
const problem = ref('')
const loading = ref(false)
const preview = shallowRef<{ title: string; comparison: Comparison }>()
const file = ref<HTMLInputElement>()
// A pasted or imported candidate is temporary until committed. It must not
// overwrite the autosaved editor if the reviewer cancels the import.
const staged = ref<string>()
const candidate = computed({
  get: () => staged.value ?? editor.value,
  set(value) {
    if (staged.value !== undefined) staged.value = value
    else editor.value = value
  },
})
const norm = (s: string) => s.replace(/\r\n?/g, '\n')
const same = computed(() => norm(candidate.value ?? '') === norm(props.doc.source))
function startCopy() {
  if (editor.value && norm(editor.value) !== norm(props.doc.source) && !confirm('Replace the autosaved draft with a fresh copy?')) return
  editor.value = props.doc.source
  problem.value = ''
}
async function pick() {
  const selected = file.value?.files?.[0]
  if (!selected) return
  file.value!.value = ''
  if (selected.size > 1048576) { problem.value = 'Choose a document up to 1 MiB.'; return }
  try {
    const source = new TextDecoder('utf-8', { fatal: true }).decode(await selected.arrayBuffer())
    parseDocument(source)
    staged.value = source
    problem.value = ''
  } catch { problem.value = 'Choose a nonempty UTF-8 Markdown or text file.' }
}
async function inspect() {
  if (!candidate.value) return
  loading.value = true
  problem.value = ''
  try { preview.value = await repository.preview(props.doc, candidate.value) }
  catch (e) { problem.value = (e as Error).message }
  finally { loading.value = false }
}
function cancelImport() {
  staged.value = preview.value = undefined
  problem.value = ''
}
</script>
<template>
  <p><strong>{{ doc.title }}</strong> · Base version {{ doc.number }}</p>
  <details v-if="requests"><summary>View open requests</summary><pre>{{ requests }}</pre></details>
  <div class="actions" v-if="!preview && staged === undefined">
    <button class="quiet" :disabled="loading" @click="startCopy">Create revision from copy</button>
    <button class="quiet" :disabled="loading" @click="staged = ''">Paste full revision</button>
    <button class="quiet" :disabled="loading" @click="file?.click()">Import file</button>
    <button class="quiet" v-if="doc.source === example" :disabled="loading" @click="staged = revision">Try sample revision</button>
    <input type="file" hidden ref="file" @change="pick" accept=".md,.markdown,.txt">
  </div>
  <p class="hint" v-if="staged !== undefined">Temporary import. Closing discards it. Saving a new version replaces any existing revision draft.</p>
  <div class="compare" v-if="!preview && candidate !== undefined">
    <label>Original · v{{ doc.number }}<textarea readonly :value="doc.source" spellcheck="false"></textarea></label>
    <label>Revision · v{{ doc.number + 1 }}<textarea v-model="candidate" :readonly="loading || busy" spellcheck="false"
      @blur="emit('flush')" placeholder="Paste the complete revised Markdown…"></textarea></label>
  </div>
  <p role="alert" v-if="problem">{{ problem }}</p>
  <p v-if="unfinished" class="notice">Finish or discard your comment drafts before committing a revision.</p>
  <p class="hint" v-if="same">This is identical to the current version. No duplicate will be created.</p>
  <template v-if="preview && candidate">
    <p class="notice" v-if="incomplete(doc.source, candidate, preview.comparison)">
      This may be a patch or an incomplete draft. Check removals and supply the entire document, including unchanged sections.
    </p>
    <RevisionReport :base="doc" :source="candidate" :title="preview.title" :number="doc.number + 1" :report="preview.comparison" />
    <div class="actions revision-actions">
      <button class="quiet" :disabled="busy" @click="preview = undefined">Back to editing</button>
      <button class="quiet" v-if="staged !== undefined" :disabled="busy" @click="cancelImport">Cancel import</button>
      <button class="primary push" :disabled="busy || !!unfinished" @click="emit('commit', candidate)">Save version {{ doc.number + 1 }}</button>
    </div>
  </template>
  <div class="actions" v-else-if="candidate !== undefined">
    <button class="primary" :disabled="busy || loading || !candidate.trim() || same" @click="inspect">{{ loading ? 'Comparing…' : 'Preview revision' }}</button>
    <button class="quiet" @click="download('revision.md', candidate!)">Download draft</button>
    <button class="quiet" v-if="staged !== undefined" :disabled="loading" @click="cancelImport">Cancel import</button>
    <button class="quiet" @click="emit('close')">{{ same ? 'Reopen current version' : 'Return to reader' }}</button>
  </div>
</template>
