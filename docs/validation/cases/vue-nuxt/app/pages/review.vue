<template>
  <div />
</template>

<script setup lang="ts">
const { data: orders } = await useOrdersQuery()
const billable = computed(() => orders.value.filter((o) => o.status !== 'cancelled'))
</script>
