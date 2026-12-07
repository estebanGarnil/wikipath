<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import GraphView from './GraphView.vue'
import ArticlePanel from './ArticlePanel.vue'
import { api } from '../lib/api.js'
import { eventId } from '../lib/pageVisits.js'
import { branchGraph } from '../lib/branchGraph.js'
import { clockLabel, durationLabel, moveBody } from '../lib/gameState.js'
import { duelClock, duelOutcome, isDuelTerminal } from '../lib/duelState.js'

const props = defineProps({ user: Object })
const emit = defineEmits(['login', 'back', 'busy', 'working'])
const inviteCode = ref('')
const state = ref(null), remembered = ref(null), pending = ref(null)
const loading = ref(true), operationBusy = ref(false), error = ref(''), storageError = ref('')
const unavailable = ref(false)
const connection = ref('offline'), copied = ref(false), clock = ref(0), countdown = ref(0)
const cache = shallowRef({}), graphBusy = ref(false), graphError = ref(''), graph = ref(null)
const fullscreen = ref(false), layout = ref({height:0}), collapsed = ref(false), abandonDialog = ref(null)
let stopped = false, graphController, graphVersion = 0, ticker, poller, heartbeat, reconnectTimer
let socket, reconnectAttempt = 0, anchor = 0, clockSource = null, revision = 0, refreshFlight = null
let refreshQueued = false, boundaryRefreshAt = 0, lastPong = 0
const storageKey = computed(() => props.user ? `wikipath-duel-v1:${props.user.id}` : null)
const terminal = computed(() => isDuelTerminal(state.value))
const waiting = computed(() => state.value?.game.status === 'waiting')
const revealed = computed(() => !!state.value?.game.rules_snapshot?.start_page_id)
const page = computed(() => revealed.value && state.value?.participant?.current_page_id ? {page_id:state.value.participant.current_page_id, title:state.value.participant.current_page_title} : null)
const path = computed(() => state.value?.navigation?.path || [])
const own = computed(() => state.value?.participants.find(p => p.user_id === props.user?.id))
const opponent = computed(() => state.value?.participants.find(p => p.user_id !== props.user?.id))
const locked = computed(() => operationBusy.value || !!pending.value || !state.value?.navigation?.can_move || countdown.value > 0 || clock.value <= 0)
const visible = computed(() => branchGraph(path.value, cache.value))
const neighborhood = computed(() => page.value ? cache.value[`${page.value.page_id}:out`] : null)
const outcome = computed(() => duelOutcome(state.value))
const setupLocked = computed(() => loading.value || operationBusy.value || !!pending.value || !!remembered.value)
watch(() => !!remembered.value || !!pending.value || operationBusy.value, value => emit('busy', value), {immediate:true})
watch(operationBusy, value => emit('working', value), {immediate:true})

