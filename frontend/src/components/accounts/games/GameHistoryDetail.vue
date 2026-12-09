
<script setup>
import {
  onBeforeUnmount,
  ref,
  watch,
} from 'vue'

import { api } from '../../../lib/api.js'

import {
  formatGameDate,
  formatGameDuration,
  formatGameNumber,
  gameResultClass,
  gameRoute,
  historyPaginationPath,
} from '../../../lib/game-history.js'

const props = defineProps({
  gameId: {
    type: String,
    required: true,
  },

  blocked: Boolean,
})

const emit = defineEmits(['back'])

const game = ref(null)
const moves = ref([])

const nextPage = ref(null)

const busy = ref(false)
const movesBusy = ref(false)

const error = ref('')
const movesError = ref('')

let controller
let version = 0

async function load() {
  controller?.abort()

  const currentVersion = ++version

  controller = new AbortController()

  game.value = null
  moves.value = []
  nextPage.value = null

  error.value = ''
  movesError.value = ''

  busy.value = true
  movesBusy.value = false

  try {
    const data = await api(
      `/api/games/history/${props.gameId}/`,
      {
        signal: controller.signal,
      },
    )

    if (version !== currentVersion) return

    game.value = data

    if (data.start_page_title) {
      nextPage.value = (
        `/api/games/history/${props.gameId}/moves/`
      )

      await loadMoreMoves()
    }

  } catch (err) {
    if (
      version === currentVersion &&
      err.name !== 'AbortError'
    ) {
      error.value = err.message
    }

  } finally {
    if (version === currentVersion) {
      busy.value = false
    }
  }
}

async function loadMoreMoves() {
  if (movesBusy.value || !nextPage.value) return

  const currentVersion = version

  movesBusy.value = true
  movesError.value = ''

  try {
    const data = await api(
      nextPage.value,
      {
        signal: controller.signal,
      },
    )

    if (currentVersion !== version) return

    moves.value.push(...data.results)

    nextPage.value = historyPaginationPath(
      data.next,
    )

  } catch (err) {
    if (
      currentVersion === version &&
      err.name !== 'AbortError'
    ) {
      movesError.value = err.message
    }

  } finally {
    if (currentVersion === version) {
      movesBusy.value = false
    }
  }
}

watch(
  () => props.gameId,
  load,
  { immediate: true },
)

onBeforeUnmount(() => {
  ++version
  controller?.abort()
})
</script>

<template>
  <div class="game-history-detail">

    <button
      type="button"
      class="wiki-link"
      :disabled="blocked"
      @click="emit('back')"
    >
      ← Toutes mes parties
    </button>

    <p
      v-if="busy"
      class="wiki-muted"
      role="status"
    >
      Chargement de la partie…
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

    <template v-else-if="game">

      <header class="account-page-heading game-detail-heading">
        <h1 class="wiki-page-title">
          {{ gameRoute(game) }}
        </h1>

        <p class="wiki-muted">
          {{ game.mode_label }}
          ·
          {{ formatGameDate(game.joined_at) }}
        </p>

        <p
          class="game-detail-result"
          :class="gameResultClass(game)"
        >
          {{ game.result_label }}
        </p>

        <p
          v-if="game.mode === 'duel'"
          class="wiki-description"
        >
          Adversaire :
          {{
            game.opponent?.username
              || 'Indisponible'
          }}
        </p>
      </header>

      <dl class="game-history-metrics">

        <div>
          <dt>Temps réalisé</dt>

          <dd>
            {{ formatGameDuration(game.elapsed_ms) }}
          </dd>
        </div>

        <div>
          <dt>Déplacements</dt>

          <dd>
            {{ formatGameNumber(game.move_count) }}
          </dd>
        </div>

        <div>
          <dt>Temps limite</dt>

          <dd>
            {{
              game.time_limit_seconds == null
                ? '—'
                : `${game.time_limit_seconds} s`
            }}
          </dd>
        </div>

      </dl>

      <p
        v-if="game.elapsed_ms == null"
        class="wiki-muted"
      >
        Aucun temps de réussite n’a été
        enregistré pour cette partie.
      </p>

      <section
        v-if="game.start_page_title"
        class="account-section"
      >
        <h2 class="wiki-section-title">
          Historique du parcours
        </h2>

        <p class="wiki-muted">
          Les étapes sont affichées dans l’ordre
          des actions effectuées pendant la partie.
          Les retours en arrière ne sont pas
          comptabilisés comme de nouveaux déplacements.
        </p>

        <ol class="game-move-list">

          <li class="game-move">
            <span class="game-move-position">0</span>

            <div class="game-move-content">
              <span class="game-move-title">
                {{ game.start_page_title }}
              </span>

              <span class="game-move-description">
                Article de départ
              </span>
            </div>
          </li>

          <li
            v-for="move in moves"
            :key="move.position"
            class="game-move"
          >
            <span class="game-move-position">
              {{ move.position }}
            </span>

            <div class="game-move-content">

              <span class="game-move-title">
                {{ move.target_page_title }}
              </span>

              <span
                v-if="move.kind === 'back'"
                class="game-move-description"
              >
                Retour à l’étape
                {{ move.back_to_position }}
              </span>

              <span
                v-else
                class="game-move-description"
              >
                Lien suivi
              </span>

            </div>
          </li>

        </ol>

        <p
          v-if="movesError"
          class="account-page-error"
          role="alert"
        >
          {{ movesError }}
        </p>

        <button
          v-if="nextPage"
          type="button"
          class="wiki-button game-history-more"
          :disabled="movesBusy || blocked"
          @click="loadMoreMoves"
        >
          {{
            movesBusy
              ? 'Chargement…'
              : movesError
                ? 'Réessayer'
                : 'Afficher les étapes suivantes'
          }}
        </button>

        <p
          v-if="game.current_page_title"
          class="wiki-muted"
        >
          Dernier article atteint :
          {{ game.current_page_title }}
        </p>
      </section>

      <p v-else class="wiki-muted">
        Aucun parcours n’est disponible
        pour cette partie.
      </p>

    </template>
  </div>
</template>
