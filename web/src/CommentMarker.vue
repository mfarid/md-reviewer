<script setup lang="ts">
import { computed } from 'vue'
import { MessageSquare, MessageSquarePlus, MessageSquareText, MessageSquareCheck } from '@lucide/vue'
import type { Comment } from './api'

const props = defineProps<{ entries?: Comment[]; line?: number }>()
const state = computed(() => {
  if (!props.entries?.length) return 'empty'
  if (props.entries.some(c => !c.resolved && c.kind === 'request')) return 'open'
  return props.entries.some(c => !c.resolved) ? 'private' : 'resolved'
})
const icons = { empty: MessageSquarePlus, open: MessageSquare, private: MessageSquareText, resolved: MessageSquareCheck }
const names = { empty: 'Add comment', open: 'Open change request', private: 'Private note', resolved: 'Resolved' }
const label = computed(() => {
  const where = props.line === undefined ? 'section' : 'paragraph at line ' + (props.line + 1)
  if (!props.entries?.length) return 'Comment on ' + where
  const count = props.entries.length
  return names[state.value] + ' · ' + count + (count === 1 ? ' comment on ' : ' comments on ') + where
})
</script>
<template>
  <button type="button" class="marker" :class="state" :title="label" :aria-label="label">
    <component :is="icons[state]" :size="17" />
    <span v-if="entries && entries.length > 1">{{ entries.length }}</span>
    <template v-if="line === undefined">Comment</template>
  </button>
</template>
