<template>
  <div />
</template>

<script setup lang="ts">
const { data: report } = await useAsyncData('report', () => $fetch('/api/report'))
</script>
