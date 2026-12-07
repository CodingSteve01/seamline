<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ family: string }>()
const needsWeight = computed(() => props.family === 'livestock')
</script>
