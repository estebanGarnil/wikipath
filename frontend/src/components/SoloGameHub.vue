<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import GraphView from './GraphView.vue'
import ArticlePanel from './ArticlePanel.vue'
import { api } from '../lib/api.js'
import { eventId } from '../lib/pageVisits.js'
import { branchGraph } from '../lib/branchGraph.js'
import { clockLabel, durationLabel, moveBody, gamePaginationPath } from '../lib/gameState.js'

const props = defineProps({ user: Object })
const emit = defineEmits(['login', 'back', 'busy', 'working'])
const state = ref(null), operationBusy = ref(false), error = ref('')
const pending = ref(null), remembered = ref(null), storageError = ref('')
const cache = shallowRef({}), graphBusy = ref(false), graphError = ref(''), graph = ref(null)
const fullscreen = ref(false), layout = ref({ height: 0 }), collapsed = ref(false)
const board = ref(null), boardChallenge = ref(null), boardBusy = ref(false), boardError = ref('')
const abandonDialog = ref(null)
const clock = ref(0)
const countdown = ref(0)
let countdownBaseline = 0
const running = computed(
    () => state.value?.game.status === 'running'
)
const preparing = computed(
    () => running.value &&
        (
            countdown.value > 0 ||
            !active.value
        )
)
let anchor = 0, baseline = 0, ticker, stopped = false, graphController, graphVersion = 0, boardVersion = 0
let expiryChecked = false, nextBoundarySync = 0
const storageKey = computed(() => props.user ? `wikipath-solo-v1:${props.user.id}` : null)
const page = computed(() => state.value ? { page_id: state.value.participant.current_page_id, title: state.value.participant.current_page_title } : null)
const path = computed(() => state.value?.navigation?.path || [])
const active = computed(() => state.value?.navigation?.can_move === true)
const locked = computed(() => operationBusy.value || !!pending.value || !active.value || countdown.value > 0 || clock.value <= 0)
const visible = computed(() => branchGraph(path.value, cache.value))
const neighborhood = computed(() => page.value ? cache.value[`${page.value.page_id}:out`] : null)
const outcome = computed(() => ({succeeded:'Défi réussi', timed_out:'Temps écoulé', abandoned:'Partie abandonnée'})[state.value?.participant.status] || 'Partie terminée')

