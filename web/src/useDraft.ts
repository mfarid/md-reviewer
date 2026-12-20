import { onBeforeUnmount, reactive, ref, watch, type Ref } from 'vue'
import { repository, Stale, type DocumentData, type Draft } from './api'

export function useDraft(doc: Ref<DocumentData>) {
  const draft: Draft = reactive({ comments: {}, ...structuredClone(doc.value.draft) })
  const status = ref('')
  const failed = ref('')
  const stale = ref(false)
  const dirty = ref(false)
  const token = ref(doc.value.token)
  let timeout: ReturnType<typeof setTimeout>
  let saving: Promise<boolean> | undefined
  let sequence = 0
  let paused = false

  function flush(): Promise<boolean> {
    clearTimeout(timeout)
    if (saving) return saving
    if (!dirty.value || stale.value) return Promise.resolve(!dirty.value)
    saving = persist().finally(() => { saving = undefined })
    return saving
  }
  async function persist() {
    failed.value = ''
    try {
      while (dirty.value) {
        const current = sequence
        status.value = 'Saving draft…'
        token.value = await repository.draft(doc.value, token.value, draft)
        dirty.value = current !== sequence
      }
      status.value = 'Draft saved'
      return true
    } catch (e) {
      stale.value = e instanceof Stale
      failed.value = (e as Error).message
      status.value = 'Draft not saved'
      return false
    }
  }
  watch(draft, () => {
    if (paused) return
    sequence++
    dirty.value = true
    status.value = 'Unsaved draft'
    clearTimeout(timeout)
    timeout = setTimeout(flush, 300)
  }, { deep: true, flush: 'sync' })
  function submitted(index: number, updated: DocumentData) {
    // The server cleared this entry within the comment transaction.
    paused = true
    delete draft.comments[index]
    paused = false
    token.value = updated.token
    status.value = 'Comment saved'
  }
  onBeforeUnmount(() => clearTimeout(timeout))
  return { draft, token, flush, dirty, failed, status, stale, submitted }
}
