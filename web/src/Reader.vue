<script setup lang="ts">
import { computed, nextTick, ref, shallowRef, watch } from 'vue'
import { ArrowLeft, BookOpen, Check, ChevronLeft, ChevronRight, CodeXml, List, MessageSquare, Plus, Send, X } from '@lucide/vue'
import { repository, Stale, type DocumentData, type Entry, type State, type ReviewItem } from './api'
import RevisionReport from './RevisionReport.vue'
import ReviewItems from './ReviewItems.vue'
import { changeName, hasChange, summary } from './compare'
import { parseDocument } from './markdown'
import { download, feedback, isRequest } from './feedback'
import { useDraft } from './useDraft'
import MarkdownBody from './MarkdownBody'
import CommentList from './CommentList.vue'
import FeedbackPreview from './FeedbackPreview.vue'
import RevisionEditor from './RevisionEditor.vue'

const doc = defineModel<DocumentData>('doc', { required: true })
const dirty = defineModel<boolean>('dirty', { required: true })
const parsed = parseDocument(doc.value.source)
const ids = parsed.sections.map(s => s.id)
const lines = doc.value.source.replace(/\r\n?/g, '\n').split('\n')
const searchable = parsed.sections.map(s => lines.slice(s.start, s.end).join('\n').toLowerCase())
const index = ref(doc.value.position.index ?? Math.max(parsed.summary, 0))
const filter = ref(doc.value.position.filter ?? 'all')
const query = ref('')
const sourceMode = ref(false)
const expanded = ref(false)
const outline = ref(false)
const field = ref<HTMLTextAreaElement>()
const section = computed(() => doc.value.sections[index.value])
const states: Record<State, string> = { pending: 'Pending', changes: 'Changes requested', reviewed: 'Reviewed' }
const rows = computed(() => doc.value.sections.map((s, i) => ({ s, i })))
const report = computed(() => doc.value.comparison)
const remaining = computed(() => doc.value.items.filter(item => !item.acknowledged).length)
const initialDiff = ref<number>()
const visible = computed(() => rows.value.filter(({ s, i }) =>
  (filter.value === 'all' || filter.value === s.state || (filter.value === 'changed' && hasChange(report.value?.sections[i]))) && searchable[i].includes(query.value.trim().toLowerCase())))
const highlights = parsed.sections.flatMap((s, i) =>
  /^(?:decisions?|risks?)\b/i.test(s.label) ? [{ i, label: s.label }] : [])
