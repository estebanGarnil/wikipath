<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import JourneyTree from './JourneyTree.vue'

const props = defineProps({
  journeys: { type: Array, required: true },
  detail: { type: Object, default: null },
  visits: { type: Array, required: true },
  hasMoreJourneys: Boolean,
  hasMoreVisits: Boolean,
  busy: Boolean,
  blocked: Boolean,
  error: { type: String, default: '' },
  hasSelection: Boolean,
  embedded: Boolean,
})
const emit = defineEmits(['back', 'list', 'open', 'more-journeys', 'more-visits', 'resume'])
const scroll = ref(null)
const heading = ref(null)
const dayFormat = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'long' })
const timeFormat = new Intl.DateTimeFormat('fr-FR', { hour: '2-digit', minute: '2-digit' })
const fullFormat = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'long', timeStyle: 'short' })
const groups = computed(() => {
  const days = new Map()
  // Preserve all distinct explorations, even when their starting title is identical.
  const unique = new Map(props.journeys.map(item => [item.id, item]))
  const sorted = [...unique.values()].sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
  for (const item of sorted) {
    const day = dayFormat.format(new Date(item.created_at))
    if (!days.has(day)) days.set(day, [])
    days.get(day).push(item)
  }
  return [...days].map(([day, items]) => ({ day, items }))
})
const time = value => timeFormat.format(new Date(value))
const date = value => fullFormat.format(new Date(value))
watch(() => props.detail?.id, async () => {
  await nextTick()
  scroll.value?.scrollTo(0, 0)
  heading.value?.focus({ preventScroll: true })
})
</script>

<template>
  <section ref="scroll" class="wiki-history-scroll" aria-labelledby="wiki-history-title">
    <div class="wiki-history-content">
      <nav class="wiki-history-navigation" aria-label="Navigation de l’historique">
        <button v-if="!embedded" class="wiki-link" type="button" :disabled="blocked" @click="emit('back')">
          {{ hasSelection ? 'Retour à l’exploration' : 'Retour à l’accueil' }}
        </button>
        <button v-if="detail" class="wiki-link" type="button" :disabled="blocked || busy" @click="emit('list')">Toutes les explorations</button>
      </nav>

      <h1 id="wiki-history-title" ref="heading" tabindex="-1" class="wiki-page-title">{{ detail ? detail.start_page_title : (embedded ? 'Mes explorations' : 'Historique des explorations') }}</h1>
      <div v-if="error" class="wiki-history-error" role="alert">
        <p>{{ error }}</p>
        <button class="wiki-link" type="button" :disabled="busy || blocked" @click="emit('list')">Recharger l’historique</button>
      </div>

      <template v-if="detail">
        <p class="wiki-muted">Exploration commencée le {{ date(detail.created_at) }}</p>
        <section v-if="detail.last_visit" class="wiki-history-resume">
          <h2 class="wiki-section-title">Reprendre l’exploration</h2>
          <p class="wiki-muted">Dernier article consulté</p>
          <p class="wiki-history-last">{{ detail.last_visit.page_title }}</p>
          <button type="button" class="wiki-button wiki-button--primary" :disabled="blocked || busy" @click="emit('resume', null)">Reprendre l’exploration</button>
        </section>
        <section class="wiki-history-tree">
          <h2 class="wiki-section-title">Parcours enregistré</h2>
          <p class="wiki-description">Sélectionnez un article dans l’arbre pour reprendre cette branche de votre exploration.</p>
          <JourneyTree :visits="visits" :current-id="detail.last_visit?.id" :disabled="blocked || busy" @select="emit('resume', $event)" />
          <button v-if="hasMoreVisits" type="button" class="wiki-link" :disabled="busy || blocked" @click="emit('more-visits')">Afficher la suite du parcours</button>
        </section>
      </template>
      <template v-else>
        <p class="wiki-description wiki-history-intro">Retrouvez vos parcours enregistrés et reprenez votre exploration de Wikipédia.</p>
        <p v-if="!busy && !groups.length && !error" class="wiki-muted">Aucune exploration enregistrée. Lancez une recherche pour commencer.</p>
        <section v-for="group in groups" :key="group.day" class="wiki-history-day">
          <h2>{{ group.day }}</h2>
          <ul class="wiki-history-list">
            <li v-for="item in group.items" :key="item.id">
              <button type="button" :disabled="busy || blocked" :aria-label="`Voir le parcours ${item.start_page_title}, ${date(item.created_at)}`" @click="emit('open', item)">
                <time :datetime="item.created_at">{{ time(item.created_at) }}</time>
                <span class="wiki-history-article">{{ item.start_page_title }}</span>
                <span class="wiki-history-action" aria-hidden="true">Voir le parcours</span>
              </button>
            </li>
          </ul>
        </section>
        <button v-if="hasMoreJourneys" type="button" class="wiki-link wiki-history-more" :disabled="busy || blocked" @click="emit('more-journeys')">Afficher les explorations suivantes</button>
      </template>
      <p v-if="busy" class="wiki-muted" role="status">Chargement…</p>
    </div>
  </section>
</template>

<style src="../history-page.css"></style>
