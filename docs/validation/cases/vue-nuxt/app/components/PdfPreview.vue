<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ url: string }>()
const blob = ref<Blob | null>(null)
onMounted(async () => {
  blob.value = await (await fetch(props.url)).blob()
})
</script>
