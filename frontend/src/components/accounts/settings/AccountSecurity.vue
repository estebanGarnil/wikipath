
<script setup>
import {
  computed,
  nextTick,
  onBeforeUnmount,
  ref,
} from 'vue'

import { api } from '../../../lib/api.js'

const props = defineProps({
  blocked: Boolean,
  available: {
    type: Boolean,
    default: true,
  },
})

const emit = defineEmits([
  'working',
  'updated',
])

const dialog = ref(null)
const mode = ref('password')

const currentPassword = ref('')
const newPassword = ref('')
const confirmation = ref('')

const busy = ref(false)
const error = ref('')
const notice = ref('')

let disposed = false

const changingPassword = computed(
  () => mode.value === 'password',
)

const title = computed(() =>
  changingPassword.value
    ? 'Modifier le mot de passe'
    : 'Déconnecter les autres sessions',
)

function clearPasswords() {
  currentPassword.value = ''
  newPassword.value = ''
  confirmation.value = ''
}

async function openDialog(type) {
  if (
    props.blocked ||
    !props.available ||
    busy.value
  ) return

  mode.value = type

  clearPasswords()

  error.value = ''
  notice.value = ''

  await nextTick()

  if (!disposed) {
    dialog.value?.showModal()
  }
}

function closeDialog(force = false) {
  if (busy.value && !force) return

  clearPasswords()
  error.value = ''

  dialog.value?.close()
}

async function submit() {
  if (busy.value) return

  error.value = ''
  notice.value = ''

  if (
    changingPassword.value &&
    newPassword.value !== confirmation.value
  ) {
    error.value = (
      'Les mots de passe ne correspondent pas.'
    )
    return
  }

  if (
    changingPassword.value &&
    currentPassword.value === newPassword.value
  ) {
    error.value = (
      'Le nouveau mot de passe doit être différent.'
    )
    return
  }

  busy.value = true
  emit('working', true)

  try {
    let endpoint
    let body

    if (changingPassword.value) {
      endpoint = '/api/auth/settings/password/'

      body = {
        current_password: currentPassword.value,
        new_password: newPassword.value,
        new_password_confirm: confirmation.value,
      }

    } else {
      endpoint = '/api/auth/settings/sessions/revoke/'

      body = {
        current_password: currentPassword.value,
      }
    }

    const data = await api(endpoint, {
      method: 'POST',
      body,
    })

    if (disposed) return

    notice.value = data.detail

    closeDialog(true)

    emit('updated')

  } catch (err) {
    if (!disposed) {
      error.value = err.message
    }

  } finally {
    busy.value = false

    if (!disposed) {
      emit('working', false)
    }
  }
}

onBeforeUnmount(() => {
  disposed = true

  clearPasswords()

  emit('working', false)
})
</script>

<template>
  <section
    class="account-section account-security"
    aria-labelledby="account-security-title"
  >
    <h2
      id="account-security-title"
      class="wiki-section-title"
    >
      Sécurité
    </h2>

    <p
      v-if="notice"
      class="settings-notice"
      role="status"
    >
      {{ notice }}
    </p>

    <div class="settings-row">
      <div class="settings-value">
        <p class="settings-field-label">
          Mot de passe
        </p>

        <p
          class="security-password-placeholder"
          aria-hidden="true"
        >
          ••••••••••••
        </p>

        <p class="wiki-muted">
          Modifiez le mot de passe associé
          à votre compte.
        </p>
      </div>

      <button
        type="button"
        class="wiki-link"
        :disabled="
          blocked || busy || !available
        "
        @click="openDialog('password')"
      >
        Modifier
      </button>
    </div>

    <div class="settings-row">
      <div class="settings-value">
        <p class="security-field-title">
          Autres sessions
        </p>

        <p class="wiki-muted">
          Déconnectez les autres appareils
          et navigateurs sur lesquels
          votre compte est utilisé.
        </p>
      </div>

      <button
        type="button"
        class="wiki-button"
        :disabled="
          blocked || busy || !available
        "
        @click="openDialog('sessions')"
      >
        Déconnecter
      </button>
    </div>

    <dialog
      ref="dialog"
      class="settings-dialog"
      aria-labelledby="security-dialog-title"
      @cancel.prevent="closeDialog()"
    >
      <header class="settings-dialog-heading">
        <h2 id="security-dialog-title">
          {{ title }}
        </h2>

        <button
          type="button"
          class="settings-dialog-close"
          aria-label="Fermer"
          :disabled="busy"
          @click="closeDialog()"
        >
          ×
        </button>
      </header>

      <p class="wiki-description">
        {{
          changingPassword
            ? 'La modification de votre mot de passe invalidera vos autres sessions.'
            : 'Les autres appareils devront se reconnecter. Votre mot de passe restera inchangé.'
        }}
      </p>

      <p class="wiki-muted">
        Votre session actuelle sera conservée.
      </p>

      <form @submit.prevent="submit">
        <fieldset :disabled="busy">

          <label for="security-current-password">
            Mot de passe actuel
          </label>

          <input
            id="security-current-password"
            v-model="currentPassword"
            type="password"
            autocomplete="current-password"
            maxlength="128"
            required
          />

          <template v-if="changingPassword">
            <label for="security-new-password">
              Nouveau mot de passe
            </label>

            <input
              id="security-new-password"
              v-model="newPassword"
              type="password"
              autocomplete="new-password"
              minlength="12"
              maxlength="128"
              required
            />

            <p class="wiki-muted">
              Au moins 12 caractères, sans mot de
              passe courant ni uniquement des chiffres.
            </p>

            <label for="security-confirmation">
              Confirmer le mot de passe
            </label>

            <input
              id="security-confirmation"
              v-model="confirmation"
              type="password"
              autocomplete="new-password"
              minlength="12"
              maxlength="128"
              required
            />
          </template>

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
          >
            {{
              busy
                ? 'Veuillez patienter…'
                : title
            }}
          </button>

          <button
            type="button"
            class="wiki-link security-cancel"
            @click="closeDialog()"
          >
            Annuler
          </button>

        </fieldset>
      </form>
    </dialog>
  </section>
</template>

<style scoped>
.security-password-placeholder {
  margin: 0;
  font-size: 19px;
  letter-spacing: 3px;
  line-height: 1.5;
}

.security-field-title {
  margin: 0 0 6px;
  font-size: 15px;
  line-height: 1.5;
}

.security-cancel {
  align-self: center;
  margin-top: 16px;
}

.account-security .settings-row > button {
  flex-shrink: 0;
}

@media (max-width: 480px) {
  .account-security .settings-row {
    flex-wrap: wrap;
  }

  .account-security .settings-value {
    flex-basis: 100%;
  }
}
</style>