const reading = computed(() => expanded.value ? visible.value : [rows.value[index.value]])
const previousIndex = computed(() => visible.value.filter(r => r.i < index.value).at(-1)?.i)
const nextIndex = computed(() => visible.value.find(r => r.i > index.value)?.i)
function showAll() {
  query.value = ''
  filter.value = 'all'
}
function changeFilter(event: Event) {
  filter.value = (event.target as HTMLSelectElement).value
  if (visible.value.length && !visible.value.some(r => r.i === index.value)) select(visible.value[0].i)
}
const totals = computed(() => {
  const counts = { reviewed: 0, pending: 0, changes: 0, requests: doc.value.unplaced.filter(isRequest).length }
  for (const s of doc.value.sections) {
    counts[s.state]++
    counts.requests += s.comments.filter(isRequest).length
  }
  return counts
})
const { draft, flush, token, status, failed, stale, dirty: unsaved, submitted } = useDraft(doc)
const unfinished = computed(() => Object.values(draft.comments).filter(e => e.text.trim()).length)
const entry = computed<Entry>(() => draft.comments[index.value] ?? { kind: 'request', text: '', line: null, key: '' })
const quote = computed(() => {
  const anchor = parsed.sections[index.value].tokens.find(t => t.type === 'paragraph_open' && t.map?.[0] === entry.value.line)
  return anchor?.map ? lines.slice(...anchor.map).join('\n').slice(0, 500) : ''
})
const error = ref('')
const busy = ref(false)
const dialog = ref<HTMLDialogElement>()
const panel = ref('')
const historical = shallowRef<DocumentData>()
const revisionId = ref(crypto.randomUUID())
watch(() => draft.editor, () => { revisionId.value = crypto.randomUUID() })
watch([unsaved, busy], () => { dirty.value = unsaved.value || busy.value })
let positions = Promise.resolve()
watch([index, filter], ([i, f]) => {
  const current = doc.value
  positions = positions.then(async () => {
    try { await repository.position(current, i, f) }
    catch { error.value = 'Could not save reading position. Select a section to retry.' }
  })
})
function setDraft(change: Partial<Entry>) {
  draft.comments[index.value] = { ...entry.value, ...change, key: crypto.randomUUID() }
}
function select(i: number, jump = true) {
  if (busy.value) return
  index.value = i
  outline.value = sourceMode.value = false
  if (jump) nextTick(() => {
    const heading = document.getElementById('section-' + i)
    heading?.focus({ preventScroll: true })
    if (expanded.value) heading?.scrollIntoView({ block: 'start' })
    else window.scrollTo(0, 0)
  })
}
function annotate(i: number, line: number | null) {
  select(i, false)
  setDraft({ line })
  nextTick(() => field.value?.focus())
}
function nextPending() {
  const n = doc.value.sections.length
  for (let step = 1; step <= n; step++) {
    const i = (index.value + step) % n
    if (doc.value.sections[i].state === 'pending') {
      if (!visible.value.some(row => row.i === i)) showAll()
      select(i)
      break
    }
  }
}
function open(name: string) {
  panel.value = name
  dialog.value?.showModal()
}
async function run(task: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    if (await flush()) await task()
  } catch (e) {
    error.value = (e as Error).message
    if (e instanceof Stale) stale.value = true
  } finally { busy.value = false }
}
function save() {
  if (!entry.value.text.trim() || stale.value) return
  const i = index.value
  run(async () => {
    const updated = await repository.comment(doc.value, section.value.id, entry.value)
    submitted(i, updated)
    doc.value = updated
  })
}
function decide(state: State) {
  run(async () => { doc.value = await repository.decide(doc.value, section.value.id, state) })
}
function edit(id: string, patch: Parameters<typeof repository.edit>[2]) {
  run(async () => { doc.value = await repository.edit(doc.value, id, patch) })
}
function finish() {
  run(async () => { doc.value = await repository.complete(doc.value) })
}
function commit(source: string) {
  run(async () => {
    const updated = await repository.revision(doc.value, source, token.value, revisionId.value)
    dialog.value?.close()
    doc.value = updated
    window.scrollTo(0, 0)
  })
}
function acknowledge(item: ReviewItem) {
  run(async () => { doc.value = await repository.acknowledge(doc.value, item) })
}
function compare(id: string, initial?: number) {
  run(async () => {
    historical.value = await repository.version(doc.value, id)
    initialDiff.value = initial
    open('Compare versions')
  })
}
function backup() {
  run(async () => download('mdreader-' + doc.value.id + '.json', await repository.backup(doc.value)))
}
function remove() {
  if (!confirm('Delete this document, all ' + doc.value.versions.length + ' versions and ' + doc.value.comment_count +
    ' saved comment records? Downloaded files will remain on this device.')) return
  run(async () => {
    await repository.remove(doc.value)
    dirty.value = false
    location.replace('/')
  })
}
function reload() {
  if (unsaved.value && !confirm('Discard unsaved local changes and reload the saved workspace?')) return
  dirty.value = false
  location.reload()
}
</script>

