<script setup lang="ts">
import { computed, ref } from 'vue'
import { Copy, Download } from '@lucide/vue'
import type { DocumentData } from './api'
import { download, feedback } from './feedback'

const props = defineProps<{ doc: DocumentData; ids: (string | undefined)[]; unfinished: number }>()
const include = ref(false)
const message = ref('')
const output = computed(() => feedback(props.doc, props.ids, include.value))
async function copy() {
  try {
    await navigator.clipboard.writeText(output.value)
    message.value = 'Copied. Paste into your editor or chat when ready.'
  } catch {
    message.value = 'Clipboard unavailable. Download the Markdown file or select the preview and copy it.'
  }
}
</script>
<template>
  <p>Only open change requests are included. Private notes and resolved requests stay out. Nothing is sent automatically.</p>
  <p v-if="unfinished" class="notice">{{ unfinished }} unfinished comment draft(s) excluded. Save them first to include them.</p>
  <template v-if="output">
    <label class="check"><input type="checkbox" v-model="include" @change="message = ''"> Include the original document</label>
    <p v-if="!include" class="hint">If the recipient lacks version {{ doc.number }}, attach it separately or include it above.</p>
    <textarea class="preview" aria-label="Feedback Markdown" readonly :value="output" spellcheck="false"></textarea>
    <div class="actions">
      <button class="primary" @click="copy"><Copy />Copy feedback</button>
      <button class="quiet" @click="download('feedback-v' + doc.number + '.md', output)"><Download />Download Markdown</button>
    </div>
    <p role="status">{{ message }}</p>
  </template>
  <p class="notice" v-else>No open requests yet. Choose “Change request” on a section and save a comment.</p>
</template>
