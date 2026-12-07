<template>
  <div />
</template>

<script setup lang="ts">
const { data: candidates } = await useApi('/api/assignments/candidates')
</script>
