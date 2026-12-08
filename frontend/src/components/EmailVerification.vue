
<script setup>
import { ref } from 'vue'
import { api } from '../lib/api.js'

const props = defineProps({
  token: {
    type: String,
    required: true,
  },
})

const password = ref('')
const busy = ref(false)
const error = ref('')
const verified = ref(false)

async function verify() {
  if (busy.value || verified.value) return

  busy.value = true
  error.value = ''

  try {
    await api('/api/auth/verify-email/', {
      method: 'POST',
      body: {
        token: props.token,
        password: password.value,
      },
    })

    verified.value = true
    password.value = ''

    window.history.replaceState(
      null,
      '',
      '/#/verification-email',
    )
  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="verification-page">
    <header class="verification-header">
      <a href="/">Wikipath</a>
    </header>

    <section class="verification-content">
      <h1 class="wiki-page-title">
        {{ verified
          ? 'Adresse e-mail confirmée'
          : 'Confirmer votre adresse e-mail' }}
      </h1>

      <template v-if="verified">
        <p role="status">
          Votre compte est désormais actif.
          Vous pouvez vous connecter à Wikipath.
        </p>

        <a href="/" class="wiki-link">
          Revenir à l’accueil
        </a>
      </template>

      <template v-else-if="token">
        <p class="wiki-description">
          Confirmez le mot de passe choisi lors de votre
          inscription afin d'activer votre compte.
        </p>

        <form @submit.prevent="verify">
          <label for="verification-password">
            Mot de passe
          </label>

          <input
            id="verification-password"
            v-model="password"
            class="wiki-input"
            type="password"
            autocomplete="current-password"
            maxlength="128"
            :disabled="busy"
            required
          />

          <p v-if="error" class="verification-error" role="alert">
            {{ error }}
          </p>

          <button
            class="wiki-button wiki-button--primary"
            type="submit"
            :disabled="busy"
          >
            {{ busy ? 'Vérification…' : 'Activer mon compte' }}
          </button>
        </form>
      </template>

      <p v-else role="alert">
        Ce lien de vérification est incomplet.
        Demandez un nouveau lien depuis Wikipath.
      </p>

      <div v-if="!verified" class="verification-footer">
        <a href="/" class="wiki-link">
          Revenir à l’accueil
        </a>
      </div>
    </section>
  </main>
</template>

<style scoped>
.verification-page {
  min-height: 100dvh;
  overflow-y: auto;
  background: #fff;
  color: #202122;
}

.verification-header {
  padding: 18px 24px;
  border-bottom: 1px solid #c8ccd1;
}

.verification-header a {
  font: 30px Georgia, serif;
  color: #202122;
  text-decoration: none;
}

.verification-content {
  box-sizing: border-box;
  width: 100%;
  max-width: 640px;
  margin: 56px auto;
  padding: 0 24px;
}

.verification-content h1 {
  margin-bottom: 24px;
}

.verification-content p {
  line-height: 1.6;
}

.verification-content form {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  margin-top: 24px;
}

.verification-content input {
  box-sizing: border-box;
  width: 100%;
  max-width: 360px;
}

.verification-error {
  color: #b32424;
  font-size: 14px;
}

.verification-footer {
  margin-top: 32px;
  padding-top: 16px;
  border-top: 1px solid #c8ccd1;
}

@media (max-width: 600px) {
  .verification-content {
    margin-top: 30px;
    padding: 0 16px;
  }
}
</style>