watch(() => !!pending.value || operationBusy.value || !!remembered.value || !!state.value, value => emit('busy', value), { immediate: true })
watch(operationBusy, value => emit('working', value), {immediate:true})
function persist() {
  if (!storageKey.value) return
  try {
    if (['finished','cancelled'].includes(state.value?.game.status) && !pending.value) {
      sessionStorage.removeItem(storageKey.value)
      return
    }

    sessionStorage.setItem(storageKey.value, JSON.stringify({ gameId: remembered.value, pending: pending.value }))
    storageError.value = ''
  } catch { storageError.value = 'La reprise automatique est indisponible dans ce navigateur. Gardez cet onglet ouvert.' }
}
function remember() {
  if (!storageKey.value) return
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey.value) || 'null')
    if (saved?.gameId && /^[0-9a-f-]{36}$/i.test(saved.gameId)) {
      remembered.value = saved.gameId
      if (['start','move','abandon'].includes(saved.pending?.kind)) pending.value = saved.pending
    }
  } catch { storageError.value = 'Impossible de relire la partie précédente.' }
}
function adopt(data) {
    state.value = data
    remembered.value = data.game.id

    baseline = data.remaining_ms
    countdownBaseline = data.starts_in_ms || 0

    anchor = performance.now()

    clock.value = baseline
    countdown.value = countdownBaseline

    expiryChecked = false
    nextBoundarySync = 0

    persist()
    loadNeighbors()
}
async function refresh() {
  if (!remembered.value) return
  const data = await api(`/api/games/solo/${remembered.value}/`)
  if (!stopped) adopt(data)
}
async function resume() {
  if (operationBusy.value) return
  if (pending.value) return retry()
  operationBusy.value = true; error.value = ''
  try { await refresh() }
  catch (err) {
    error.value = err.message
    if (err.status === 404) {
      graphController?.abort(); ++graphVersion
      state.value = null; remembered.value = null; cache.value = {}
      clock.value = 0; countdown.value = 0; baseline = 0; countdownBaseline = 0
      fullscreen.value = false; collapsed.value = false; layout.value = {height:0}
      graphBusy.value = false; graphError.value = ''
      persist()
    }
  } finally { operationBusy.value = false }
}
async function start() {
    if (!props.user) {
        emit('login')
        return
    }

    if (
        operationBusy.value ||
        pending.value ||
        remembered.value ||
        state.value
    ) {
        return
    }

    const id = eventId()

    remembered.value = id

    pending.value = {
        kind: 'start',
        body: {
            game_id: id
        }
    }

    persist()
    await retry()
}
async function retry() {
  if (operationBusy.value || !pending.value) return
  operationBusy.value = true; error.value = ''
  const action = pending.value
  const base = `/api/games/solo/${remembered.value}/`
  try {
    await api(action.kind === 'start' ? '/api/games/solo/' : base + (action.kind === 'move' ? 'moves/' : 'abandon/'), {method:'POST', body:action.body || {}})
    // Keep the exact request until its canonical state has also been received.
    await refresh()
    pending.value = null; persist()
  } catch (err) {
    error.value = err.message
    if ([400,404,409].includes(err.status)) {
      if (action.kind === 'start') {
        pending.value = null; remembered.value = null; persist()
      } else {
        try { await refresh(); pending.value = null; persist() }
        catch { error.value = 'Impossible de synchroniser la partie. Réessayez la même action.' }
      }
    }
  } finally { operationBusy.value = false }
}
async function move(target, backTo = null) {
  if (locked.value) return
  try {
    pending.value = {kind:'move', body:moveBody(state.value, target, backTo)}
    persist(); await retry()
  } catch (err) { error.value = err.message }
}
function selectNode(node) {
  if (visible.value.navigable.has(node.page_id)) move(node.page_id)
}
function follow(data) {
  if (data.source_id !== page.value?.page_id || data.edge?.source !== data.source_id || data.edge?.target !== data.node?.page_id || data.edge?.type !== 'LINKS_TO') return
  move(data.node.page_id)
}
async function abandon() {
  abandonDialog.value?.close()
  if (!running.value || operationBusy.value || pending.value) return
  pending.value = {kind:'abandon', body:{}}
  persist(); await retry()
}
function catalogue() {
  if (running.value || pending.value || operationBusy.value) return
  graphController?.abort(); ++graphVersion
  state.value = null; cache.value = {}; fullscreen.value = false; layout.value = {height:0}
  collapsed.value = false; graphBusy.value = false; graphError.value = ''
  baseline = 0; countdownBaseline = 0; clock.value = 0; countdown.value = 0
  nextBoundarySync = 0; error.value = ''
  remembered.value = null; persist()
}
async function loadNeighbors(more = false) {
  if (!page.value || fullscreen.value) return
  const id = page.value.page_id, key = `${id}:out`, old = cache.value[key]
  if (old && !more) { graphController?.abort(); ++graphVersion; graphBusy.value = false; return }
  if (more && (!old?.has_more || graphBusy.value || old.edges.length >= 80)) return
  graphController?.abort(); graphController = new AbortController(); const version = ++graphVersion
  graphBusy.value = true; graphError.value = ''
  try {
    const after = more ? old.next_cursor : 0
    const data = await api(`/api/graph/pages/${id}/neighbors/?direction=out&limit=20&after=${encodeURIComponent(after)}`, {signal:graphController.signal})
    if (stopped || version !== graphVersion) return
    const nodes = new Map((more ? old.nodes : []).map(n => [n.page_id,n]))
    const edges = new Map((more ? old.edges : []).map(e => [`${e.source}:${e.target}`,e]))
    data.nodes.forEach(n => nodes.set(n.page_id,n)); data.edges.forEach(e => edges.set(`${e.source}:${e.target}`,e))
    const next = {...cache.value, [key]:{...data,nodes:[...nodes.values()],edges:[...edges.values()]}}
    const keep = new Set(path.value.slice(-4).map(step => `${step.page_id}:out`))
    Object.keys(next).forEach(k => { if (!keep.has(k)) delete next[k] })
    cache.value = next
  } catch (err) { if (version === graphVersion && err.name !== 'AbortError') graphError.value = err.message }
  finally { if (version === graphVersion) graphBusy.value = false }
}
async function showBoard(challenge, url = null) {
  boardChallenge.value = challenge; boardBusy.value = true; boardError.value = ''; board.value = null
  const version = ++boardVersion
  try {
    const data = await api(url || `/api/games/challenges/${challenge.id}/leaderboard/`)
    if (version === boardVersion) board.value = data
  } catch (err) { if (version === boardVersion) boardError.value = err.message }
  finally { if (version === boardVersion) boardBusy.value = false }
}
function resultBoard() {
  showBoard({id:state.value.game.challenge_id, ...state.value.game.rules_snapshot})
}
function visibility() {
  if (document.visibilityState === 'visible' && running.value && !operationBusy.value && !pending.value) resume()
}
watch(fullscreen, value => { if (!value) loadNeighbors() })
function unload(event) {
  if (running.value || pending.value) { event.preventDefault(); event.returnValue = '' }
}
onMounted(async () => {
  remember()
  ticker = setInterval(() => {
      const elapsed = performance.now() - anchor

      countdown.value = Math.max(
          0,
          countdownBaseline - elapsed
      )

      clock.value = Math.max(
          0,
          baseline - Math.max(
              0,
              elapsed - countdownBaseline
          )
      )

      const needsStartSync =
          running.value &&
          countdown.value === 0 &&
          !active.value

      const needsExpirySync =
          running.value &&
          clock.value === 0

      if (
          (needsStartSync || needsExpirySync) &&
          !expiryChecked &&
          performance.now() >= nextBoundarySync &&
          !operationBusy.value &&
          !pending.value
      ) {
          expiryChecked = true

          void resume().finally(() => {
              expiryChecked = false
              nextBoundarySync = performance.now() + 1500
          })
      }
  }, 250)
  document.addEventListener('visibilitychange', visibility)
  window.addEventListener('beforeunload', unload)
  if (remembered.value && !stopped) {
    await resume()
    if (!stopped && ['finished','cancelled'].includes(state.value?.game.status) && !pending.value) catalogue()
  }
})
onBeforeUnmount(() => {
  stopped = true; ++graphVersion; ++boardVersion; graphController?.abort(); clearInterval(ticker)
  document.removeEventListener('visibilitychange', visibility); window.removeEventListener('beforeunload', unload)
})
</script>

