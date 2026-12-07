<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ tourId: string }>()
const track = ref(null)
onMounted(async () => {
  const response = await fetch('/api/tracks', { method: 'POST', body: JSON.stringify({ id: props.tourId }) })
  track.value = await response.json()
})
</script>
