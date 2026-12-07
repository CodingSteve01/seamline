<template>
  <div />
</template>

<script setup lang="ts">
const { data: orders } = await useFetch('/api/orders')
</script>
