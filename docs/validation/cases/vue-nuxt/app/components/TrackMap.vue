<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ shipmentId: string }>()
const track = ref(null)
onMounted(async () => {
  const response = await fetch('/api/shipments', { method: 'POST', body: JSON.stringify({ id: props.shipmentId }) })
  track.value = await response.json()
})
</script>
