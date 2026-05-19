<script setup lang="ts">
defineProps<{
  title?: string
  meta?: string
  compact?: boolean
}>()
</script>

<template>
  <section class="panel" :class="{ compact }">
    <div v-if="title || $slots.actions" class="panel-title">
      <h2 v-if="title">{{ title }}</h2>
      <span v-if="meta" class="meta">{{ meta }}</span>
      <div class="spacer" />
      <slot name="actions" />
    </div>
    <slot />
  </section>
</template>
