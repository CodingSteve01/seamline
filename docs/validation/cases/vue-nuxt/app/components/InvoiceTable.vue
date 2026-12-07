<template>
  <div />
</template>

<script setup lang="ts">
const rows = ref([])
onMounted(async () => {
  rows.value = await $fetch('/api/invoices')
})
</script>
