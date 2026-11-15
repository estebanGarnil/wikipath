<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import SoloGameHub from './SoloGameHub.vue'
import DuelHub from './DuelHub.vue'
import { api } from '../lib/api.js'
import { findResumableGame } from '../lib/gameResume.js'
const props = defineProps({ user: Object })
const emit = defineEmits(['login', 'back'])
const mode = ref(null), working = ref(false), checking = ref(false), saved = ref({})
let generation = 0
async function menu() {
  if (working.value) return
  mode.value = null
  checking.value = true
  const version = ++generation
  try {
    const entries = await Promise.all(['solo', 'duel'].map(async name => [name, await findResumableGame(name, props.user?.id, sessionStorage, api)]))
    if (version === generation) saved.value = Object.fromEntries(entries)
  } finally { if (version === generation) checking.value = false }
}
function choose(value) { if (!checking.value) mode.value = value }
onMounted(menu)
onBeforeUnmount(() => { ++generation })
</script>
<template>
  <section class="games-shell">
    <div v-if="!mode" class="games-menu">
      <button class="game-back" @click="emit('back')">← Accueil</button>
      <h1>À vous de jouer</h1>
      <p>Un départ, une destination. Trouvez votre chemin.</p>
      <p v-if="checking" role="status">Vérification des parties en cours…</p>
      <div class="games-mode-cards">
        <article>
          <span class="games-mode-meta">SOLO · 5 MINUTES</span>
          <h2>Contre-la-montre</h2>
          <p>Rejoignez la cible avant la fin du temps et améliorez votre record.</p>
          <p v-if="saved.solo" class="games-resume-note">{{ saved.solo.title || 'Une tentative reste à synchroniser.' }}</p>
          <button class="game-primary" :disabled="checking" @click="choose('solo')">{{ saved.solo ? 'Reprendre' : 'Choisir un défi' }}</button>
        </article>
        <article>
          <span class="games-mode-meta">2 JOUEURS · EN DIRECT</span>
          <h2>Duel</h2>
          <p>Invitez un ami. Même parcours, même départ : le premier arrivé gagne.</p>
          <p v-if="saved.duel" class="games-resume-note">{{ saved.duel.title || 'Un salon reste à synchroniser.' }}</p>
          <button class="game-primary" :disabled="checking" @click="choose('duel')">{{ saved.duel ? 'Reprendre le duel' : 'Créer ou rejoindre un salon' }}</button>
        </article>
      </div>
    </div>
    <template v-else>
      <nav class="games-mode-bar" aria-label="Navigation des jeux"><button :disabled="working" @click="menu">← Modes de jeu</button><span>{{ mode === 'solo' ? 'Contre-la-montre' : 'Duel' }}</span></nav>
      <SoloGameHub v-if="mode === 'solo'" :user="user" @working="working=$event" @login="emit('login')" @back="menu" />
      <DuelHub v-else :user="user" @working="working=$event" @login="emit('login')" @back="menu" />
    </template>
  </section>
</template>
<style src="../games.css"></style>
<style src="../duel.css"></style>
