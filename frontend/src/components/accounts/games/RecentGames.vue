
<script setup>
import {
  onBeforeUnmount,
  onMounted,
  ref,
} from 'vue'

import { api } from '../../../lib/api.js'

import GameHistoryList from './GameHistoryList.vue'

defineProps({
  blocked: Boolean,
})

const emit = defineEmits([
  'open',
  'all',
  'play',
])

const games = ref([])
const busy = ref(false)
const error = ref('')

let controller
let version = 0

async function load() {
  controller?.abort()

  const currentVersion = ++version

  controller = new AbortController()

  busy.value = true
  error.value = ''

  try {
    const data = await api(
      '/api/games/history/',
      {
        signal: controller.signal,
      },
    )

    if (currentVersion !== version) return

    games.value = data.results.slice(0, 3)

  } catch (err) {
    if (
      currentVersion === version &&
      err.name !== 'AbortError'
    ) {
      error.value = err.message
    }

  } finally {
    if (currentVersion === version) {
      busy.value = false
    }
  }
}

onMounted(load)

onBeforeUnmount(() => {
  ++version
  controller?.abort()
})
</script>

<template>
  <section
    class="account-section"
    aria-labelledby="account-recent-games-title"
  >
    <div class="account-section-heading">
      <h2
        id="account-recent-games-title"
        class="wiki-section-title"
      >
        Dernières parties
      </h2>

      <button
        type="button"
        class="wiki-link"
        :disabled="blocked"
        @click="emit('all')"
      >
        Tout afficher
      </button>
    </div>

    <p
      v-if="busy"
      class="wiki-muted"
      role="status"
    >
      Chargement des parties…
    </p>

    <div
      v-else-if="error"
      class="account-page-error"
      role="alert"
    >
      <p>{{ error }}</p>

      <button
        type="button"
        class="wiki-link"
        @click="load"
      >
        Réessayer
      </button>
    </div>

    <GameHistoryList
      v-else-if="games.length"
      :games="games"
      :blocked="blocked"
      compact
      @open="emit('open', $event)"
    />

    <div v-else class="account-empty">
      <p class="wiki-muted">
        Vous n’avez pas encore
        de partie terminée ou annulée.
      </p>

      <button
        type="button"
        class="wiki-link"
        :disabled="blocked"
        @click="emit('play')"
      >
        Relever un défi
      </button>
    </div>

  </section>
</template>

<style src="../../../account-games.css"></style>
