
<script setup>
import {
  computed,
  onBeforeUnmount,
  ref,
  watch,
} from 'vue'

import { api } from '../../lib/api.js'
import RecentGames from './games/RecentGames.vue'

const props = defineProps({
  user: {
    type: Object,
    required: true,
  },
  blocked: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits([
  'navigate',
  'open-exploration',
  'open-game',
  'home',
  'play',
])

const activity = ref(null)
const explorations = ref([])

const activityBusy = ref(false)
const explorationsBusy = ref(false)

const activityError = ref('')
const explorationsError = ref('')

let activityController
let explorationsController

let activityVersion = 0
let explorationsVersion = 0

const numberFormat = new Intl.NumberFormat('fr-FR')

const dateFormat = new Intl.DateTimeFormat(
  'fr-FR',
  { dateStyle: 'medium' },
)

function number(value) {
  return value == null
    ? '—'
    : numberFormat.format(value)
}

function date(value) {
  return value
    ? dateFormat.format(new Date(value))
    : '—'
}

const metrics = computed(() => {
  const data = activity.value

  return [
    {
      label: 'Articles distincts consultés',
      value: data?.distinct_articles,
      target: 'statistics',
    },
    {
      label: 'Explorations créées',
      value: data?.explorations,
      target: 'explorations',
    },
    {
      label: 'Parties lancées',
      value: data
        ? data.solo_games + data.duels
        : null,
      target: 'games',
    },
    {
      label: 'Cibles atteintes',
      value: data?.successful_participations,
      target: 'games',
    },
  ]
})

async function loadActivity() {
  activityController?.abort()

  const version = ++activityVersion

  activityController = new AbortController()

  activity.value = null
  activityError.value = ''
  activityBusy.value = true

  try {
    const data = await api(
      '/api/explorations/dashboard/?scope=me',
      {
        signal: activityController.signal,
      },
    )

    if (version === activityVersion) {
      activity.value = data.activity
    }

  } catch (error) {
    if (
      version === activityVersion &&
      error.name !== 'AbortError'
    ) {
      activityError.value = error.message
    }

  } finally {
    if (version === activityVersion) {
      activityBusy.value = false
    }
  }
}

async function loadExplorations() {
  explorationsController?.abort()

  const version = ++explorationsVersion

  explorationsController = new AbortController()

  explorations.value = []
  explorationsError.value = ''
  explorationsBusy.value = true

  try {
    const data = await api(
      '/api/explorations/',
      {
        signal: explorationsController.signal,
      },
    )

    if (version === explorationsVersion) {
      explorations.value = [...data.results]
        .sort(
          (a, b) =>
            new Date(b.created_at) -
            new Date(a.created_at),
        )
        .slice(0, 5)
    }

  } catch (error) {
    if (
      version === explorationsVersion &&
      error.name !== 'AbortError'
    ) {
      explorationsError.value = error.message
    }

  } finally {
    if (version === explorationsVersion) {
      explorationsBusy.value = false
    }
  }
}

function refresh() {
  void loadActivity()
  void loadExplorations()
}

watch(
  () => props.user.id,
  refresh,
  { immediate: true },
)

onBeforeUnmount(() => {
  ++activityVersion
  ++explorationsVersion

  activityController?.abort()
  explorationsController?.abort()
})
</script>

<template>
  <section
    class="account-overview account-standard-page"
    aria-labelledby="account-overview-title"
  >
    <header class="account-page-heading">
      <h1
        id="account-overview-title"
        class="wiki-page-title"
      >
        Vue d’ensemble
      </h1>

      <p class="account-welcome">
        Bienvenue, {{ user.username }}.
      </p>

      <p class="wiki-description">
        Retrouvez vos explorations, vos parties
        et votre activité sur Wikipath.
      </p>
    </header>

    <section
      class="account-section"
      aria-labelledby="account-activity-title"
    >
      <div class="account-section-heading">
        <h2
          id="account-activity-title"
          class="wiki-section-title"
        >
          Votre activité
        </h2>

        <button
          type="button"
          class="wiki-link"
          :disabled="activityBusy || blocked"
          @click="loadActivity"
        >
          Actualiser
        </button>
      </div>

      <p
        v-if="activityBusy"
        class="wiki-muted"
        role="status"
      >
        Chargement des indicateurs…
      </p>

      <div
        v-else-if="activityError"
        class="account-page-error"
        role="alert"
      >
        <p>{{ activityError }}</p>

        <button
          type="button"
          class="wiki-link"
          @click="loadActivity"
        >
          Réessayer
        </button>
      </div>

      <div v-else class="account-metrics">
        <button
          v-for="metric in metrics"
          :key="metric.label"
          type="button"
          class="account-metric"
          :disabled="blocked"
          @click="emit('navigate', metric.target)"
        >
          <span class="account-metric-value">
            {{ number(metric.value) }}
          </span>

          <span class="account-metric-label">
            {{ metric.label }}
          </span>
        </button>
      </div>

      <p
        v-if="activity"
        class="wiki-muted account-metrics-note"
      >
        Seules les consultations enregistrées
        lorsque vous êtes connecté sont comptabilisées.
      </p>
    </section>

    <section
      class="account-section"
      aria-labelledby="account-explorations-title"
    >
      <div class="account-section-heading">
        <h2
          id="account-explorations-title"
          class="wiki-section-title"
        >
          Dernières explorations
        </h2>

        <button
          type="button"
          class="wiki-link"
          :disabled="blocked"
          @click="emit('navigate', 'explorations')"
        >
          Tout afficher
        </button>
      </div>

      <p
        v-if="explorationsBusy"
        class="wiki-muted"
        role="status"
      >
        Chargement des explorations…
      </p>

      <div
        v-else-if="explorationsError"
        class="account-page-error"
        role="alert"
      >
        <p>{{ explorationsError }}</p>

        <button
          type="button"
          class="wiki-link"
          @click="loadExplorations"
        >
          Réessayer
        </button>
      </div>

      <div
        v-else-if="!explorations.length"
        class="account-empty"
      >
        <p class="wiki-muted">
          Vous n’avez pas encore
          d’exploration enregistrée.
        </p>

        <button
          type="button"
          class="wiki-link"
          :disabled="blocked"
          @click="emit('home')"
        >
          Commencer une exploration
        </button>
      </div>

      <ul v-else class="account-recent-list">
        <li
          v-for="item in explorations"
          :key="item.id"
        >
          <button
            type="button"
            :disabled="blocked"
            @click="emit('open-exploration', item)"
          >
            <span class="account-recent-title">
              {{ item.start_page_title }}
            </span>

            <time :datetime="item.created_at">
              {{ date(item.created_at) }}
            </time>

            <span
              class="account-recent-action"
              aria-hidden="true"
            >
              Voir le parcours
            </span>
          </button>
        </li>
      </ul>
    </section>

    <RecentGames
      :key="user.id"
      :blocked="blocked"
      @open="emit('open-game', $event)"
      @all="emit('navigate', 'games')"
      @play="emit('play')"
    />

    <section
      class="account-section"
      aria-labelledby="account-discover-title"
    >
      <h2
        id="account-discover-title"
        class="wiki-section-title"
      >
        Continuer à découvrir
      </h2>

      <div class="account-discover-grid">
        <div class="account-discover-item">
          <h3>Explorer Wikipédia</h3>

          <p>
            Parcourez les articles et découvrez
            les liens qui les relient.
          </p>

          <button
            type="button"
            class="wiki-link"
            :disabled="blocked"
            @click="emit('home')"
          >
            Nouvelle exploration
          </button>
        </div>

        <div class="account-discover-item">
          <h3>Relever un défi</h3>

          <p>
            Atteignez un article cible
            en suivant les liens de Wikipédia.
          </p>

          <button
            type="button"
            class="wiki-link"
            :disabled="blocked"
            @click="emit('play')"
          >
            Accéder aux jeux
          </button>
        </div>
      </div>
    </section>
  </section>
</template>
