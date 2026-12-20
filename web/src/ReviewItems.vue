<script setup lang="ts">
import { ref, shallowReactive } from 'vue'
import { repository, type DocumentData, type ReviewItem } from './api'
import { sectionText } from './compare'

const props = defineProps<{ doc: DocumentData; busy: boolean }>()
const emit = defineEmits<{ acknowledge: [item: ReviewItem]; issues: [] }>()
const sources = shallowReactive<Record<number, DocumentData>>({})
const selected = ref<ReviewItem>()
const problem = ref('')
const version = (number: number) => props.doc.versions[number - 1]
async function inspect(item: ReviewItem) {
  selected.value = item
  problem.value = ''
  const number = item.previous_number
  if (sources[number] || item.old_index === null) return
  try { sources[number] = await repository.version(props.doc, version(number).id) }
  catch (e) { problem.value = (e as Error).message }
}
</script>
<template>
  <p>Check the original text before acknowledging a removal. Open requests still need a separate decision.</p>
  <button v-if="doc.unplaced.length" class="quiet" @click="emit('issues')">Handle unplaced comments ({{ doc.unplaced.length }})</button>
  <section v-for="item in doc.items" :key="item.id" class="history">
    <div class="row">
      <strong>{{ item.old_index === null ? 'Title changed' : 'Removed · ' + item.label }}</strong>
      <small>v{{ item.previous_number }} → v{{ item.previous_number + 1 }}</small>
    </div>
    <p v-if="item.old_index === null">{{ version(item.previous_number).title }} → {{ version(item.previous_number + 1).title }}</p>
    <template v-else>
      <button class="quiet" @click="inspect(item)">View original section {{ item.old_index + 1 }}</button>
      <template v-if="selected?.id === item.id">
        <p v-if="problem" role="alert">{{ problem }}</p>
        <template v-else-if="sources[item.previous_number]">
          <pre>{{ sectionText(sources[item.previous_number].source, sources[item.previous_number].sections[item.old_index]) }}</pre>
          <div v-for="c in sources[item.previous_number].sections[item.old_index].comments" :key="c.id" class="note">
            <strong>{{ c.kind === 'note' ? 'Private note' : 'Request' }} · {{ c.resolved ? 'Resolved' : 'Open' }} in v{{ item.previous_number }}</strong>
            <blockquote v-if="c.quote">{{ c.quote }}</blockquote><p>{{ c.body }}</p>
          </div>
        </template>
        <p v-else>Loading original…</p>
      </template>
    </template>
    <div class="actions">
      <button :class="item.acknowledged ? 'quiet' : 'primary'" :disabled="busy" @click="emit('acknowledge', item)">
        {{ item.acknowledged ? 'Undo acknowledgement' : 'Acknowledge' }}
      </button>
      <small>{{ item.acknowledged ? 'Acknowledged' : 'Needs review' }}</small>
    </div>
  </section>
</template>
