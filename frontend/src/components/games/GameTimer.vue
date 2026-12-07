<script setup>
import { computed } from 'vue'

const props = defineProps({
  remainingMs: { type: Number, required: true },
  durationSeconds: { type: Number, default: 300 },
  preparing: Boolean,
})

const seconds = computed(() => Math.max(0, Math.ceil(props.remainingMs / 1000)))
const label = computed(() => `${String(Math.floor(seconds.value / 60)).padStart(2, '0')}:${String(seconds.value % 60).padStart(2, '0')}`)
const percentage = computed(() => Math.max(0, Math.min(100,
  props.remainingMs / (Math.max(1, props.durationSeconds) * 1000) * 100
)))
const urgent = computed(() => !props.preparing && props.remainingMs <= 30000)
</script>

<template>
  <div class="wiki-game-timer" :class="{ 'is-urgent': urgent }">
    <span class="wiki-hud-label">Temps restant</span>
    <strong role="timer" aria-label="Temps restant">{{ label }}</strong>
  </div>
  <div class="wiki-game-time-track" aria-hidden="true" :class="{ 'is-urgent': urgent }">
    <div :style="{ width: `${percentage}%` }"></div>
  </div>
</template>
