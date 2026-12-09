
<script setup>
import {
  formatGameDate,
  formatGameDuration,
  formatGameNumber,
  gameResultClass,
  gameRoute,
} from '../../../lib/game-history.js'

defineProps({
  games: {
    type: Array,
    required: true,
  },

  blocked: Boolean,

  compact: Boolean,
})

const emit = defineEmits(['open'])
</script>

<template>
  <ul
    class="game-history-list"
    :class="{ 'is-compact': compact }"
  >
    <li
      v-for="game in games"
      :key="game.id"
    >
      <button
        type="button"
        class="game-history-row"
        :disabled="blocked"
        @click="emit('open', game)"
      >
        <div class="game-history-main">

          <p class="game-history-meta">
            <span>{{ game.mode_label }}</span>

            <span aria-hidden="true">·</span>

            <time :datetime="game.joined_at">
              {{ formatGameDate(game.joined_at) }}
            </time>
          </p>

          <p class="game-history-route">
            {{ gameRoute(game) }}
          </p>

        </div>

        <div class="game-history-result">

          <span
            class="game-result-label"
            :class="gameResultClass(game)"
          >
            {{ game.result_label }}
          </span>

          <span
            v-if="game.elapsed_ms != null"
            class="game-history-time"
          >
            {{ formatGameDuration(game.elapsed_ms) }}
          </span>

          <span
            v-if="!compact"
            class="game-history-moves"
          >
            {{ formatGameNumber(game.move_count) }}

            {{
              game.move_count > 1
                ? 'déplacements'
                : 'déplacement'
            }}
          </span>

        </div>

        <span
          v-if="!compact"
          class="game-history-action"
          aria-hidden="true"
        >
          Voir le détail
        </span>

      </button>
    </li>
  </ul>
</template>