<template>
  <section class="game-hub" :class="{'game-playing':!!state}">
    <div v-if="error" class="game-notice" role="alert">{{ error }} <button v-if="pending" :disabled="operationBusy" @click="retry">Réessayer la même action</button><button v-else-if="remembered" :disabled="operationBusy" @click="resume">Synchroniser</button><button v-if="!user" @click="emit('login')">Se connecter</button></div>
    <p v-if="storageError" class="game-notice" role="status">{{ storageError }}</p>
    <template v-if="!state">
        <main class="wiki-solo-menu">
            <header class="wiki-solo-heading">
                <h1 class="wiki-page-title">
                    Contre-la-montre
                </h1>

                <p class="wiki-description">
                    Deux articles vous seront attribués au hasard.
                    Vous disposez de cinq minutes pour rejoindre
                    votre destination en suivant les liens de Wikipédia.
                </p>
            </header>

            <section class="wiki-solo-launch">
                <svg
                    viewBox="0 0 340 145"
                    class="wiki-solo-illustration"
                    aria-hidden="true"
                >
                    <g
                        fill="none"
                        stroke="#c8ccd1"
                        stroke-width="1.5"
                    >
                        <path d="M30 72 L100 30 L170 78 L245 35 L310 72"/>
                        <path d="M30 72 L105 120 L170 78 L240 120 L310 72"/>
                        <path d="M100 30 L245 35"/>
                        <path d="M105 120 L240 120"/>
                    </g>

                    <g fill="#fff" stroke="#a2a9b1">
                        <circle cx="100" cy="30" r="7"/>
                        <circle cx="170" cy="78" r="7"/>
                        <circle cx="245" cy="35" r="7"/>
                        <circle cx="105" cy="120" r="7"/>
                        <circle cx="240" cy="120" r="7"/>
                    </g>

                    <circle cx="30" cy="72" r="15" fill="#202122"/>
                    <circle cx="310" cy="72" r="15" fill="#0645ad"/>

                    <g fill="#fff" text-anchor="middle" font-size="15">
                        <text x="30" y="77">?</text>
                        <text x="310" y="77">?</text>
                    </g>

                    <g fill="#54595d" text-anchor="middle" font-size="11">
                        <text x="30" y="101">Départ</text>
                        <text x="310" y="101">Cible</text>
                    </g>
                </svg>

                <strong class="wiki-solo-duration">
                    05:00
                </strong>

                <p class="wiki-muted">
                    Temps disponible
                </p>

                <button
                    v-if="remembered"
                    class="wiki-button wiki-button--primary"
                    :disabled="operationBusy"
                    @click="resume"
                >
                    Reprendre la partie
                </button>

                <button
                    v-else
                    class="wiki-button wiki-button--primary"
                    :disabled="operationBusy || !!pending"
                    @click="start"
                >
                    {{ operationBusy
                        ? 'Préparation…'
                        : 'Lancer une partie' }}
                </button>

                <p class="wiki-muted">
                    Le parcours sera révélé au lancement.
                </p>

                <p v-if="!user" class="wiki-muted">
                    Un compte est nécessaire pour jouer.
                </p>
            </section>

            <section class="wiki-solo-rules">
                <h2 class="wiki-section-title">
                    Règles du contre-la-montre
                </h2>

                <ul>
                    <li>Le parcours est attribué aléatoirement.</li>
                    <li>Vous disposez de cinq minutes.</li>
                    <li>Seuls les liens de Wikipédia sont utilisables.</li>
                    <li>Vous pouvez revenir aux étapes précédentes.</li>
                    <li>Votre résultat est enregistré à l'arrivée.</li>
                </ul>
            </section>
        </main>
    </template>
    <template v-else>
      <header class="game-status">
        <div><span class="game-start">Depuis {{ state.game.rules_snapshot.start_page_title }}</span><strong>Objectif : {{ state.game.rules_snapshot.target_page_title }}</strong></div>
        <span v-if="running" class="game-clock" :class="{'game-urgent':clock <= 30000}" role="timer" aria-label="Temps restant">{{ clockLabel(clock) }}</span>
        <span>{{ state.participant.move_count }} liens suivis</span>
        <button v-if="running" :disabled="operationBusy || !!pending" @click="abandonDialog.showModal()">Abandonner</button>
        <button v-else :disabled="operationBusy || !!pending" @click="catalogue">Nouvelle partie</button>
      </header>
      <div v-if="!running" class="game-result" role="status"><strong>{{ outcome }}</strong><span v-if="state.participant.status === 'succeeded'">{{ durationLabel(state.participant.elapsed_ms) }} · {{ state.participant.move_count }} liens suivis</span><button @click="resultBoard">Voir le classement</button></div>
      <p v-if="operationBusy" class="game-saving" role="status">Synchronisation de la partie…</p>
      <div
          v-if="preparing"
          class="wiki-solo-countdown"
          role="status"
      >
          <p>La partie commence dans</p>

          <strong>
              {{ countdown > 0
                  ? Math.ceil(countdown / 1000)
                  : '…' }}
          </strong>

          <p>Préparez-vous.</p>
      </div>
      <div v-else class="game-workspace" :class="{'game-reading':fullscreen,'game-collapsed':collapsed}">
        <aside class="game-path" :style="{paddingBottom:fullscreen ? '8px' : layout.height+'px'}"><button class="game-path-toggle" :aria-expanded="!collapsed" @click="collapsed = !collapsed">Parcours {{ collapsed ? '›' : '‹' }}</button>
          <ol><li v-for="(step,index) in path" :key="step.position"><button :disabled="locked || index === path.length-1 || step.page_id === page.page_id" :aria-current="index === path.length-1 ? 'step' : undefined" :title="step.title" @click="move(step.page_id,step.position)"><span>{{ index+1 }}</span><span v-if="!collapsed">{{ step.title }}</span></button></li></ol>
        </aside>
        <section v-if="!fullscreen" class="game-explorer"><div class="game-graph">
          <GraphView ref="graph" :layout-key="collapsed" :nodes="visible.nodes" :edges="visible.edges" :selected="page.page_id" @select="selectNode" />
          <div class="game-graph-tools"><button :disabled="graphBusy || !neighborhood?.has_more || neighborhood?.edges.length >= 80" @click="loadNeighbors(true)">{{ graphBusy ? '…' : '+20 voisins' }}</button><button @click="graph?.fit()">Recentrer</button></div>
          <p v-if="graphError" class="game-graph-error" role="alert">{{ graphError }} <button @click="loadNeighbors(!!neighborhood)">Réessayer</button></p>
        </div><div :style="{height:layout.height+'px',flexShrink:0}"></div></section>
        <ArticlePanel :page="page" :fullscreen="fullscreen" @fullscreen="fullscreen=$event" @layout="layout=$event" @follow="follow" />
      </div>
    </template>
    <dialog ref="abandonDialog" class="game-dialog"><h2>Abandonner cette partie ?</h2><p>Cette tentative sera terminée sans résultat au classement.</p><div><button @click="abandonDialog.close()">Continuer à jouer</button><button @click="abandon">Abandonner</button></div></dialog>
    <div v-if="boardChallenge" class="game-board-overlay" @keydown.esc="boardChallenge=null">
      <section class="game-board" aria-labelledby="game-board-title"><header><h2 id="game-board-title">{{ boardChallenge.start_page_title }} → {{ boardChallenge.target_page_title }}</h2><button autofocus @click="boardChallenge=null; ++boardVersion">Fermer</button></header>
        <p>Meilleur temps par joueur · contre-la-montre</p><p v-if="boardBusy" role="status">Chargement…</p><p v-if="boardError" role="alert">{{ boardError }} <button @click="showBoard(boardChallenge)">Réessayer</button></p>
        <template v-if="board"><p v-if="!board.count">Aucun résultat pour le moment.</p><div class="game-table-scroll"><table v-if="board.results.length"><thead><tr><th>Rang</th><th>Joueur</th><th>Temps</th><th>Liens</th></tr></thead><tbody><tr v-for="row in board.results" :key="row.rank" :class="{'game-podium':row.rank<=3}"><td>{{ row.rank }}</td><td>{{ row.username }}</td><td>{{ durationLabel(row.elapsed_ms) }}</td><td>{{ row.move_count }}</td></tr></tbody></table></div><nav><button v-if="board.previous" @click="showBoard(boardChallenge,gamePaginationPath(board.previous))">Précédents</button><button v-if="board.next" @click="showBoard(boardChallenge,gamePaginationPath(board.next))">Suivants</button></nav></template>
      </section>
    </div>
  </section>
</template>
<style src="../games.css"></style>
<style src="../solo.css"></style>