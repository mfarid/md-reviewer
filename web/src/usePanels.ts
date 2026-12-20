import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch, type Ref } from 'vue'

type Panel = 'outline' | 'comments'
const key = 'mdreader.panels.v1'
const defaults = { outline: true, comments: true }

function preferences() {
  try {
    const value = JSON.parse(localStorage.getItem(key) || 'null')
    if (typeof value?.outline === 'boolean' && typeof value?.comments === 'boolean') {
      return { outline: value.outline as boolean, comments: value.comments as boolean }
    }
  } catch { /* Storage may be unavailable in private browsing. */ }
  return { ...defaults }
}

export function usePanels(sourceMode: Ref<boolean>, dialog: Ref<HTMLDialogElement | undefined>) {
  const media = matchMedia('(max-width: 980px)')
  const narrow = ref(media.matches)
  const overlay = ref<Panel>()
  const layout = ref(preferences())
  const focusing = ref(false)
  const visible = (name: Panel) => narrow.value ? overlay.value === name : !focusing.value && layout.value[name]
  const outline = computed(() => visible('outline'))
  const comments = computed(() => !sourceMode.value && visible('comments'))

  function rememberPosition() {
    if (narrow.value) return
    const anchor = Array.from(document.querySelectorAll('.reading h2, .prose > *, article.full'))
      .find(el => el.getBoundingClientRect().bottom >= 0)
    if (!anchor) return
    const before = anchor.getBoundingClientRect().top
    if (before > 0) return
    nextTick(() => {
      if (anchor.isConnected) window.scrollBy(0, anchor.getBoundingClientRect().top - before)
    })
  }
  function toggle(name: Panel, show = !visible(name)) {
    if (name === 'comments' && sourceMode.value) return
    if (narrow.value) overlay.value = show ? name : undefined
    else {
      rememberPosition()
      if (focusing.value) layout.value = { outline: false, comments: false }
      focusing.value = false
      layout.value[name] = show
    }
    if (narrow.value || !show) nextTick(() => {
      document.getElementById(show ? name + '-close' : name + '-toggle')?.focus({ preventScroll: true })
    })
  }
  function focusMode() {
    rememberPosition()
    if (!layout.value.outline && !layout.value.comments) layout.value = { ...defaults }
    else focusing.value = !focusing.value
  }
  function resize() {
    narrow.value = media.matches
    overlay.value = undefined
  }
  function shortcut(e: KeyboardEvent) {
    if (dialog.value?.open || e.repeat) return
    if (e.key === 'Escape' && overlay.value) {
      e.preventDefault()
      toggle(overlay.value, false)
    } else if (e.altKey && e.shiftKey && !e.ctrlKey && !e.metaKey) {
      if (e.code === 'KeyO') toggle('outline')
      else if (e.code === 'KeyC') toggle('comments')
      else if (e.code === 'KeyF' && !narrow.value) focusMode()
      else return
      e.preventDefault()
    }
  }
  watch(layout, value => {
    try { localStorage.setItem(key, JSON.stringify(value)) } catch { /* Keep in memory. */ }
  }, { deep: true })
  onMounted(() => {
    media.addEventListener('change', resize)
    window.addEventListener('keydown', shortcut)
  })
  onBeforeUnmount(() => {
    media.removeEventListener('change', resize)
    window.removeEventListener('keydown', shortcut)
  })
  return { outline, comments, narrow, overlay, focusing, toggle, focusMode }
}
