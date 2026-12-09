
<script setup>
import {
  onBeforeUnmount,
  ref,
  watch,
} from 'vue'

import { api } from '../../lib/api.js'

import {
  formatGameNumber,
  historyPaginationPath,
} from '../../lib/game-history.js'

import GameHistoryList from './games/GameHistoryList.vue'
import GameHistoryDetail from './games/GameHistoryDetail.vue'

const props = defineProps({
  blocked: Boolean,
  initialGameId: {
    type: String,
    default: null,
  },
})

const emit = defineEmits(['play'])

const games = ref([])
const summary = ref(null)

const mode = ref('all')

const selectedGameId = ref(
  props.initialGameId,
)

const nextPage = ref(null)

const busy = ref(false)
const error = ref('')

let controller
let version = 0

const filters = [
  { id: 'all', label: 'Toutes' },
  { id: 'solo', label: 'Solo' },
  { id: 'duel', label: 'Duels' },
]

async function load(reset = true) {
  if (!reset && (busy.value || !nextPage.value)) {
    return
  }

  if (reset) {
    controller?.abort()

    ++version

    controller = new AbortController()

    games.value = []
    summary.value = null

    nextPage.value = (
      `/api/games/history/?mode=${mode.value}`
    )
  }

  const currentVersion = version

  busy.value = true
  error.value = ''

  try {
    const data = await api(
      nextPage.value,
      {
        signal: controller.signal,
      },
    )

    if (currentVersion !== version) return

    games.value.push(...data.results)

    summary.value = data.summary

    nextPage.value = historyPaginationPath(
      data.next,
    )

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

function openGame(game) {
  if (props.blocked) return

  selectedGameId.value = game.id
}

function closeGame() {
  selectedGameId.value = null
}

watch(
  () => props.initialGameId,
  value => {
    selectedGameId.value = value
  },
)

watch(
  mode,
  () => load(true),
  { immediate: true },
)

onBeforeUnmount(() => {
  ++version
  controller?.abort()
})
</script>

<template>
  <section class="account-standard-page account-games">

    <GameHistoryDetail
      v-if="selectedGameId"
      :game-id="selectedGameId"
      :blocked="blocked"
      @back="closeGame"
    />

    <template v-else>

      <header class="account-page-heading">
        <h1 class="wiki-page-title">
          Mes parties
        </h1>

        <p class="wiki-description">
          Retrouvez les défis auxquels
          vous avez participé et consultez
          vos parcours enregistrés.
        </p>
      </header>

      <dl
        v-if="summary"
        class="game-history-metrics"
      >
        <div>
          <dt>Parties lancées</dt>

          <dd>
            {{ formatGameNumber(summary.games_played) }}
          </dd>
        </div>

        <div>
          <dt>Cibles atteintes</dt>

          <dd>
            {{
              formatGameNumber(
                summary.successful_participations,
              )
            }}
          </dd>
        </div>

        <div>
          <dt>Duels gagnés</dt>

          <dd>
            {{ formatGameNumber(summary.duels_won) }}
          </dd>
        </div>
      </dl>

      <div class="game-history-toolbar">

        <nav
          class="game-history-filters"
          aria-label="Filtrer les parties"
        >
          <button
            v-for="filter in filters"
            :key="filter.id"
            type="button"
            :aria-pressed="mode === filter.id"
            :disabled="blocked"
            @click="mode = filter.id"
          >
            {{ filter.label }}
          </button>
        </nav>

        <button
          type="button"
          class="wiki-link"
          :disabled="busy || blocked"
          @click="load(true)"
        >
          Actualiser
        </button>

      </div>

      <p
        v-if="busy && !games.length"
        class="wiki-muted"
        role="status"
      >
        Chargement des parties…
      </p>

      <div
        v-if="error"
        class="account-page-error"
        role="alert"
      >
        <p>{{ error }}</p>

        <button
          type="button"
          class="wiki-link"
          @click="load(!games.length)"
        >
          Réessayer
        </button>
      </div>

      <GameHistoryList
        v-if="games.length"
        :games="games"
        :blocked="blocked"
        @open="openGame"
      />

      <div
        v-else-if="!busy && !error"
        class="account-empty"
      >
        <p class="wiki-muted">
          Aucune partie terminée ou annulée
          ne correspond à ce filtre.
        </p>

        <button
          type="button"
          class="wiki-button wiki-button--primary"
          :disabled="blocked"
          @click="emit('play')"
        >
          Accéder aux jeux
        </button>
      </div>

      <button
        v-if="nextPage && games.length"
        type="button"
        class="wiki-button game-history-more"
        :disabled="busy || blocked"
        @click="load(false)"
      >
        {{
          busy
            ? 'Chargement…'
            : 'Afficher les parties suivantes'
        }}
      </button>

      <p
        v-if="games.length"
        class="wiki-muted game-history-note"
      >
        L’historique présente les parties terminées
        ou annulées. Les victoires par forfait
        sont incluses dans les duels gagnés.
      </p>

    </template>
  </section>
</template>

<style src="../../account-games.css"></style>
