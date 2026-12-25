<script setup lang="ts">
import { imageBridge, nearbyImages } from './images'
import { computed, inject, ref, watch } from 'vue'
import { imageSources } from './imageSources'
const props = defineProps<{ src: string; alt: string; title?: string }>()
const attempt = ref(0)
const retryKey = ref(0)
const images = inject<Map<string, string> | null>('localImages', null)
const saveImages = inject<(images: Map<string, string>) => Promise<void>>('saveImages')
const resolved = computed(() => images?.get(props.src) ?? props.src)
const picker = ref<HTMLInputElement>()
const error = ref('')
async function locate() {
  const file = picker.value?.files?.[0]
  if (!file || !images) return
  picker.value!.value = ''
  error.value = ''
  try {
    if (file.size > 1024 * 1024) throw Error()
    const found = await nearbyImages(await file.text())
    if (!found.has(props.src)) throw Error()
    try { await saveImages!(found) }
    catch { error.value = 'Could not save images. Please retry.' }
  } catch { error.value = 'Could not find this image beside that Markdown file.' }
}
watch(resolved, () => { attempt.value = 0 })
const sources = computed(() => imageSources(resolved.value))
const safe = computed(() => /^(https?:\/\/|data:image\/(?:png|jpeg|gif|webp|avif|svg\+xml);base64,)/i.test(resolved.value))
function retry() { attempt.value = 0; retryKey.value++ }
</script>
<template>
  <img v-if="safe && attempt < sources.length" :key="retryKey" :src="sources[attempt]" :alt="alt" :title="title" :loading="resolved.startsWith('data:') ? 'eager' : 'lazy'" decoding="async" referrerpolicy="no-referrer" @error="attempt++">
  <span v-else class="image-fallback">[Image: {{ alt || 'no description' }} — {{ safe ? 'could not load' : src }}]
    <button v-if="safe" type="button" class="quiet" @click="retry">Retry image</button>
    <template v-else-if="images && imageBridge">
      <button type="button" class="quiet" @click="picker?.click()">Locate original Markdown</button>
      <input hidden type="file" ref="picker" accept=".md,.markdown,.txt" @change="locate">
      <small>{{ error || 'Save images with this review' }}</small>
    </template>
    <small v-else> Choose the folder with images during import.</small>
  </span>
</template>
