<script setup lang="ts">
import { computed, ref, watch } from 'vue'
const props = defineProps<{ src: string; alt: string; title?: string }>()
const failed = ref(false)
watch(() => props.src, () => { failed.value = false })
const safe = computed(() => /^(https?:\/\/|data:image\/(?:png|jpeg|gif|webp|avif);base64,)/i.test(props.src))
</script>
<template>
  <img v-if="safe && !failed" :src="src" :alt="alt" :title="title" loading="lazy" decoding="async" referrerpolicy="no-referrer" @error="failed = true">
  <span v-else class="image-fallback">[Image: {{ alt || 'no description' }} — {{ safe ? 'could not load' : 'select this companion image during import' }}]</span>
</template>
