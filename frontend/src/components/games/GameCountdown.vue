<script setup>
import { computed } from 'vue'

const props = defineProps({
  remainingMs: { type: Number, required: true },
  mode: { type: String, default: 'solo' },
})

const seconds = computed(() => Math.max(0, Math.ceil(props.remainingMs / 1000)))
</script>

<template>
  <section class="wiki-game-countdown" aria-label="Préparation de la partie">
    <p class="wiki-muted">{{ mode === 'duel' ? 'Le duel commence dans' : 'La partie commence dans' }}</p>
    <strong class="wiki-countdown-number" role="status" aria-atomic="true">{{ seconds || '…' }}</strong>
    <p class="wiki-muted">{{ seconds ? 'Préparez-vous.' : 'Synchronisation du départ…' }}</p>
  </section>
</template>

<style scoped>
.wiki-game-countdown {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 24px 16px;
  text-align: center;
  overflow-y: auto;
}
.wiki-game-countdown p { margin: 0; font-size: 15px; }
.wiki-countdown-number {
  font-family: var(--wiki-font-heading, Georgia, serif);
  font-size: clamp(64px, 10vw, 104px);
  font-weight: 400;
  font-variant-numeric: tabular-nums;
  line-height: 1.15;
  color: var(--wiki-color-text, #202122);
}
</style>
