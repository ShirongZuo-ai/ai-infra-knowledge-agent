<template>
  <section class="metric-card">
    <div class="metric-card__icon">
      <el-icon>
        <component :is="icon" />
      </el-icon>
    </div>
    <div>
      <p class="metric-card__label">{{ label }}</p>
      <strong class="metric-card__value">{{ value }}</strong>
      <span v-if="hint" class="metric-card__hint">{{ hint }}</span>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { Component } from 'vue';

defineProps<{
  label: string;
  value: string | number;
  hint?: string;
  icon: Component;
}>();
</script>
