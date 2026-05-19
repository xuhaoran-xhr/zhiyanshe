<script setup lang="ts">
defineProps<{
  metrics: Array<{ label: string; value: string | number; note?: string }>
}>()
</script>

<template>
  <div class="metric-strip">
    <div v-for="item in metrics" :key="item.label" class="metric">
      <div class="metric-label">{{ item.label }}</div>
      <div class="metric-value">{{ item.value }}</div>
      <div v-if="item.note" class="metric-note">{{ item.note }}</div>
    </div>
  </div>
</template>
