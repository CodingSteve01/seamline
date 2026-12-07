<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ run: { Status: string } }>()
const canRestart = computed(() => props.run.Status === 'Done')
</script>
