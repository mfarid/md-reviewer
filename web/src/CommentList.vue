<script setup lang="ts">
import { ref, watch } from 'vue'
import type { Comment, Section, Kind } from './api'

const props = defineProps<{ comments: Comment[]; busy: boolean; highlighted?: string[]; sections?: Section[] }>()
const emit = defineEmits<{
  edit: [id: string, changes: { body?: string; resolved?: boolean; kind?: Kind; section_id?: string }]
}>()
const editing = ref('')
const body = ref('')
watch(() => props.comments, items => {
  if (items.some(c => c.id === editing.value && c.body === body.value.trim())) editing.value = ''
})
function edit(c: Comment) {
  editing.value = c.id
  body.value = c.body
}
</script>
<template>
  <div v-for="c in comments" :key="c.id" class="note" :class="{ highlighted: highlighted?.includes(c.id) }"
    :data-comment="c.id" tabindex="-1">
    <div class="row">
      <strong>{{ c.kind === 'note' ? 'Private note' : 'Change request' }}</strong>
      <small>{{ c.resolved ? 'Resolved' : 'Open' }}</small>
    </div>
    <small v-if="sections">v{{ c.origin_version }} · {{ c.origin_label }}</small>
    <small class="changes" v-if="c.removed_from != null">Section removed</small>
    <blockquote v-if="c.quote">{{ c.quote }}</blockquote>
    <template v-if="editing === c.id">
      <textarea v-model="body" :readonly="busy" maxlength="10000" aria-label="Edit comment"></textarea>
      <button class="quiet" :disabled="busy || !body.trim()" @click="emit('edit', c.id, {body})">Save edit</button>
      <button class="quiet" @click="editing = ''">Cancel</button>
    </template>
    <p v-else>{{ c.body }}</p>
    <small>{{ new Date(c.created_at).toLocaleString() }}</small>
    <div class="actions">
      <button :disabled="busy" @click="edit(c)">Edit</button>
      <button :disabled="busy" @click="emit('edit', c.id, { resolved: !c.resolved })">{{ c.resolved ? 'Reopen' : 'Resolve' }}</button>
      <button :disabled="busy" @click="emit('edit', c.id, { kind: c.kind === 'note' ? 'request' : 'note' })">{{ c.kind === 'note' ? 'Make request' : 'Make private' }}</button>
    </div>
    <select v-if="sections" aria-label="Reassign comment" :disabled="busy"
      @change="emit('edit', c.id, {section_id: ($event.target as HTMLSelectElement).value})">
      <option disabled selected>Assign to section…</option>
      <option v-for="(s, i) in sections" :key="s.id" :value="s.id">{{ i + 1 }} · {{ s.label }}</option>
    </select>
  </div>
</template>
