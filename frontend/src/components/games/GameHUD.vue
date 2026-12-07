<script setup>
import GameTimer from './GameTimer.vue'

defineProps({
  startTitle: { type: String, required: true },
  targetTitle: { type: String, required: true },
  remainingMs: { type: Number, required: true },
  durationSeconds: { type: Number, default: 300 },
  moveCount: { type: Number, default: 0 },
  running: Boolean,
  preparing: Boolean,
  busy: Boolean,
  opponent: { type: String, default: '' },
  restartLabel: { type: String, default: 'Nouvelle partie' },
})

const emit = defineEmits(['abandon', 'restart'])
</script>

<template>
  <header class="wiki-game-hud" aria-label="Informations de la partie">
    <div class="wiki-hud-route">
      <p class="wiki-hud-origin">Départ : {{ startTitle }}<template v-if="opponent"> · contre {{ opponent }}</template></p>
      <span class="wiki-hud-label">Destination</span>
      <h2 class="wiki-hud-target">{{ targetTitle }}</h2>
    </div>

    <GameTimer
      v-if="running"
      :remaining-ms="remainingMs"
      :duration-seconds="durationSeconds"
      :preparing="preparing"
    />

    <div class="wiki-hud-moves">
      <span class="wiki-hud-label">Liens suivis</span>
      <strong>{{ moveCount }}</strong>
    </div>

    <div class="wiki-hud-actions">
      <button v-if="running" type="button" class="wiki-link wiki-hud-abandon" :disabled="busy" @click="emit('abandon')">Abandonner</button>
      <button v-else type="button" class="wiki-button wiki-button--primary" :disabled="busy" @click="emit('restart')">{{ restartLabel }}</button>
    </div>
  </header>
</template>

<style src="../../game-hud-play.css"></style>
