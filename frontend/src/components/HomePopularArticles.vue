<script setup>
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { api } from '../lib/api.js'

const props = defineProps({ disabled: Boolean })
const emit = defineEmits(['start', 'show-statistics'])
const articles = ref([])
const loading = ref(true)
const error = ref(false)
let controller

async function load() {
  controller?.abort()
  const request = new AbortController()
  controller = request
  loading.value = true
  error.value = false
  try {
    const result = await api('/api/explorations/page-statistics/?scope=all', {
      signal: request.signal,
    })
    if (!request.signal.aborted) articles.value = result.results.slice(0, 5)
  } catch (err) {
    if (!request.signal.aborted) error.value = true
  } finally {
    if (!request.signal.aborted) loading.value = false
  }
}

onMounted(load)
onBeforeUnmount(() => controller?.abort())
</script>

<template>
  <section class="home-popular" aria-labelledby="popular-title">
    <h2 id="popular-title">Articles populaires</h2>
    <p class="home-section-description">Les articles les plus consultés par les utilisateurs connectés de Wikipath.</p>
    <p v-if="loading" class="muted" role="status">Chargement…</p>
    <div v-else-if="error" role="alert">
      <p class="muted">Impossible de charger les articles populaires.</p>
      <button type="button" @click="load">Réessayer</button>
    </div>
    <p v-else-if="!articles.length" class="muted">Aucune visite enregistrée pour le moment.</p>
    <ul v-else class="home-popular-list">
      <li v-for="article in articles" :key="article.page_id">
        <button type="button" :disabled="props.disabled" @click="emit('start', article)">{{ article.title }}</button>
        <span class="home-popular-count">{{ article.total_visits.toLocaleString('fr-FR') }} {{ article.total_visits === 1 ? 'visite' : 'visites' }}</span>
      </li>
    </ul>
    <button type="button" :disabled="props.disabled" @click="emit('show-statistics')">Consulter le classement complet</button>
  </section>
</template>