<template>
  <main class="reader">
    <div class="toolbar actions">
      <a href="#"><ArrowLeft /> Documents</a>
      <button class="quiet mobile" @click="outline = !outline" :aria-expanded="outline"><List /> Outline</button>
      <button class="quiet" @click="sourceMode = !sourceMode">
        <component :is="sourceMode ? BookOpen : CodeXml" /> {{ sourceMode ? 'Read' : 'View source' }}
      </button>
      <button class="quiet" @click="open('History & backup')">Version {{ doc.number }} · History &amp; backup</button>
      <button class="quiet push" @click="open('Add revision')"><Plus />{{ draft.editor !== undefined ? 'Resume revision' : 'Add revision' }}</button>
      <button class="primary" @click="open('Preview feedback')"><Send />Preview feedback ({{ totals.requests }})</button>
    </div>
    <div class="revision-strip actions" v-if="report">
      <strong>v{{ doc.number - 1 }} → v{{ doc.number }}</strong>
      <span>{{ summary(report) }}</span>
      <button class="quiet" :disabled="busy" @click="compare(doc.versions[doc.number - 2].id)">Compare versions</button>
      <button class="quiet" v-if="filter !== 'all' || query" @click="showAll">Show all sections</button>
    </div>
    <div class="progress row">
      <span>{{ totals.reviewed }} of {{ doc.sections.length }} reviewed · {{ totals.changes }} need changes · {{ totals.pending }} pending</span>
      <button v-if="doc.items.length" @click="open('Removals & title changes')">Removals &amp; title ({{ remaining }} pending)</button>
      <button v-if="doc.unplaced.length" @click="open('Unplaced comments')">Unplaced ({{ doc.unplaced.filter(c => !c.resolved).length }} open)</button>
      <strong v-if="doc.complete"><Check :size="15" /> Review complete</strong>
      <button v-else-if="totals.reviewed === doc.sections.length && !totals.requests && !remaining" :disabled="busy" @click="finish">Mark review complete</button>
      <button v-else-if="totals.pending" @click="nextPending">Next pending <ChevronRight /></button>
    </div>
    <div v-if="!panel && (failed || error || stale)" class="notice" role="alert">
      {{ failed || error }}
      <button class="quiet" v-if="stale" @click="reload">Reload document</button>
      <button class="quiet" v-else-if="failed" @click="flush">Retry</button>
      <button class="quiet" @click="download('local-drafts.json', JSON.stringify(draft, null, 2))">Download drafts</button>
    </div>
    <div class="layout">
      <nav :class="{ visible: outline }" aria-label="Sections">
        <h1>{{ doc.title }}</h1>
        <p class="hint">{{ doc.sections.length }} section{{ doc.sections.length === 1 ? '' : 's' }} · Version {{ doc.number }}</p>
        <div class="eyebrow">Outline</div>
        <input type="search" aria-label="Search sections" placeholder="Search all sections…" v-model="query"
          @keydown.enter="visible.length && select(visible[0].i)">
        <select aria-label="Filter sections" :value="filter" @change="changeFilter">
          <option value="all">All sections</option>
          <option v-if="report" value="changed">Changed, added or moved</option>
          <option v-for="(label, key) in states" :key="key" :value="key">{{ label }}</option>
        </select>
        <div class="row outline-tools">
          <small>{{ doc.sections.length - visible.length }} hidden</small>
          <button @click="expanded = !expanded; sourceMode = outline = false">{{ expanded ? 'Read one' : 'Expand all' }}</button>
        </div>
        <p v-if="parsed.duplicateIds" role="alert">Repeated section IDs. Each section keeps its own comments.</p>
        <button v-for="{ s, i } in visible" :key="s.id" :aria-current="!sourceMode && index === i"
          :disabled="busy" @click="select(i)">
          <span class="number">{{ String(i + 1).padStart(2, '0') }}</span>
          <span>{{ s.label }}
            <small class="delta" v-if="hasChange(report?.sections[i])">{{ changeName(report?.sections[i]) }}</small>
            <small :class="s.state">{{ states[s.state] }}{{ draft.comments[i]?.text ? ' · Draft' : '' }}</small></span>
          <span v-if="s.comments.length" class="count"><MessageSquare :size="13" />{{ s.comments.length }}</span>
        </button>
      </nav>
      <article v-if="sourceMode" class="card full">
        <div class="row"><div class="eyebrow">Original source</div>
          <button class="quiet" @click="download('version-' + doc.number + '.md', doc.source)">Download source</button>
        </div>
        <pre>{{ doc.source }}</pre>
      </article>
      <template v-else>
        <div>
          <p class="notice" v-if="!reading.length">No matching sections. <button class="quiet" @click="showAll">Clear filters</button></p>
          <article class="card reading" v-for="{s, i} in reading" :key="s.id">
            <aside v-if="parsed.summary < 0 && i === 0" class="excerpt">
              <div class="eyebrow">Opening text</div>
              <div>{{ parsed.opening }}</div>
            </aside>
            <div class="row">
              <span class="eyebrow">Section {{ i + 1 }} of {{ doc.sections.length }}</span>
              <button class="quiet" :disabled="busy" @click="annotate(i, null)"><MessageSquare />Comment</button>
            </div>
            <h2 :id="'section-' + i" tabindex="-1">{{ s.label }}</h2>
            <div class="actions change-details" v-if="report">
              <strong>{{ changeName(report.sections[i]) }}</strong>
              <span v-if="report.sections[i].moved">Position {{ report.sections[i].previous! + 1 }} → {{ i + 1 }}</span>
              <span v-if="report.sections[i].inherited && s.state === 'reviewed'">Approval carried from v{{ doc.number - 1 }}</span>
              <button v-if="hasChange(report.sections[i])" class="quiet" @click="compare(doc.versions[doc.number - 2].id, i)">View changes</button>
            </div>
            <MarkdownBody :tokens="parsed.sections[i].tokens" :annotate="line => !busy && annotate(i, line)" />
            <div v-if="i === Math.max(parsed.summary, 0) && highlights.some(h => h.i !== i)" class="actions highlights">
              <button v-for="link in highlights.filter(h => h.i !== i)" :key="link.i" class="quiet"
                @click="select(link.i)">{{ link.label }} <ChevronRight /></button>
            </div>
            <div class="actions decisions">
              <strong :class="s.state">{{ states[s.state] }}</strong>
              <button class="quiet" v-if="index !== i" @click="select(i)">Review this section</button>
              <button class="quiet" v-else-if="s.state !== 'changes'" :disabled="busy"
                @click="decide(s.state === 'reviewed' ? 'pending' : 'reviewed')">
                <Check />{{ s.state === 'reviewed' ? 'Return to pending' : 'Mark reviewed' }}
              </button>
              <small v-else>Resolve requests before approval.</small>
            </div>
            <div class="row pager" v-if="!expanded && doc.sections.length > 1">
              <button class="quiet" :disabled="busy || previousIndex === undefined" @click="select(previousIndex!)"><ChevronLeft /> Previous</button>
              <button class="quiet" :disabled="busy || nextIndex === undefined" @click="select(nextIndex!)">Next section <ChevronRight /></button>
            </div>
          </article>
        </div>
        <section class="comments">
          <h2><MessageSquare />Comments <span class="badge">{{ section.comments.length }}</span></h2>
          <p class="hint">Section {{ index + 1 }} · {{ section.label }}</p>
          <form @submit.prevent="save">
            <select aria-label="Comment type" :value="entry.kind" :disabled="busy"
              @change="setDraft({kind: ($event.target as HTMLSelectElement).value === 'note' ? 'note' : 'request'})">
              <option value="request">Change request</option>
              <option value="note">Private note</option>
            </select>
            <blockquote v-if="quote">{{ quote }} <button class="quiet" type="button" @click="setDraft({line:null})">Remove quote</button></blockquote>
            <textarea ref="field" aria-label="Section comment" :value="entry.text" maxlength="10000" :readonly="busy"
              :placeholder="entry.kind === 'note' ? 'Only visible in your workspace…' : 'What should change?'"
              @input="setDraft({text: ($event.target as HTMLTextAreaElement).value})" @blur="flush"
              @keydown.meta.enter.prevent="save" @keydown.ctrl.enter.prevent="save"></textarea>
            <div class="row">
              <small role="status">{{ busy ? 'Saving…' : status }}</small>
              <button class="primary" :disabled="!entry.text.trim() || busy || stale">Save comment</button>
            </div>
            <p class="hint">{{ entry.kind === 'request' ? 'Open requests appear in Preview feedback.' : 'Private notes are excluded from feedback.' }}</p>
          </form>
          <CommentList :comments="section.comments" :busy="busy" @edit="edit" />
        </section>
      </template>
    </div>
    <dialog ref="dialog" aria-labelledby="dialog-title" :class="{ wide: panel === 'Add revision' || panel === 'Compare versions' }"
      @close="panel = ''; flush()">
      <div class="row dialog-head"><h2 id="dialog-title">{{ panel }}</h2>
        <button class="quiet" aria-label="Close" @click="dialog?.close()"><X /></button>
      </div>
      <div class="dialog-body">
        <div v-if="error || failed" class="notice" role="alert">{{ failed || error }}
          <button class="quiet" @click="dialog?.close()">Return to reader</button>
        </div>
        <ReviewItems v-if="panel === 'Removals & title changes'" :doc="doc" :busy="busy" @acknowledge="acknowledge"
          @issues="panel = 'Unplaced comments'" />
        <FeedbackPreview v-if="panel === 'Preview feedback'" :doc="doc" :ids="ids" :unfinished="unfinished" />
        <template v-if="panel === 'Add revision'">
          <small v-if="status && status !== 'Comment saved'" role="status">{{ status }}</small>
          <RevisionEditor v-model:editor="draft.editor" :doc="doc" :requests="feedback(doc, ids, false)" :busy="busy"
            :unfinished="unfinished" @flush="flush" @commit="commit" @close="dialog?.close()" />
        </template>
        <template v-if="panel === 'Unplaced comments'">
          <p>Review these earlier comments against the new text. Assign each to a section or resolve it here.</p>
          <CommentList :comments="doc.unplaced" :sections="doc.sections" :busy="busy" @edit="edit" />
        </template>
        <template v-if="panel === 'History & backup'">
          <h3>{{ doc.title }}</h3>
          <p>{{ doc.versions.length }} version(s) · {{ doc.comment_count }} comment records across versions</p>
          <div v-for="v in doc.versions" :key="v.id" class="row history">
            <span>v{{ v.number }} · {{ v.title }} {{ v.complete ? ' · Complete' : '' }}</span>
            <button v-if="v.id !== doc.version" class="quiet" :disabled="busy" @click="compare(v.id)">Compare with v{{ doc.number }}</button>
            <small v-else>Current</small>
          </div>
          <p class="hint">Backups include source, history, private notes and drafts. Restore a backup from Documents.</p>
          <div class="actions">
            <button class="primary" :disabled="busy" @click="backup">Download JSON backup</button>
            <button class="quiet danger" :disabled="busy" @click="remove">Delete document</button>
          </div>
        </template>
        <template v-if="panel === 'Compare versions' && historical">
          <button class="quiet" @click="panel = 'History & backup'">Back to history</button>
          <RevisionReport :base="historical" :title="doc.title" :source="doc.source" :number="doc.number"
            :report="historical.number === doc.number - 1 ? report : null" :initial="initialDiff" />
          <h3>Review of version {{ historical.number }}</h3>
          <div v-for="s in historical.sections" :key="s.id" class="history">
            <strong>{{ s.label }} · {{ states[s.state] }}</strong>
            <p v-for="c in s.comments" :key="c.id">{{ c.kind === 'note' ? 'Private note' : 'Request' }} · {{ c.resolved ? 'Resolved' : 'Open' }} · {{ c.body }}</p>
          </div>
          <p v-for="c in historical.unplaced" :key="c.id">Unplaced · {{ c.body }}</p>
        </template>
      </div>
    </dialog>
  </main>
</template>
