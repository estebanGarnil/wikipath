<script setup>
import { ref, watch, onBeforeUnmount } from 'vue'
import { api } from '../../lib/api.js'
import { gamePaginationPath } from '../../lib/gameState.js'
const props = defineProps({ challengeId: { type: String, required: true }, user: Object })
const board = ref(null), busy = ref(false), error = ref('')
let version = 0, controller, lastUrl
async function load(url = null) {
  const endpoint = url || `/api/games/challenges/${props.challengeId}/leaderboard/`
  lastUrl = endpoint
  controller?.abort()
  controller = new AbortController()
  const current = ++version
  busy.value = true; error.value = ''
  try {
    const data = await api(endpoint, { signal: controller.signal })
    if (current === version) board.value = data
  } catch (err) {
    if (current === version && err.name !== 'AbortError') error.value = err.message || 'Impossible de charger le classement.'
  } finally { if (current === version) busy.value = false }
}
function paginate(url) {
  try { const next = gamePaginationPath(url); if (next) void load(next) }
  catch { error.value = 'Impossible de charger cette page.' }
}
function formatTime(ms) {
  if (ms == null) return '—'
  const seconds = Math.floor(ms / 1000)
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}.${String(ms % 1000).padStart(3, '0')}`
}
watch(() => props.challengeId, () => { board.value = null; void load() }, { immediate: true })
onBeforeUnmount(() => { ++version; controller?.abort() })
</script>
<template>
  <section class="wiki-result-section" aria-labelledby="wiki-leaderboard-title">
    <h2 id="wiki-leaderboard-title" class="wiki-section-title">Classement du parcours</h2>
    <p class="wiki-muted">Meilleur temps par joueur sur ce défi. Les millisecondes permettent de départager les résultats.</p>
    <p v-if="busy" class="wiki-muted" role="status">Chargement du classement…</p>
    <p v-if="error" role="alert">{{ error }} <button class="wiki-link" :disabled="busy" @click="load(lastUrl)">Réessayer</button></p>
    <template v-if="board">
      <p v-if="!board.results.length && !busy" class="wiki-muted">Aucun résultat pour le moment.</p>
      <div v-if="board.results.length" class="wiki-result-table-scroll">
        <table class="wiki-result-table">
          <thead><tr><th scope="col">Rang</th><th scope="col">Joueur</th><th scope="col" class="wiki-result-number">Temps</th><th scope="col" class="wiki-result-number">Liens</th></tr></thead>
          <tbody><tr v-for="row in board.results" :key="row.rank" :class="{'wiki-result-own': row.username === user?.username}"><td>{{ row.rank }}</td><td>{{ row.username }}<span v-if="row.username === user?.username" class="wiki-muted"> (vous)</span></td><td class="wiki-result-number">{{ formatTime(row.elapsed_ms) }}</td><td class="wiki-result-number">{{ row.move_count }}</td></tr></tbody>
        </table>
      </div>
      <nav v-if="board.previous || board.next" class="wiki-result-pagination" aria-label="Pagination du classement">
        <button class="wiki-link" :disabled="busy || !board.previous" @click="paginate(board.previous)">Précédent</button>
        <span class="wiki-muted">{{ board.count }} résultats</span>
        <button class="wiki-link" :disabled="busy || !board.next" @click="paginate(board.next)">Suivant</button>
      </nav>
    </template>
  </section>
</template>
