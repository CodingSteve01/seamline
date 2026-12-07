<template>
  <div />
</template>

<script setup lang="ts">
import axios from 'axios'
const stock = ref([])
onMounted(async () => {
  stock.value = (await axios.get('/api/stock')).data
})
</script>
