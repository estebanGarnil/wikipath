<script setup>
import { computed } from 'vue'
import GameLeaderboard from './GameLeaderboard.vue'

const props = defineProps({
  state: { type: Object, required: true },
  mode: { type: String, required: true },
  user: Object,
  busy: Boolean,
})
const emit = defineEmits(['restart', 'review'])
const game = computed(() => props.state.game)
const player = computed(() => props.state.participant || {})
const rules = computed(() => game.value.rules_snapshot || {})
const path = computed(() => props.state.navigation?.path || [])
const cancelled = computed(() => game.value.status === 'cancelled')
const status = computed(() => cancelled.value ? 'cancelled' : player.value.status)
const reached = computed(() => status.value === 'succeeded')
const title = computed(() => ({
  succeeded: props.mode === 'duel' ? 'Victoire' : 'Défi réussi',
  won_forfeit: 'Victoire par forfait', lost: 'Défaite',
  timed_out: 'Temps écoulé', abandoned: 'Partie abandonnée', cancelled: 'Duel annulé',
})[status.value] || 'Partie terminée')
const description = computed(() => ({
  succeeded: props.mode === 'duel' ? 'Vous avez atteint la destination avant votre adversaire.' : 'Vous avez atteint la destination dans le temps imparti.',
  won_forfeit: 'Votre adversaire a abandonné le duel.',
  lost: 'Votre adversaire a remporté le duel.',
  timed_out: props.mode === 'duel' ? 'Aucun joueur n’a atteint la destination dans le temps imparti.' : 'Vous n’avez pas atteint la destination dans le temps imparti.',
  abandoned: 'Vous avez mis fin à votre participation.',
  cancelled: 'Le duel a été annulé avant le départ.',
})[status.value] || '')
const duration = computed(() => {
  if (reached.value && player.value.elapsed_ms != null) return player.value.elapsed_ms
  if (cancelled.value) return null
  const start = Date.parse(game.value.started_at || '')
  const end = Date.parse(game.value.finished_at || player.value.finished_at || '')
  if (!Number.isFinite(start) || !Number.isFinite(end)) return null
  const max = Number(rules.value.time_limit_seconds) * 1000
  return Math.max(0, Math.min(end - start, max > 0 ? max : Infinity))
})
function formatTime(ms) {
  if (ms == null) return '—'
  const seconds = Math.floor(ms / 1000)
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}
function participantResult(item) {
  if (cancelled.value) return 'Annulé'
  return ({ succeeded: 'Victoire', won_forfeit: 'Victoire par forfait', lost: 'Défaite', timed_out: 'Temps écoulé', abandoned: 'Abandon' })[item.status] || '—'
}
</script>

<template>
  <main class="wiki-result-page" aria-labelledby="wiki-result-title">
    <header class="wiki-result-heading">
      <p class="wiki-muted">{{ mode === 'duel' ? 'Duel' : 'Contre-la-montre' }} · Résultat de la partie</p>
      <h1 id="wiki-result-title" class="wiki-page-title" :class="{'wiki-result-success': reached || status === 'won_forfeit'}">{{ title }}</h1>
      <p class="wiki-description">{{ description }}</p>
    </header>
    <div v-if="rules.start_page_title && rules.target_page_title" class="wiki-result-route">
      <div><span class="wiki-muted">Départ</span><strong>{{ rules.start_page_title }}</strong></div>
      <div><span class="wiki-muted">Destination</span><strong>{{ rules.target_page_title }}</strong></div>
    </div>
    <div v-if="!cancelled" class="wiki-result-metrics">
      <div><span class="wiki-muted">{{ mode === 'duel' && !reached ? 'Durée du duel' : 'Temps utilisé' }}</span><strong>{{ formatTime(duration) }}</strong></div>
      <div><span class="wiki-muted">Liens suivis</span><strong>{{ player.move_count ?? '—' }}</strong></div>
      <div><span class="wiki-muted">Destination</span><strong class="wiki-result-destination">{{ reached ? 'Atteinte' : 'Non atteinte' }}</strong></div>
    </div>
    <div class="wiki-result-actions">
      <button type="button" class="wiki-button wiki-button--primary" :disabled="busy" @click="emit('restart')">{{ mode === 'duel' ? 'Nouveau duel' : 'Nouvelle partie' }}</button>
      <button v-if="path.length && rules.start_page_id" type="button" class="wiki-link" :disabled="busy" @click="emit('review')">Revoir le graphe</button>
    </div>
    <section v-if="mode === 'duel' && state.participants?.length" class="wiki-result-section">
      <h2 class="wiki-section-title">Résultats du duel</h2>
      <table class="wiki-result-table">
        <thead><tr><th scope="col">Joueur</th><th scope="col">Résultat</th></tr></thead>
        <tbody><tr v-for="item in state.participants" :key="item.user_id" :class="{'wiki-result-own': item.user_id === user?.id}"><td>{{ item.username }}<span v-if="item.user_id === user?.id" class="wiki-muted"> (vous)</span></td><td>{{ participantResult(item) }}</td></tr></tbody>
      </table>
    </section>
    <section v-if="path.length" class="wiki-result-section">
      <h2 class="wiki-section-title">Votre parcours</h2>
      <p class="wiki-muted">Dernière branche du parcours. Les liens suivis incluent aussi les détours effectués.</p>
      <ol class="wiki-result-path"><li v-for="(step, index) in path" :key="step.position"><span class="wiki-result-step">{{ index + 1 }}</span><span>{{ step.title }}</span></li></ol>
    </section>
    <GameLeaderboard v-if="mode === 'solo' && game.challenge_id" :key="game.id" :challenge-id="game.challenge_id" :user="user" />
  </main>
</template>
<style src="../../game-results.css"></style>
