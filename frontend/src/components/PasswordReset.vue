
<script setup>
import { ref } from 'vue'
import { api } from '../lib/api.js'

const props = defineProps({
  uid: {
    type: String,
    required: true,
  },
  token: {
    type: String,
    required: true,
  },
})

const password = ref('')
const confirmation = ref('')
const busy = ref(false)
const error = ref('')
const completed = ref(false)

async function submit() {
  if (busy.value || completed.value) return

  error.value = ''

  if (password.value !== confirmation.value) {
    error.value = 'Les mots de passe ne correspondent pas.'
    return
  }

  busy.value = true

  try {
    await api('/api/auth/password-reset/confirm/', {
      method: 'POST',
      body: {
        uid: props.uid,
        token: props.token,
        password: password.value,
        password_confirm: confirmation.value,
      },
    })

    password.value = ''
    confirmation.value = ''
    completed.value = true

    window.history.replaceState(
      null,
      '',
      '/#/reinitialisation-mot-de-passe',
    )

  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="password-reset-page">
    <header class="reset-header">
      <a href="/">Wikipath</a>
    </header>

    <section class="reset-content">
      <h1 class="wiki-page-title">
        {{
          completed
            ? 'Mot de passe modifié'
            : 'Réinitialiser votre mot de passe'
        }}
      </h1>

      <template v-if="completed">
        <p role="status">
          Votre mot de passe a été modifié.
          Vous pouvez désormais vous reconnecter.
        </p>

        <a href="/" class="wiki-link">
          Revenir à l’accueil
        </a>
      </template>

      <template v-else-if="uid && token">
        <p class="wiki-description">
          Choisissez un nouveau mot de passe
          pour votre compte Wikipath.
        </p>

        <form @submit.prevent="submit">
          <label for="reset-password">
            Nouveau mot de passe
          </label>

          <input
            id="reset-password"
            v-model="password"
            class="wiki-input"
            type="password"
            autocomplete="new-password"
            minlength="12"
            maxlength="128"
            :disabled="busy"
            required
          />

          <p class="reset-hint">
            Au moins 12 caractères.
            Évitez les mots de passe courants.
          </p>

          <label for="reset-confirmation">
            Confirmer le mot de passe
          </label>

          <input
            id="reset-confirmation"
            v-model="confirmation"
            class="wiki-input"
            type="password"
            autocomplete="new-password"
            minlength="12"
            maxlength="128"
            :disabled="busy"
            required
          />

          <p v-if="error" class="reset-error" role="alert">
            {{ error }}
          </p>

          <button
            class="wiki-button wiki-button--primary"
            type="submit"
            :disabled="busy"
          >
            {{
              busy
                ? 'Modification…'
                : 'Modifier mon mot de passe'
            }}
          </button>
        </form>
      </template>

      <p v-else role="alert">
        Ce lien est incomplet. Demandez un nouveau
        lien de réinitialisation depuis Wikipath.
      </p>

      <footer v-if="!completed" class="reset-footer">
        <a href="/" class="wiki-link">
          Revenir à l’accueil
        </a>
      </footer>
    </section>
  </main>
</template>

<style scoped>
.password-reset-page {
  min-height: 100dvh;
  overflow-y: auto;
  background: #fff;
  color: #202122;
}

.reset-header {
  padding: 18px 24px;
  border-bottom: 1px solid #c8ccd1;
}

.reset-header a {
  font: 30px Georgia, serif;
  color: #202122;
  text-decoration: none;
}

.reset-content {
  box-sizing: border-box;
  width: 100%;
  max-width: 640px;
  margin: 56px auto;
  padding: 0 24px;
}

.reset-content h1 {
  margin-bottom: 24px;
}

.reset-content p {
  line-height: 1.6;
}

.reset-content form {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  margin-top: 24px;
}

.reset-content input {
  box-sizing: border-box;
  width: 100%;
  max-width: 360px;
}

.reset-hint {
  margin: 0;
  color: #54595d;
  font-size: 13px;
}

.reset-error {
  color: #b32424;
  font-size: 14px;
}

.reset-footer {
  margin-top: 32px;
  padding-top: 16px;
  border-top: 1px solid #c8ccd1;
}

@media (max-width: 600px) {
  .reset-content {
    margin-top: 30px;
    padding: 0 16px;
  }
}
</style>
