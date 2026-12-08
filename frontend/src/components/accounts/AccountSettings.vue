
<script setup>
import {
  nextTick,
  onBeforeUnmount,
  ref,
  watch,
} from 'vue'

import { api } from '../../lib/api.js'

const props = defineProps({
  user: {
    type: Object,
    required: true,
  },
  blocked: Boolean,
})

const emit = defineEmits([
  'user-updated',
  'sign-out',
  'working',
])

const account = ref(null)
const busy = ref(false)
const error = ref('')
const notice = ref('')

const dialog = ref(null)
const mode = ref('username')

const newUsername = ref('')
const newEmail = ref('')
const currentPassword = ref('')

const formBusy = ref(false)
const formError = ref('')

let controller
let version = 0

const dateFormat = new Intl.DateTimeFormat(
  'fr-FR',
  { dateStyle: 'long' },
)

const dateTimeFormat = new Intl.DateTimeFormat(
  'fr-FR',
  {
    dateStyle: 'long',
    timeStyle: 'short',
  },
)

function date(value, withTime = false) {
  if (!value) return 'Non renseignée'

  return (
    withTime
      ? dateTimeFormat
      : dateFormat
  ).format(new Date(value))
}

async function loadAccount() {
  controller?.abort()

  const currentVersion = ++version
  controller = new AbortController()

  busy.value = true
  error.value = ''
  account.value = null

  try {
    const data = await api('/api/auth/settings/', {
      signal: controller.signal,
    })

    if (version === currentVersion) {
      account.value = data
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

async function openDialog(type) {
  if (
    props.blocked ||
    formBusy.value ||
    !account.value
  ) return

  mode.value = type

  newUsername.value = account.value.username
  newEmail.value = ''

  currentPassword.value = ''
  formError.value = ''
  notice.value = ''

  await nextTick()

  dialog.value?.showModal()
}

function closeDialog(force = false) {
  if (formBusy.value && !force) return

  currentPassword.value = ''
  formError.value = ''

  dialog.value?.close()
}

async function submit() {
  if (formBusy.value) return

  formBusy.value = true
  formError.value = ''
  notice.value = ''

  emit('working', true)

  const currentVersion = version

  try {
    if (mode.value === 'username') {
      const data = await api(
        '/api/auth/settings/username/',
        {
          method: 'POST',
          body: {
            username: newUsername.value,
            current_password: currentPassword.value,
          },
        },
      )

      if (version !== currentVersion) return

      account.value = data

      emit('user-updated', {
        id: data.id,
        username: data.username,
      })

      notice.value = 'Votre pseudonyme a été modifié.'

    } else {
      const data = await api(
        '/api/auth/settings/email/',
        {
          method: 'POST',
          body: {
            email: newEmail.value,
            current_password: currentPassword.value,
          },
        },
      )

      if (version !== currentVersion) return

      notice.value = data.detail
    }

    closeDialog(true)

  } catch (err) {
    if (version === currentVersion) {
      formError.value = err.message
    }

  } finally {
    formBusy.value = false
    emit('working', false)
  }
}

watch(
  () => props.user.id,
  loadAccount,
  { immediate: true },
)

onBeforeUnmount(() => {
  ++version
  controller?.abort()
  currentPassword.value = ''

  emit('working', false)
})
</script>

<template>
  <section
    class="account-standard-page account-settings"
    aria-labelledby="account-settings-title"
  >
    <header class="account-page-heading">
      <h1
        id="account-settings-title"
        class="wiki-page-title"
      >
        Paramètres
      </h1>

      <p class="wiki-description">
        Gérez votre compte Wikipath
        et vos informations personnelles.
      </p>
    </header>

    <p
      v-if="busy"
      class="wiki-muted"
      role="status"
    >
      Chargement des informations…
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
        @click="loadAccount"
      >
        Réessayer
      </button>
    </div>

    <template v-else-if="account">

      <p
        v-if="notice"
        class="settings-notice"
        role="status"
      >
        {{ notice }}
      </p>

      <section class="account-section">
        <h2 class="wiki-section-title">
          Informations du compte
        </h2>

        <dl class="settings-list">

          <div class="settings-row">
            <div class="settings-value">
              <dt>Pseudonyme</dt>
              <dd>{{ account.username }}</dd>
            </div>

            <button
              type="button"
              class="wiki-link"
              :disabled="blocked || formBusy"
              @click="openDialog('username')"
            >
              Modifier
            </button>
          </div>

          <div class="settings-row">
            <div class="settings-value">
              <dt>Adresse e-mail</dt>
              <dd>{{ account.email || 'Non renseignée' }}</dd>

              <span
                class="settings-verification"
                :class="{
                  'is-verified': account.email_verified,
                }"
              >
                <svg
                  v-if="account.email_verified"
                  viewBox="0 0 20 20"
                  width="16"
                  height="16"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.5"
                  aria-hidden="true"
                >
                  <circle cx="10" cy="10" r="8" />
                  <path d="m6 10 3 3 5-6" />
                </svg>

                {{
                  account.email_verified
                    ? 'Adresse vérifiée'
                    : 'Adresse non vérifiée'
                }}
              </span>
            </div>

            <button
              type="button"
              class="wiki-link"
              :disabled="
                blocked ||
                formBusy ||
                !account.email_verified
              "
              @click="openDialog('email')"
            >
              Modifier
            </button>
          </div>

          <div class="settings-row">
            <div class="settings-value">
              <dt>Membre depuis</dt>
              <dd>{{ date(account.date_joined) }}</dd>
            </div>
          </div>

          <div class="settings-row">
            <div class="settings-value">
              <dt>Dernière activité enregistrée</dt>
              <dd>{{ date(account.last_activity_at, true) }}</dd>
            </div>
          </div>

          <div class="settings-row">
            <div class="settings-value">
              <dt>Dernière connexion</dt>
              <dd>{{ date(account.last_login, true) }}</dd>
            </div>
          </div>

        </dl>

        <p class="wiki-muted">
          Votre adresse e-mail reste privée
          et n’est pas affichée aux autres utilisateurs.
        </p>
      </section>

      <section class="account-section">
        <h2 class="wiki-section-title">
          Sécurité
        </h2>

        <div class="settings-row">
          <div class="settings-value">
            <p class="settings-field-label">
              Mot de passe
            </p>

            <p class="wiki-muted">
              La modification du mot de passe
              depuis les paramètres sera disponible
              prochainement.
            </p>
          </div>
        </div>
      </section>

    </template>

    <section class="account-section">
      <h2 class="wiki-section-title">
        Session
      </h2>

      <p class="wiki-description">
        Déconnectez-vous de votre session actuelle.
      </p>

      <button
        type="button"
        class="wiki-button"
        :disabled="blocked || formBusy"
        @click="emit('sign-out')"
      >
        Se déconnecter
      </button>
    </section>

    <dialog
      ref="dialog"
      class="settings-dialog"
      aria-labelledby="settings-dialog-title"
      @cancel.prevent="closeDialog()"
    >
      <header class="settings-dialog-heading">
        <h2 id="settings-dialog-title">
          {{
            mode === 'username'
              ? 'Modifier le pseudonyme'
              : 'Modifier l’adresse e-mail'
          }}
        </h2>

        <button
          type="button"
          class="settings-dialog-close"
          aria-label="Fermer"
          :disabled="formBusy"
          @click="closeDialog()"
        >
          ×
        </button>
      </header>

      <p
        v-if="mode === 'email'"
        class="wiki-description"
      >
        Un lien de confirmation sera envoyé
        à votre nouvelle adresse. Votre adresse
        actuelle restera inchangée jusqu’à
        la confirmation.
      </p>

      <form @submit.prevent="submit">
        <fieldset :disabled="formBusy">

          <template v-if="mode === 'username'">
            <label for="settings-username">
              Nouveau pseudonyme
            </label>

            <input
              id="settings-username"
              v-model="newUsername"
              autocomplete="username"
              maxlength="150"
              required
            />
          </template>

          <template v-else>
            <label for="settings-email">
              Nouvelle adresse e-mail
            </label>

            <input
              id="settings-email"
              v-model="newEmail"
              type="email"
              autocomplete="email"
              maxlength="254"
              required
            />
          </template>

          <label for="settings-current-password">
            Mot de passe actuel
          </label>

          <input
            id="settings-current-password"
            v-model="currentPassword"
            type="password"
            autocomplete="current-password"
            maxlength="128"
            required
          />

          <p
            v-if="formError"
            class="account-page-error"
            role="alert"
          >
            {{ formError }}
          </p>

          <button
            type="submit"
            class="wiki-button wiki-button--primary"
          >
            {{
              formBusy
                ? 'Veuillez patienter…'
                : mode === 'username'
                  ? 'Enregistrer'
                  : 'Envoyer le lien'
            }}
          </button>

        </fieldset>
      </form>
    </dialog>
  </section>
</template>

<style src="../../account-settings.css"></style>
