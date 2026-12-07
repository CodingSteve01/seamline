<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ event: { status: string } }>()
const style = computed(() => ({ opacity: props.event.status === 'pending' ? 0.5 : 1 }))
</script>
