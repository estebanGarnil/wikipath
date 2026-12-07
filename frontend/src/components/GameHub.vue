
<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import SoloGameHub from './SoloGameHub.vue'
import DuelHub from './DuelHub.vue'
import { api } from '../lib/api.js'
import { findResumableGame } from '../lib/gameResume.js'

const props = defineProps({ user: Object })
const emit = defineEmits(['login', 'back'])

const mode = ref(null)
const working = ref(false)
const checking = ref(false)
const saved = ref({})

let generation = 0

async function menu() {
  if (working.value) return

  mode.value = null
  checking.value = true

  const version = ++generation

  try {
    const entries = await Promise.all(
      ['solo', 'duel'].map(async name => [
        name,
        await findResumableGame(
          name,
          props.user?.id,
          sessionStorage,
          api
        )
      ])
    )

    if (version === generation) {
      saved.value = Object.fromEntries(entries)
    }
  } finally {
    if (version === generation) {
      checking.value = false
    }
  }
}

function choose(value) {
  if (!checking.value) {
    mode.value = value
  }
}

onMounted(menu)

onBeforeUnmount(() => {
  ++generation
})
</script>

<template>
  <section class="games-shell">

    <main
      v-if="!mode"
      class="wiki-games-menu"
      aria-labelledby="games-title"
    >
      <nav class="wiki-games-navigation">
        <button
          class="wiki-link"
          @click="emit('back')"
        >
          Retour à l’accueil
        </button>
      </nav>

      <header class="wiki-games-heading">
        <h1
          id="games-title"
          class="wiki-page-title"
        >
          Jouer sur Wikipath
        </h1>

        <p class="wiki-description">
          Reliez deux articles de Wikipédia en naviguant
          uniquement à travers les liens de l’encyclopédie.
          Trouvez votre chemin et atteignez votre destination.
        </p>
      </header>

      <p
        v-if="checking"
        class="wiki-muted"
        role="status"
      >
        Vérification des parties en cours…
      </p>

      <div class="wiki-games-grid">

        <!-- Solo -->

        <article class="wiki-game-mode">

          <div class="wiki-game-illustration">
            <svg
              viewBox="0 0 320 160"
              aria-hidden="true"
              focusable="false"
            >
              <g class="game-diagram-secondary">
                <path d="M32 80 L100 30 L220 32 L288 80" />
                <path d="M32 80 L100 130 L220 120 L288 80" />
                <path d="M100 30 L100 130" />
                <path d="M160 75 L220 32" />
              </g>

              <path
                class="game-diagram-primary"
                d="M32 80 L100 30 L160 75 L220 120 L288 80"
              />

              <g class="game-diagram-node">
                <circle cx="100" cy="130" r="7" />
                <circle cx="220" cy="32" r="7" />
              </g>

              <g class="game-diagram-active-node">
                <circle cx="100" cy="30" r="8" />
                <circle cx="160" cy="75" r="8" />
                <circle cx="220" cy="120" r="8" />
              </g>

              <circle
                class="game-diagram-start"
                cx="32"
                cy="80"
                r="11"
              />

              <circle
                class="game-diagram-target"
                cx="288"
                cy="80"
                r="11"
              />

              <g class="game-diagram-label">
                <text x="32" y="106">Départ</text>
                <text x="288" y="106">Cible</text>
              </g>
            </svg>
          </div>

          <h2 class="wiki-section-title">
            Contre-la-montre
          </h2>

          <p class="wiki-game-meta">
            1 joueur · 5 minutes
          </p>

          <p class="wiki-description wiki-game-description">
            Atteignez l’article cible avant la fin du temps
            imparti. Explorez les différentes connexions,
            optimisez votre parcours et améliorez votre record.
          </p>

          <p
            v-if="saved.solo"
            class="wiki-game-resume"
          >
            {{ saved.solo.title ||
              'Une tentative reste à synchroniser.' }}
          </p>

          <button
            class="wiki-link wiki-game-action"
            :disabled="checking"
            @click="choose('solo')"
          >
            {{ saved.solo ? 'Reprendre la partie' : 'Choisir un défi' }}
          </button>

        </article>

        <!-- Duel -->

        <article class="wiki-game-mode">

          <div class="wiki-game-illustration">
            <svg
              viewBox="0 0 320 160"
              aria-hidden="true"
              focusable="false"
            >
              <g class="game-diagram-secondary">
                <path d="M105 35 L130 120" />
                <path d="M205 40 L225 110" />
                <path d="M105 35 L225 110" />
              </g>

              <path
                class="game-diagram-primary"
                d="M32 80 L105 35 L205 40 L288 80"
              />

              <path
                class="game-diagram-opponent"
                d="M32 80 L130 120 L225 110 L288 80"
              />

              <g class="game-diagram-active-node">
                <circle cx="105" cy="35" r="8" />
                <circle cx="205" cy="40" r="8" />
              </g>

              <g class="game-diagram-opponent-node">
                <circle cx="130" cy="120" r="8" />
                <circle cx="225" cy="110" r="8" />
              </g>

              <circle
                class="game-diagram-start"
                cx="32"
                cy="80"
                r="11"
              />

              <circle
                class="game-diagram-target"
                cx="288"
                cy="80"
                r="11"
              />

              <g class="game-diagram-label">
                <text x="32" y="106">Départ</text>
                <text x="288" y="106">Cible</text>
              </g>

              <text
                class="game-diagram-player-one"
                x="160"
                y="17"
              >
                Joueur 1
              </text>

              <text
                class="game-diagram-player-two"
                x="160"
                y="151"
              >
                Joueur 2
              </text>
            </svg>
          </div>

          <h2 class="wiki-section-title">
            Duel
          </h2>

          <p class="wiki-game-meta">
            2 joueurs · En direct
          </p>

          <p class="wiki-description wiki-game-description">
            Affrontez un autre joueur sur un parcours commun.
            Vous disposez du même point de départ et du même
            objectif. Le premier à atteindre la cible gagne.
          </p>

          <p
            v-if="saved.duel"
            class="wiki-game-resume"
          >
            {{ saved.duel.title ||
              'Un salon reste à synchroniser.' }}
          </p>

          <button
            class="wiki-link wiki-game-action"
            :disabled="checking"
            @click="choose('duel')"
          >
            {{ saved.duel
              ? 'Reprendre le duel'
              : 'Créer ou rejoindre un salon' }}
          </button>

        </article>

      </div>

      <!-- Rules -->

      <section
        class="wiki-game-rules"
        aria-labelledby="game-rules-title"
      >
        <h2
          id="game-rules-title"
          class="wiki-section-title"
        >
          Règles du jeu
        </h2>

        <p class="wiki-description">
          Chaque partie commence sur un article de Wikipédia.
          Votre objectif est de rejoindre un autre article en
          suivant les liens disponibles.
        </p>

        <ol>
          <li>
            Prenez connaissance de votre article de départ
            et de votre destination.
          </li>
          <li>
            Utilisez le graphe ou le contenu des articles
            pour découvrir les connexions disponibles.
          </li>
          <li>
            Naviguez de lien en lien jusqu’à l’article cible.
          </li>
        </ol>

        <p class="wiki-muted">
          Un compte est nécessaire pour participer aux parties
          et enregistrer vos résultats.
        </p>

        <button
          v-if="!user"
          class="wiki-link"
          @click="emit('login')"
        >
          Se connecter
        </button>
      </section>

    </main>

    <!-- Existing game interfaces -->

    <template v-else>
      <nav
        class="games-mode-bar"
        aria-label="Navigation des jeux"
      >
        <button
          class="wiki-link"
          :disabled="working"
          @click="menu"
        >
          Modes de jeu
        </button>

        <span>
          {{ mode === 'solo' ? 'Contre-la-montre' : 'Duel' }}
        </span>
      </nav>

      <SoloGameHub
        v-if="mode === 'solo'"
        :user="user"
        @working="working = $event"
        @login="emit('login')"
        @back="menu"
      />

      <DuelHub
        v-else
        :user="user"
        @working="working = $event"
        @login="emit('login')"
        @back="menu"
      />
    </template>

  </section>
</template>

<style src="../games.css"></style>
<style src="../duel.css"></style>
<style src="../game-hub.css"></style>
