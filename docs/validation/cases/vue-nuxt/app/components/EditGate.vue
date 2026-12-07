<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ doc: { state: string } }>()
const canEdit = computed(() => props.doc.state === 'draft')
</script>
