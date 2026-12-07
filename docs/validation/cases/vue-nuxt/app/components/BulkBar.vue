<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ item: { status: string } }>()
const canArchive = computed(() => ['open', 'draft'].includes(props.item.status))
</script>
