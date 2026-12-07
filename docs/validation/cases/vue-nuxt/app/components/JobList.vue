<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ jobs: { status: string }[] }>()
const sorted = computed(() =>
  [...props.jobs].sort((a, b) => (a.status === 'running' ? 0 : 1) - (b.status === 'running' ? 0 : 1)),
)
</script>
