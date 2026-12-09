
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
})

const emit = defineEmits(['working'])

const dialog = ref(null)
const mode = ref('export')

const password = ref('')
const confirmation = ref('')

const busy = ref(false)
const error = ref('')
const notice = ref('')

let disposed = false

const deleting = computed(
  () => mode.value === 'delete',
)

const title = computed(() =>
  deleting.value
    ? 'Supprimer mon compte'
    : 'Exporter mes données',
)

function clearFields() {
  password.value = ''
  confirmation.value = ''
}

async function openDialog(type) {
  if (props.blocked || busy.value) return

  mode.value = type

  clearFields()

  error.value = ''
  notice.value = ''

  await nextTick()

  if (!disposed) {
    dialog.value?.showModal()
  }
}

function closeDialog(force = false) {
  if (busy.value && !force) return

  clearFields()
  error.value = ''

  dialog.value?.close()
}

function downloadData(data) {
  const blob = new Blob(
    [JSON.stringify(data, null, 2)],
    {
      type: 'application/json;charset=utf-8',
    },
  )

  const url = URL.createObjectURL(blob)

  const link = document.createElement('a')

  link.href = url

  const date = new Date()
    .toISOString()
    .slice(0, 10)

  link.download = `wikipath-data-${date}.json`

  document.body.appendChild(link)

  link.click()
  link.remove()

  setTimeout(() => {
    URL.revokeObjectURL(url)
  }, 1000)
}

async function submit() {
  if (busy.value) return

  error.value = ''
  notice.value = ''

  if (
    deleting.value &&
    confirmation.value.trim() !== 'SUPPRIMER'
  ) {
    error.value = 'Saisissez SUPPRIMER pour confirmer.'
    return
  }

  busy.value = true
  emit('working', true)

  try {
    if (deleting.value) {
      const data = await api(
        '/api/auth/settings/delete/',
        {
          method: 'POST',
          body: {
            current_password: password.value,
            confirmation: confirmation.value.trim(),
          },
        },
      )

      if (disposed) return

      if (!data.deleted) {
        throw new Error(
          'La suppression du compte a échoué.',
        )
      }

      clearFields()
      closeDialog(true)

      // Rechargement complet pour effacer les états
      // utilisateur conservés en mémoire par Vue.
      window.location.replace('/')

      return
    }

    const data = await api(
      '/api/auth/settings/data/export/',
      {
        method: 'POST',
        body: {
          current_password: password.value,
        },
      },
    )

    if (disposed) return

    downloadData(data)

    notice.value = (
      'Votre fichier de données a été généré.'
    )

    closeDialog(true)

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
  clearFields()
  emit('working', false)
})
</script>

<template>
  <section
    class="account-section personal-data-section"
    aria-labelledby="personal-data-title"
  >
    <h2
      id="personal-data-title"
      class="wiki-section-title"
    >
      Données personnelles
    </h2>

    <p class="wiki-description">
      Téléchargez une copie des informations
      et de l’activité associées à votre compte
      Wikipath.
    </p>

    <p class="wiki-muted">
      Le fichier JSON contient les informations
      du compte, les explorations, les consultations
      enregistrées et les participations aux jeux.
    </p>

    <p
      v-if="notice"
      class="settings-notice"
      role="status"
    >
      {{ notice }}
    </p>

    <button
      type="button"
      class="wiki-button"
      :disabled="blocked || busy"
      @click="openDialog('export')"
    >
      <svg
        viewBox="0 0 24 24"
        width="17"
        height="17"
        fill="none"
        stroke="currentColor"
        stroke-width="1.5"
        aria-hidden="true"
      >
        <path d="M12 3v12m-5-5 5 5 5-5" />
        <path d="M4 16v5h16v-5" />
      </svg>

      Exporter mes données
    </button>
  </section>

  <section
    class="account-section personal-data-section"
    aria-labelledby="delete-account-title"
  >
    <h2
      id="delete-account-title"
      class="wiki-section-title"
    >
      Suppression du compte
    </h2>

    <p class="wiki-description">
      Supprimez définitivement votre compte
      Wikipath et les données personnelles
      qui lui sont associées.
    </p>

    <p class="wiki-muted">
      Vos explorations, vos statistiques et
      vos résultats individuels seront supprimés.
      Les résultats des autres participants
      aux duels seront conservés.
    </p>

    <p class="wiki-muted">
      Certaines informations peuvent rester
      temporairement présentes dans les sauvegardes
      techniques ou être conservées lorsque
      la loi l’exige.
    </p>

    <button
      type="button"
      class="personal-danger-button"
      :disabled="blocked || busy"
      @click="openDialog('delete')"
    >
      Supprimer mon compte
    </button>
  </section>

  <dialog
    ref="dialog"
    class="settings-dialog personal-data-dialog"
    aria-labelledby="personal-data-dialog-title"
    @cancel.prevent="closeDialog()"
  >
    <header class="settings-dialog-heading">
      <h2 id="personal-data-dialog-title">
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

    <template v-if="deleting">
      <p class="personal-danger-text">
        Cette action est irréversible.
      </p>

      <p class="wiki-description">
        Votre compte et vos données personnelles
        seront supprimés. Nous vous recommandons
        d’exporter vos données avant de continuer.
      </p>
    </template>

    <template v-else>
      <p class="wiki-description">
        Confirmez votre mot de passe pour
        télécharger une copie de vos données.
      </p>

      <p class="wiki-muted">
        Conservez ce fichier dans un emplacement
        sécurisé. Il contient des informations
        personnelles.
      </p>
    </template>

    <form @submit.prevent="submit">
      <fieldset :disabled="busy">

        <label for="personal-data-password">
          Mot de passe actuel
        </label>

        <input
          id="personal-data-password"
          v-model="password"
          type="password"
          autocomplete="current-password"
          maxlength="128"
          required
        />

        <template v-if="deleting">
          <label for="delete-confirmation">
            Saisissez SUPPRIMER pour confirmer
          </label>

          <input
            id="delete-confirmation"
            v-model="confirmation"
            type="text"
            maxlength="32"
            autocomplete="off"
            spellcheck="false"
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
          :class="
            deleting
              ? 'personal-danger-button is-solid'
              : 'wiki-button wiki-button--primary'
          "
        >
          {{
            busy
              ? 'Veuillez patienter…'
              : deleting
                ? 'Supprimer définitivement'
                : 'Télécharger mes données'
          }}
        </button>

        <button
          type="button"
          class="wiki-link personal-cancel"
          @click="closeDialog()"
        >
          Annuler
        </button>

      </fieldset>
    </form>
  </dialog>
</template>

<style scoped>
.personal-data-section > p {
  max-width: 760px;
  line-height: 1.65;
}

.personal-data-section > button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 8px;
}

.personal-danger-button {
  min-height: 40px;
  padding: 10px 14px;

  border: 1px solid
    var(--wiki-color-error, #b32424);

  border-radius: 0;
  background: #fff;

  color: var(--wiki-color-error, #b32424);
  font-size: 14px;
}

.personal-danger-button:hover:not(:disabled) {
  background: #fff3f3;
}

.personal-danger-button.is-solid {
  background: var(--wiki-color-error, #b32424);
  color: #fff;
}

.personal-danger-button.is-solid:hover:not(:disabled) {
  background: #981b1b;
}

.personal-danger-text {
  color: var(--wiki-color-error, #b32424);
  font-size: 14px;
  font-weight: 600;
  line-height: 1.5;
}

.personal-cancel {
  align-self: center;
  margin-top: 16px;
}
</style>
