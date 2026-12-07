<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { api } from '../lib/api.js'
import HomePopularArticles from './HomePopularArticles.vue'
import HomeDailyArticle from './HomeDailyArticle.vue'

const props = defineProps({
  query: { type: String, required: true },
  searchOpen: Boolean,
  suggestions: { type: Array, required: true },
  searching: Boolean,
  searchError: { type: String, default: '' },
  blocked: Boolean,
  pendingVisit: Boolean,
  hasUser: Boolean,
  recentBusy: Boolean,
  recentJourney: { type: Object, default: null },
  recentError: { type: String, default: '' },
  historyError: { type: String, default: '' },
  date: { type: Function, required: true },
})

const emit = defineEmits([
  'update:query', 'open-search', 'close-search', 'start',
  'show-games', 'show-statistics', 'resume', 'retry-recent',
])

const query = computed({
  get: () => props.query,
  set: value => emit('update:query', value),
})

const homeSearch = ref(null)

function containsSearch(target) {
  return homeSearch.value?.contains(target) ?? false
}

defineExpose({ containsSearch })

const starters = [
  { title: 'Histoire' },
  { title: 'Géographie' },
  { title: 'Physique' },
  { title: 'Philosophie' },
  { title: 'Mathématiques' },
  { title: 'Informatique' },
  { title: 'Littérature' },
  { title: 'Astronomie' },
  { title: 'Biologie' },
  { title: 'Économie' },
  { title: 'Art' },
  { title: 'Politique' },
]

const randomBusy = ref(false)
const randomError = ref('')
let randomController

async function openRandomArticle() {
  if (randomBusy.value || props.blocked || props.pendingVisit) return
  const controller = new AbortController()
  randomController = controller
  randomBusy.value = true
  randomError.value = ''
  try {
    const article = await api('/api/articles/random/', { signal: controller.signal, cache: 'no-store' })
    if (!controller.signal.aborted && !props.blocked && !props.pendingVisit) {
      emit('start', article)
    }
  } catch (error) {
    if (!controller.signal.aborted) randomError.value = 'Impossible de sélectionner un article. Réessayez.'
  } finally {
    if (randomController === controller) {
      randomBusy.value = false
      randomController = null
    }
  }
}

onBeforeUnmount(() => randomController?.abort())
</script>

<template>
  <section class="home-content" aria-labelledby="home-title">
    <h1 id="home-title">Bienvenue sur Wikipath</h1>
    <p class="home-intro">Explorez les articles de Wikipédia en suivant les liens qui les relient.</p>
    <div ref="homeSearch" class="search home-search" @focusin="emit('open-search')" @keydown.esc.prevent="emit('close-search')">
      <label class="sr-only" for="home-search">Rechercher un article Wikipédia</label>
      <div class="search-field"><svg class="home-search-icon" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><circle cx="10" cy="10" r="7" /><path d="m15 15 6 6" /></svg><input id="home-search" @click="emit('open-search')" v-model="query" type="search" autocomplete="off" placeholder="Rechercher un article Wikipédia…" /></div>
      <div v-if="searchOpen && query.trim().length >= 3" class="suggestions">
        <p v-if="searching" role="status">Recherche…</p><p v-else-if="searchError" role="alert">{{ searchError }}</p>
        <template v-else><button v-for="item in suggestions" :key="item.page_id" :disabled="blocked || !!pendingVisit" @click="emit('start', item)">{{ item.title }}</button><p v-if="!suggestions.length">Aucune page trouvée.</p></template>
      </div>
    </div>
    <nav class="home-navigation" aria-label="Navigation principale">
      <button type="button" :disabled="blocked || !!pendingVisit || randomBusy" @click="openRandomArticle">{{ randomBusy ? 'Recherche…' : 'Un article au hasard' }}</button>
      <button type="button" :disabled="blocked || !!pendingVisit" @click="emit('show-games')">Jouer</button>
      <button type="button" :disabled="blocked || !!pendingVisit" @click="emit('show-statistics')">Articles les plus visités</button>
    </nav>
    <p v-if="randomError" class="home-resume-error" role="alert">{{ randomError }}</p>
    <section v-if="hasUser && (recentBusy || recentJourney || recentError)" class="home-resume" aria-labelledby="resume-title">
      <h2 id="resume-title">Reprendre votre exploration</h2>
      <p v-if="recentBusy" class="muted" role="status">Chargement du dernier parcours…</p>
      <button v-else-if="recentJourney" class="home-resume-card" :disabled="blocked" @click="emit('resume', recentJourney)">
        <span class="home-resume-text"><strong>{{ recentJourney.last_visit.page_title }}</strong><span>Depuis {{ recentJourney.start_page_title }}</span><time :datetime="recentJourney.updated_at">{{ date(recentJourney.updated_at) }}</time></span>
        <span class="home-resume-action">Reprendre</span>
      </button>
      <p v-else-if="recentError" role="alert">{{ recentError }} <button @click="emit('retry-recent')">Réessayer</button></p>
    </section>
    <p v-if="historyError" class="home-resume-error" role="alert">{{ historyError }}</p>
    <HomeDailyArticle
      :disabled="blocked || pendingVisit"
      @start="emit('start', $event)"
    />
    <div class="home-discovery">
      <section class="starting-points" aria-labelledby="starters-title">
        <h2 id="starters-title">Explorer par domaine</h2>
        <p class="home-section-description">Choisissez un domaine pour commencer une exploration.</p>
        <div class="starter-links">
          <button v-for="item in starters" :key="item.title" :disabled="blocked || !!pendingVisit" @click="emit('start', item)">{{ item.title }}</button>
        </div>
      </section>
      <HomePopularArticles
        :disabled="blocked || pendingVisit"
        @start="emit('start', $event)"
        @show-statistics="emit('show-statistics')"
      />
    </div>
    <section class="home-about" aria-labelledby="about-title">
      <h2 id="about-title">À propos de Wikipath</h2>
      <p>Wikipath est un projet indépendant qui permet de parcourir Wikipédia à travers un graphe interactif. Vous pouvez lire les articles, visualiser leurs connexions et suivre vos propres parcours.</p>
      <a href="https://github.com/estebanGarnil/wikipath">Code source</a>
    </section>
    <footer class="home-legal-links" aria-label="Informations légales"><a href="/#/mentions-legales">Mentions légales</a><a href="/#/conditions-utilisation">Conditions d’utilisation</a><a href="/#/confidentialite">Confidentialité</a></footer>
  </section>
</template>
