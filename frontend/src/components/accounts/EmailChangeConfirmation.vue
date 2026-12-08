
<script setup>
import { ref } from 'vue'

import { api } from '../../lib/api.js'

const props = defineProps({
  token: {
    type: String,
    required: true,
  },
  user: {
    type: Object,
    default: null,
  },
  sessionReady: Boolean,
})

const emit = defineEmits(['login'])

const password = ref('')
const busy = ref(false)
const error = ref('')
const completed = ref(false)

async function confirm() {
  if (busy.value || !props.token || !props.user) {
    return
  }

  busy.value = true
  error.value = ''

  try {
    await api(
      '/api/auth/settings/email/confirm/',
      {
        method: 'POST',
        body: {
          token: props.token,
          current_password: password.value,
        },
      },
    )

    completed.value = true
    password.value = ''

    window.history.replaceState(
      null,
      '',
      '/#/confirmation-adresse-email',
    )

  } catch (err) {
    error.value = err.message

  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="email-change-page">

    <header class="email-change-header">
      <a href="/">Wikipath</a>
    </header>

    <section class="email-change-content">

      <h1 class="wiki-page-title">
        {{
          completed
            ? 'Adresse e-mail modifiée'
            : 'Confirmer votre nouvelle adresse'
        }}
      </h1>

      <template v-if="completed">
        <p role="status">
          Votre nouvelle adresse e-mail est désormais
          associée à votre compte Wikipath.
        </p>

        <a href="/" class="wiki-link">
          Revenir à Wikipath
        </a>
      </template>

      <p v-else-if="!token" role="alert">
        Ce lien est incomplet ou a déjà été utilisé.
      </p>

      <p v-else-if="!sessionReady" role="status">
        Vérification de votre session…
      </p>

      <template v-else-if="!user">
        <p class="wiki-description">
          Connectez-vous d’abord à votre compte
          avec votre pseudonyme ou votre adresse
          e-mail actuelle.
        </p>

        <button
          type="button"
          class="wiki-button wiki-button--primary"
          @click="emit('login')"
        >
          Se connecter
        </button>
      </template>

      <template v-else>
        <p class="wiki-description">
          Vous êtes connecté en tant que
          <strong>{{ user.username }}</strong>.
        </p>

        <p class="wiki-description">
          Confirmez votre mot de passe pour
          associer définitivement votre nouvelle
          adresse e-mail à ce compte.
        </p>

        <form @submit.prevent="confirm">
          <label for="email-change-password">
            Mot de passe actuel
          </label>

          <input
            id="email-change-password"
            v-model="password"
            type="password"
            autocomplete="current-password"
            maxlength="128"
            :disabled="busy"
            required
          />

          <p
            v-if="error"
            class="account-page-error"
            role="alert"
          >
            {{ error }}
          </p>

          <button
            type="submit"
            class="wiki-button wiki-button--primary"
            :disabled="busy"
          >
            {{
              busy
                ? 'Confirmation…'
                : 'Confirmer mon adresse'
            }}
          </button>
        </form>
      </template>

      <footer v-if="!completed">
        <a href="/" class="wiki-link">
          Revenir à l’accueil
        </a>
      </footer>

    </section>
  </main>
</template>

<style src="../../account-settings.css"></style>
