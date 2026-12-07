<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ user: { role: string } }>()
const canDelete = computed(() => props.user.role === 'admin')
</script>
