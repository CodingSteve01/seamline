<template>
  <div />
</template>

<script setup lang="ts">
type Outcome = { status: 'done' } | { status: 'cancelled' }
function onClose(outcome: Outcome) {
  if (outcome.status === 'cancelled') return
  notify('saved')
}
</script>