function persist() {
  if (!storageKey.value) return
  try {
    if ((terminal.value || (!remembered.value && !pending.value)) && !pending.value) {
      sessionStorage.removeItem(storageKey.value)
      return
    }
    sessionStorage.setItem(storageKey.value, JSON.stringify({gameId:remembered.value, pending:pending.value}))
    storageError.value=''
  } catch { storageError.value='La reprise automatique est indisponible. Gardez cet onglet ouvert.' }
}
function remember() {
  if (!storageKey.value) return
  try {
    const saved=JSON.parse(sessionStorage.getItem(storageKey.value) || 'null')
    if (/^[0-9a-f-]{36}$/i.test(saved?.gameId || '')) remembered.value=saved.gameId
    if (['create','join','ready','move','abandon'].includes(saved?.pending?.kind)) pending.value=saved.pending
  } catch { storageError.value='Impossible de relire le salon précédent.' }
}
function tick() {
  const values=duelClock(clockSource, performance.now()-anchor)
  clock.value=values.remaining; countdown.value=values.startsIn
}
function adopt(data) {
  if (stopped) return
  unavailable.value=false; state.value=data; remembered.value=data.game.id
  clockSource=data; anchor=performance.now(); tick(); persist()
  if (terminal.value) stopSocket()
  else connectSocket()
  // Le serveur ne renvoie aucune page avant la révélation du parcours.
  if (page.value) loadNeighbors()
}
async function refresh() {
  if (stopped || !remembered.value) return
  if (operationBusy.value) { refreshQueued=true; return }
  if (refreshFlight) { refreshQueued=true; return refreshFlight }
  const version=revision, id=remembered.value
  refreshFlight=(async () => {
    try {
      const data=await api(`/api/games/duels/${id}/state/`)
      if (!stopped && version===revision && id===remembered.value) { adopt(data); error.value='' }
    } catch (err) {
      if (!stopped && version===revision) {
        error.value=err.message
        if (err.status===404) { unavailable.value=true; stopSocket() }
      }
    } finally { refreshFlight=null }
  })()
  await refreshFlight
  if (refreshQueued && !operationBusy.value && !stopped) { refreshQueued=false; void refresh() }
}
function stopSocket() {
  clearTimeout(reconnectTimer); clearInterval(heartbeat)
  reconnectTimer=null; heartbeat=null
  if (socket) { const old=socket; socket=null; old.onclose=null; old.close() }
  connection.value='offline'
}
function connectSocket() {
  if (stopped || unavailable.value || !remembered.value || terminal.value || socket || reconnectTimer) return
  connection.value='connecting'
  const id=remembered.value
  const ws=new WebSocket(`${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws/games/duels/${id}/`)
  socket=ws
  ws.onopen=() => {
    if (socket!==ws) return
    connection.value='online'; reconnectAttempt=0; lastPong=Date.now()
    ws.send(JSON.stringify({type:'room.sync'}))
    clearInterval(heartbeat)
    heartbeat=setInterval(() => {
      if (Date.now()-lastPong>45000) { ws.close(); return }
      if (ws.readyState===WebSocket.OPEN) ws.send(JSON.stringify({type:'ping'}))
    },15000)
    void refresh()
  }
  ws.onmessage=event => {
    if (socket!==ws || id!==remembered.value) return
    let message; try { message=JSON.parse(event.data) } catch { return }
    lastPong=Date.now()
    if (message.type==='duel.room_state') void refresh()
  }
  ws.onerror=() => { connection.value='offline' }
  ws.onclose=event => {
    if (socket!==ws) return
    socket=null; clearInterval(heartbeat); connection.value='offline'
    if (event.code===4401) { error.value='Votre session a expiré. Reconnectez-vous pour retrouver le duel.'; return }
    if (event.code===4404) { error.value='Ce salon est inaccessible avec ce compte.'; return }
    if (stopped || terminal.value || remembered.value!==id) return
    const delay=Math.min(15000,1000*2**Math.min(reconnectAttempt++,4))+Math.random()*400
    reconnectTimer=setTimeout(() => { reconnectTimer=null; connectSocket() },delay)
  }
}
async function submit(kind, body) {
  if (!props.user) { emit('login'); return }
  if (operationBusy.value || pending.value) return
  pending.value={kind,body}; persist(); await retry()
}
async function createRoom() {
  if (setupLocked.value) return
  await submit('create',{game_id:eventId()})
}
async function joinRoom() {
  if (setupLocked.value) return
  if (!props.user) { emit('login'); return }
  const code=inviteCode.value.trim().toUpperCase()
  if (!/^[0-9A-F]{12}$/.test(code)) { error.value='Saisissez le code de 12 caractères du salon.'; return }
  await submit('join',{invite_code:code})
}
async function retry() {
  if (operationBusy.value || !pending.value) return
  operationBusy.value=true; error.value=''; ++revision
  const action=pending.value
  const base=`/api/games/duels/${remembered.value}/`
  const url=action.kind==='create' ? '/api/games/duels/' : action.kind==='join' ? '/api/games/duels/join/' : base+({ready:'ready/',move:'moves/',abandon:'abandon/'}[action.kind])
  try {
    const result=await api(url,{method:'POST',body:action.body})
    remembered.value=result.game.id; persist()
    const current=await api(`/api/games/duels/${remembered.value}/state/`)
    if (!stopped) { pending.value=null; adopt(current); persist() }
  } catch (err) {
    if (stopped) return
    error.value=err.message
    if ([400,404,409].includes(err.status)) {
      if (['create','join'].includes(action.kind) && !remembered.value) { pending.value=null; persist() }
      else {
        try {
          const current=await api(`/api/games/duels/${remembered.value}/state/`)
          if (!stopped) { pending.value=null; adopt(current); persist() }
        } catch { error.value+=' La synchronisation reste nécessaire : réessayez.' }
      }
    }
  } finally {
    operationBusy.value=false
    if (refreshQueued && !stopped) { refreshQueued=false; void refresh() }
  }
}
async function move(target, backTo=null) {
  if (locked.value) return
  try { await submit('move',moveBody(state.value,target,backTo)) }
  catch(err) { error.value=err.message }
}
function selectNode(node) { if (visible.value.navigable.has(node.page_id)) move(node.page_id) }
function follow(data) {
  if (data.source_id!==page.value?.page_id || data.edge?.source!==data.source_id || data.edge?.target!==data.node?.page_id || data.edge?.type!=='LINKS_TO') return
  move(data.node.page_id)
}
function abandon() { abandonDialog.value?.close(); if (!terminal.value) submit('abandon',{}) }
async function copyCode() {
  try { await navigator.clipboard.writeText(state.value.game.invite_code); copied.value=true }
  catch { error.value='Sélectionnez le code ci-dessous pour le copier.' }
}
function catalogue() {
  if ((!terminal.value && !unavailable.value) || operationBusy.value || (pending.value && !unavailable.value)) return
  ++revision; stopSocket(); graphController?.abort(); ++graphVersion
  state.value=null; remembered.value=null; pending.value=null; unavailable.value=false; cache.value={}; fullscreen.value=false; layout.value={height:0}
  copied.value=false; clockSource=null; clock.value=0; countdown.value=0; graphBusy.value=false; graphError.value=''; collapsed.value=false; error.value=''; persist()
}
async function loadNeighbors(more = false) {
  if (!page.value || fullscreen.value) return
  const id = page.value.page_id, key = `${id}:out`, old = cache.value[key]
  if (old && !more) { graphController?.abort(); ++graphVersion; graphBusy.value = false; return }
  if (!more && graphBusy.value && graphController && !graphController.signal.aborted && graphRequestKey===key) return
  if (more && (!old?.has_more || graphBusy.value || old.edges.length >= 80)) return
  graphController?.abort(); graphController = new AbortController(); const version = ++graphVersion
  graphRequestKey=key; graphBusy.value = true; graphError.value = ''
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
let graphRequestKey = null
watch(fullscreen,value => { if (!value) loadNeighbors() })
function visibility() { if (document.visibilityState==='visible') { connectSocket(); void refresh() } }
function unload(event) {
  if (pending.value || (state.value && !terminal.value)) { event.preventDefault(); event.returnValue='' }
}
onMounted(async () => {
  remember()
  ticker=setInterval(() => {
    tick()
    if (state.value?.game.status==='running' && !operationBusy.value && performance.now()-boundaryRefreshAt>1500 &&
        ((countdown.value===0 && !state.value.navigation.can_move) || clock.value===0)) {
      boundaryRefreshAt=performance.now(); void refresh()
    }
  },200)
  poller=setInterval(() => { if (remembered.value && !terminal.value && document.visibilityState==='visible') void refresh() },5000)
  document.addEventListener('visibilitychange',visibility); window.addEventListener('beforeunload',unload)
  try {
    if (pending.value) await retry()
    else if (remembered.value) await refresh()
    if (!stopped && terminal.value && !pending.value) catalogue()
  } finally { loading.value=false }
})
onBeforeUnmount(() => {
  stopped=true; ++revision; stopSocket(); graphController?.abort(); clearInterval(ticker); clearInterval(poller)
  document.removeEventListener('visibilitychange',visibility); window.removeEventListener('beforeunload',unload)
})
</script>

<template>
  <section class="game-hub" :class="{'game-playing':state && !waiting && revealed}">
    <div v-if="error" class="game-notice" role="alert">{{ error }}
      <button v-if="pending" :disabled="operationBusy" @click="retry">Réessayer la même action</button>
      <button v-else-if="remembered && !unavailable" :disabled="operationBusy" @click="refresh">Synchroniser</button>
      <button v-if="unavailable" :disabled="operationBusy" @click="catalogue">Revenir aux salons</button>
      <button v-if="!user" @click="emit('login')">Se connecter</button>
    </div>
    <p v-if="storageError" class="game-notice">{{ storageError }}</p>
    <template v-if="!state">
      <main class="wiki-duel-menu" aria-labelledby="duel-title">
        <header class="wiki-duel-heading">
          <h1 id="duel-title" class="wiki-page-title">Duel</h1>
          <p class="wiki-description">Affrontez un autre joueur sur un parcours attribué au hasard. Vous disposez de cinq minutes pour atteindre la même destination. Le premier arrivé gagne.</p>
          <p v-if="!user" class="wiki-muted">Un compte est nécessaire pour jouer. <button class="wiki-link" @click="emit('login')">Se connecter</button></p>
        </header>
        <p v-if="loading || operationBusy" class="wiki-muted" role="status">Synchronisation…</p>
        <button v-if="remembered && !pending && !unavailable" class="wiki-link" :disabled="operationBusy" @click="refresh">Retrouver le salon</button>
        <div class="wiki-duel-setup">
          <form @submit.prevent="createRoom">
            <h2 class="wiki-section-title">Créer un salon</h2>
            <p class="wiki-description">Invitez un ami à l’aide du code du salon. Le parcours sera révélé lorsque vous serez tous les deux prêts.</p>
            <button type="submit" class="wiki-button wiki-button--primary" :disabled="setupLocked">Créer un salon</button>
          </form>
          <form @submit.prevent="joinRoom">
            <h2 class="wiki-section-title">Rejoindre un ami</h2>
            <label for="duel-code">Code du salon</label>
            <input id="duel-code" class="wiki-input" v-model="inviteCode" maxlength="12" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="12 caractères" :disabled="setupLocked" />
            <button type="submit" class="wiki-button" :disabled="setupLocked">Rejoindre</button>
          </form>
        </div>
        <section class="wiki-duel-rules">
          <h2 class="wiki-section-title">Règles du duel</h2>
          <ol><li>Créez ou rejoignez un salon privé.</li><li>Indiquez que vous êtes prêts. Le parcours sera révélé aux deux joueurs.</li><li>Après le compte à rebours, suivez les liens de Wikipédia jusqu’à la destination.</li></ol>
        </section>
      </main>
    </template>
    <template v-else>
      <div v-if="!terminal" class="duel-connection" role="status">{{ connection==='online' ? 'Salon connecté' : 'Reconnexion en cours · actualisation automatique' }}</div>
      <main v-if="waiting" class="wiki-duel-menu wiki-duel-lobby" aria-labelledby="lobby-title">
        <h1 id="lobby-title" class="wiki-page-title">Salon de duel</h1>
        <p class="wiki-description">Le parcours sera révélé lorsque les deux joueurs seront prêts.</p>
        <div class="duel-invite"><span>Code du salon</span><strong>{{ state.game.invite_code }}</strong><button class="wiki-link" @click="copyCode">{{ copied ? 'Copié' : 'Copier' }}</button></div>
        <h2 class="wiki-section-title wiki-duel-players-title">Joueurs</h2>
        <ul class="duel-players">
          <li v-for="player in state.participants" :key="player.user_id"><strong>{{ player.username }}{{ player.user_id===user?.id ? ' (vous)' : '' }}</strong><span :class="{'wiki-duel-ready':player.is_ready}">{{ player.is_ready ? 'Prêt' : 'Pas encore prêt' }}</span></li>
          <li v-if="state.participants.length<2"><span>En attente d’un adversaire…</span></li>
        </ul>
        <div class="duel-actions"><button class="wiki-button wiki-button--primary" :aria-pressed="!!own?.is_ready" :disabled="operationBusy || !!pending" @click="submit('ready',{is_ready:!own?.is_ready})">{{ own?.is_ready ? 'Je ne suis plus prêt' : 'Je suis prêt' }}</button><button class="wiki-link" :disabled="operationBusy || !!pending" @click="abandonDialog.showModal()">Quitter le salon</button></div>
      </main>
      <main v-else-if="!revealed" class="wiki-duel-menu">
        <h1 class="wiki-page-title">{{ outcome }}</h1>
        <p class="wiki-description">Le salon a été fermé avant la révélation du parcours.</p>
        <button class="wiki-button wiki-button--primary" :disabled="operationBusy || !!pending" @click="catalogue">Autre duel</button>
      </main>
      <template v-else>
        <header class="game-status">
          <div><span class="game-start">{{ state.game.rules_snapshot.start_page_title }} · contre {{ opponent?.username || 'votre adversaire' }}</span><strong>Objectif : {{ state.game.rules_snapshot.target_page_title }}</strong></div>
          <span v-if="!terminal" class="game-clock" :class="{'game-urgent':clock<=30000}" role="timer" aria-label="Temps restant">{{ clockLabel(clock) }}</span>
          <span>{{ state.participant.move_count }} liens suivis</span>
          <button v-if="!terminal" :disabled="operationBusy || !!pending" @click="abandonDialog.showModal()">Abandonner</button>
          <button v-else :disabled="operationBusy || !!pending" @click="catalogue">Autre duel</button>
        </header>
        <div v-if="terminal" class="game-result" role="status"><strong>{{ outcome }}</strong><span v-if="state.participant.status==='succeeded'">{{ durationLabel(state.participant.elapsed_ms) }} · {{ state.participant.move_count }} liens suivis</span><span v-else-if="state.participant.status==='won_forfeit'">Votre adversaire a abandonné.</span></div>
        <div v-if="!terminal && (countdown>0 || !state.navigation.can_move)" class="duel-countdown" role="status"><p>Le duel commence dans</p><strong>{{ countdown>0 ? Math.ceil(countdown/1000) : '…' }}</strong><p>{{ countdown>0 ? 'Préparez-vous.' : 'Synchronisation du départ…' }}</p></div>
        <div v-else-if="page" class="game-workspace" :class="{'game-reading':fullscreen,'game-collapsed':collapsed}">
          <aside class="game-path" :style="{paddingBottom:fullscreen ? '8px' : layout.height+'px'}"><button class="game-path-toggle" :aria-expanded="!collapsed" @click="collapsed=!collapsed">Parcours {{ collapsed ? '›' : '‹' }}</button><ol><li v-for="(step,index) in path" :key="step.position"><button :disabled="locked || index===path.length-1 || step.page_id===page.page_id" :aria-current="index===path.length-1 ? 'step' : undefined" :title="step.title" @click="move(step.page_id,step.position)"><span>{{ index+1 }}</span><span v-if="!collapsed">{{ step.title }}</span></button></li></ol></aside>
          <section v-if="!fullscreen" class="game-explorer"><div class="game-graph"><GraphView ref="graph" :layout-key="collapsed" :nodes="visible.nodes" :edges="visible.edges" :selected="page.page_id" @select="selectNode" /><div class="game-graph-tools"><button :disabled="graphBusy || !neighborhood?.has_more || neighborhood?.edges.length>=80" @click="loadNeighbors(true)">{{ graphBusy ? '…' : '+20 voisins' }}</button><button @click="graph?.fit()">Recentrer</button></div><p v-if="graphError" class="game-graph-error" role="alert">{{ graphError }} <button @click="loadNeighbors(!!neighborhood)">Réessayer</button></p></div><div :style="{height:layout.height+'px',flexShrink:0}"></div></section>
          <ArticlePanel :page="page" :fullscreen="fullscreen" @fullscreen="fullscreen=$event" @layout="layout=$event" @follow="follow" />
          <span v-if="operationBusy" class="duel-saving" role="status">Envoi…</span>
        </div>
      </template>
    </template>
    <dialog ref="abandonDialog" class="game-dialog"><h2>{{ waiting || countdown>0 ? 'Quitter le salon ?' : 'Abandonner le duel ?' }}</h2><p>{{ waiting || countdown>0 ? 'Le duel sera annulé pour les deux joueurs.' : 'Votre adversaire gagnera par forfait.' }}</p><div><button @click="abandonDialog.close()">Rester</button><button :disabled="operationBusy || !!pending" @click="abandon">Confirmer</button></div></dialog>
  </section>
</template>
<style src="../games.css"></style>
<style src="../duel-menu.css"></style>
