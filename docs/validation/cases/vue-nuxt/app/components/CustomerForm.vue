<template>
  <div />
</template>

<script setup lang="ts">
import { CustomerRepository } from '~/repositories/CustomerRepository'
const props = defineProps<{ model: object }>()
async function submit() {
  await new CustomerRepository().save(props.model)
}
</script>
