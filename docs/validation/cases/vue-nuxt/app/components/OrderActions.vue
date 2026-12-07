<template>
  <div />
</template>

<script setup lang="ts">
const props = defineProps<{ order: { status: string } }>()
const emit = defineEmits(['refund'])
function cancel() {
  if (props.order.status === 'cancelled') {
    emit('refund')
  }
}
</script>
