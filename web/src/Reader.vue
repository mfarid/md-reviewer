<script setup lang="ts">
import { provide, reactive, computed, nextTick, ref, shallowRef, watch } from 'vue'
import { ArrowLeft, BookOpen, Check, ChevronLeft, ChevronRight, CodeXml, List, MessageSquare, Circle, CircleAlert, CircleCheck, Maximize2, Minimize2, GitCompare, Plus, Send, X } from '@lucide/vue'
import { repository, Stale, type Comment, type DocumentData, type Entry, type State, type ReviewItem } from './api'
import RevisionReport from './RevisionReport.vue'
import ReviewItems from './ReviewItems.vue'
import { changeName, hasChange, summary } from './compare'
import { parseDocument } from './markdown'
import { download, feedback, isRequest } from './feedback'
import { useDraft } from './useDraft'
import LineProgress from './LineProgress.vue'
import CommentMarker from './CommentMarker.vue'
import { usePanels } from './usePanels'
import MarkdownBody from './MarkdownBody'
import CommentList from './CommentList.vue'
import FeedbackPreview from './FeedbackPreview.vue'
import RevisionEditor from './RevisionEditor.vue'

const doc = defineModel<DocumentData>('doc', { required: true })
const dirty = defineModel<boolean>('dirty', { required: true })
const localImages = reactive(new Map(Object.entries(doc.value.images ?? {})))
provide('saveImages', async (images: Map<string, string>) => {
  const stored = await repository.attachImages(doc.value, images)
  for (const [key, data] of Object.entries(stored)) localImages.set(key, data)
})
provide('localImages', localImages)
const parsed = parseDocument(doc.value.source)
const ids = parsed.sections.map(s => s.id)
const lines = doc.value.source.replace(/\r\n?/g, '\n').split('\n')
const searchable = parsed.sections.map(s => lines.slice(s.start, s.end).join('\n').toLowerCase())
const index = ref(doc.value.position.index ?? Math.max(parsed.summary, 0))
const filter = ref(doc.value.position.filter ?? 'all')
const query = ref('')
const sourceMode = ref(false)
const expanded = ref(false)
const statusIcons = { reviewed: CircleCheck, changes: CircleAlert, pending: Circle }
const highlightsByLine = computed(() => doc.value.sections.map(s => {
  const grouped = new Map<number | null, Comment[]>()
  for (const c of s.comments) {
    const list = grouped.get(c.placed_line) ?? []
    list.push(c)
    grouped.set(c.placed_line, list)
  }
  return grouped
}))
const highlighted = ref<string[]>([])
const draftWarning = ref(false)
const sectionWide = computed(() => highlightsByLine.value.reduce((count, group) => count + (group.get(null)?.length ?? 0), 0))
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
const { outline, comments, overlay, narrow, focusing, toggle, focusMode } = usePanels(sourceMode, dialog)
const panel = ref('')
const historical = shallowRef<DocumentData>()
const compared = shallowRef<DocumentData>()
const fromVersion = ref(Math.max(1, doc.value.number - 1))
const toVersion = ref(doc.value.number)
const pickerChanged = computed(() => fromVersion.value !== historical.value?.number || toVersion.value !== compared.value?.number)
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
  if (change.text === '' || change.line !== undefined) draftWarning.value = false
  draft.comments[index.value] = { ...entry.value, ...change, key: crypto.randomUUID() }
}
function select(i: number, jump = true) {
  if (busy.value) return
  index.value = i
  overlay.value = undefined
  sourceMode.value = false
  highlighted.value = []
  draftWarning.value = false
  if (jump) nextTick(() => {
    const heading = document.getElementById('section-' + i)
    heading?.focus({ preventScroll: true })
    if (expanded.value) heading?.scrollIntoView({ block: 'start' })
    else window.scrollTo(0, 0)
  })
}
function annotate(i: number, line: number | null) {
  select(i, false)
  if (!comments.value) toggle('comments', true)
  const matches = highlightsByLine.value[i].get(line) ?? []
  highlighted.value = matches.map(c => c.id)
  // Looking up another thread must never move a draft to a different quote.
  draftWarning.value = Boolean(entry.value.text.trim() && entry.value.line !== line)
  if (!draftWarning.value && entry.value.line !== line) setDraft({ line })
  nextTick(() => {
    const target = document.querySelector<HTMLElement>('.comments .highlighted') ?? field.value
    target?.focus({ preventScroll: true })
    target?.scrollIntoView({ block: 'nearest' })
  })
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
  if (!dialog.value?.open) dialog.value?.showModal()
  if (dialog.value) dialog.value.scrollTop = 0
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
    draftWarning.value = false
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
function compare(from: number, to = doc.value.number, initial?: number) {
  if (from >= to || from < 1 || to > doc.value.number) return
  const fromDialog = dialog.value?.open
  run(async () => {
    const load = (n: number) => n === doc.value.number
      ? doc.value : repository.version(doc.value, doc.value.versions[n - 1].id)
    const [older, newer] = await Promise.all([load(from), load(to)])
    if (fromDialog && !dialog.value?.open) return
    historical.value = older
    compared.value = newer
    fromVersion.value = from
    toVersion.value = to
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
  <main class="reader" :class="{ 'full-width': !outline && !comments }">
    <div class="toolbar actions" :inert="!!overlay">
      <a href="#"><ArrowLeft /> Documents</a>
      <button id="outline-toggle" class="quiet" @click="toggle('outline')" :aria-expanded="outline"
        title="Toggle outline (Alt+Shift+O)" aria-controls="reader-outline"><List /> Outline</button>
      <button v-if="!sourceMode" id="comments-toggle" class="quiet" @click="toggle('comments')" :aria-expanded="comments"
        title="Toggle comments (Alt+Shift+C)" aria-controls="reader-comments">
        <MessageSquare /> Comments <span class="badge">{{ section.comments.length }}</span>
      </button>
      <button v-if="!narrow && !sourceMode" class="quiet" @click="focusMode" title="Toggle focus mode (Alt+Shift+F)"
        :aria-pressed="!outline && !comments">
        <component :is="focusing ? Minimize2 : Maximize2" />{{ !outline && !comments ? 'Restore panels' : 'Focus' }}
      </button>
      <button class="quiet" @click="sourceMode = !sourceMode">
        <component :is="sourceMode ? BookOpen : CodeXml" /> {{ sourceMode ? 'Read' : 'View source' }}
      </button>
      <button v-if="doc.number > 1" class="quiet" :disabled="busy" @click="compare(doc.number - 1)">
        <GitCompare /> Compare versions
      </button>
      <button class="quiet" @click="open('History & backup')">Version {{ doc.number }} · History &amp; backup</button>
      <button class="quiet push" @click="open('Add revision')"><Plus />{{ draft.editor !== undefined ? 'Resume revision' : 'Add revision' }}</button>
      <button class="primary" @click="open('Preview feedback')"><Send />Preview feedback ({{ totals.requests }})</button>
    </div>
    <div class="revision-strip actions" v-if="report" :inert="!!overlay">
      <strong>v{{ doc.number - 1 }} → v{{ doc.number }}</strong>
      <span>{{ summary(report) }}</span>
      <button class="quiet" v-if="filter !== 'all' || query" @click="showAll">Show all sections</button>
    </div>
    <div class="progress row" :inert="!!overlay">
      <LineProgress :counts="doc.coverage">
        <span v-if="sectionWide" title="These comments apply to whole sections and have no line range">{{ sectionWide }} section-wide</span>
        <span v-if="doc.unplaced.length">{{ doc.unplaced.length }} unplaced</span>
      </LineProgress>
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
    <div class="layout" :class="{ 'has-outline': outline, 'has-comments': comments, 'source-layout': sourceMode }">
      <button v-if="overlay" class="panel-backdrop" aria-label="Dismiss panel" tabindex="-1" @click="toggle(overlay, false)"></button>
      <nav id="reader-outline" v-show="outline" aria-label="Sections">
        <div class="row panel-head">
          <h1>{{ doc.title }}</h1>
          <button class="quiet" id="outline-close" aria-label="Hide outline" title="Hide outline" @click="toggle('outline', false)"><X /></button>
        </div>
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
          <button @click="expanded = !expanded; sourceMode = false; overlay = undefined">{{ expanded ? 'Read one' : 'Expand all' }}</button>
        </div>
        <p v-if="parsed.duplicateIds" role="alert">Repeated section IDs. Each section keeps its own comments.</p>
        <button v-for="{ s, i } in visible" :key="s.id" :aria-current="!sourceMode && index === i"
          :disabled="busy" @click="select(i)">
          <component :is="statusIcons[s.state]" :class="['state-icon', s.state]" aria-hidden="true" />
          <span class="number">{{ String(i + 1).padStart(2, '0') }}</span>
          <span>{{ s.label }}
            <small class="delta" v-if="hasChange(report?.sections[i])">{{ changeName(report?.sections[i]) }}</small>
            <small :class="s.state">{{ states[s.state] }}{{ draft.comments[i]?.text ? ' · Draft' : '' }}</small></span>
          <span v-if="s.comments.length" class="count"><MessageSquare :size="13" />{{ s.comments.length }}</span>
        </button>
      </nav>
      <article v-if="sourceMode" class="card full" :inert="!!overlay">
        <div class="row"><div class="eyebrow">Original source</div>
          <button class="quiet" @click="download('version-' + doc.number + '.md', doc.source)">Download source</button>
        </div>
        <pre>{{ doc.source }}</pre>
      </article>
      <template v-else>
        <div class="pages" :inert="!!overlay">
          <p class="notice" v-if="!reading.length">No matching sections. <button class="quiet" @click="showAll">Clear filters</button></p>
          <article class="card reading" v-for="{s, i} in reading" :key="s.id">
            <aside v-if="parsed.summary < 0 && i === 0" class="excerpt">
              <div class="eyebrow">Opening text</div>
              <div>{{ parsed.opening }}</div>
            </aside>
            <div class="row">
              <span class="eyebrow section-label">
                <component :is="statusIcons[s.state]" :class="['state-icon', s.state]" :aria-label="states[s.state]" />
                Section {{ i + 1 }} of {{ doc.sections.length }}
              </span>
              <CommentMarker class="quiet" :entries="highlightsByLine[i].get(null)" :disabled="busy" @click="annotate(i, null)" />
            </div>
            <h2 :id="'section-' + i" tabindex="-1">{{ s.label }}</h2>
            <div class="actions change-details" v-if="report">
              <strong>{{ changeName(report.sections[i]) }}</strong>
              <span v-if="report.sections[i].moved">Position {{ report.sections[i].previous! + 1 }} → {{ i + 1 }}</span>
              <span v-if="report.sections[i].inherited && s.state === 'reviewed'">Approval carried from v{{ doc.number - 1 }}</span>
              <button v-if="hasChange(report.sections[i])" class="quiet" @click="compare(doc.number - 1, doc.number, i)">View changes</button>
            </div>
            <MarkdownBody :markers="highlightsByLine[i]" :tokens="parsed.sections[i].tokens" :annotate="line => !busy && annotate(i, line)" />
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
        <section id="reader-comments" class="comments" v-show="comments" aria-label="Comments">
          <div class="row panel-head">
            <h2><MessageSquare />Comments <span class="badge">{{ section.comments.length }}</span></h2>
            <button class="quiet" id="comments-close" aria-label="Hide comments" title="Hide comments" @click="toggle('comments', false)"><X /></button>
          </div>
          <small v-if="highlightsByLine[index].has(null)">{{ highlightsByLine[index].get(null)?.length }} section-wide</small>
          <p class="hint">Section {{ index + 1 }} · {{ section.label }}</p>
          <p v-if="draftWarning && entry.text.trim()" class="notice">Your draft is still attached to its original location. Save or clear it before commenting elsewhere.</p>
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
          <CommentList :highlighted="highlighted" :comments="section.comments" :busy="busy" @edit="edit" />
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
            <button v-if="v.id !== doc.version" class="quiet" :disabled="busy" @click="compare(v.number)">Compare with v{{ doc.number }}</button>
            <small v-else>Current</small>
          </div>
          <p class="hint">Backups include source, history, private notes and drafts. Restore a backup from Documents.</p>
          <div class="actions">
            <button class="primary" :disabled="busy" @click="backup">Download JSON backup</button>
            <button class="quiet danger" :disabled="busy" @click="remove">Delete document</button>
          </div>
        </template>
        <template v-if="panel === 'Compare versions' && historical && compared">
          <div class="actions">
            <button class="quiet" :disabled="busy" @click="compare(doc.number - 1)">Previous version</button>
            <button class="quiet" :disabled="busy" @click="compare(1)">Original version</button>
            <button class="quiet push" @click="panel = 'History & backup'">Back to history</button>
          </div>
          <form class="actions version-picker" @submit.prevent="compare(fromVersion, toVersion)">
            <label>From <select v-model="fromVersion" :disabled="busy" aria-label="From version"
              @change="toVersion = Math.max(toVersion, fromVersion + 1)">
              <option v-for="v in doc.versions.slice(0, -1)" :key="v.id" :value="v.number">v{{ v.number }}</option>
            </select></label>
            <label>To <select v-model="toVersion" :disabled="busy" aria-label="To version">
              <option v-for="v in doc.versions.slice(fromVersion)" :key="v.id" :value="v.number">v{{ v.number }}</option>
            </select></label>
            <button class="primary" :disabled="busy || !pickerChanged">Compare selected</button>
          </form>
          <strong>Showing v{{ historical.number }} → v{{ compared.number }}</strong>
          <RevisionReport :key="historical.version + compared.version + initialDiff" :base="historical"
            :title="compared.title" :source="compared.source" :number="compared.number"
            :report="historical.number === compared.number - 1 ? compared.comparison : null" :initial="initialDiff" />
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
