
<script setup>
defineProps({
  active: {
    type: String,
    required: true,
  },
  blocked: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['navigate', 'back'])

const sections = [
  {
    id: 'overview',
    label: 'Vue d’ensemble',
  },
  {
    id: 'explorations',
    label: 'Mes explorations',
  },
  {
    id: 'games',
    label: 'Mes parties',
  },
  {
    id: 'statistics',
    label: 'Mes statistiques',
  },
  {
    id: 'settings',
    label: 'Paramètres',
  },
]
</script>

<template>
  <div class="account-layout">
    <aside class="account-sidebar">
      <div class="account-sidebar-heading">
        Mon espace
      </div>

      <nav
        class="account-navigation"
        aria-label="Navigation de l’espace personnel"
      >
        <button
          v-for="section in sections"
          :key="section.id"
          type="button"
          class="account-nav-item"
          :class="{
            'is-active': active === section.id,
            'is-separated': section.id === 'settings',
          }"
          :aria-current="
            active === section.id ? 'page' : undefined
          "
          :disabled="blocked"
          @click="emit('navigate', section.id)"
        >
          {{ section.label }}
        </button>
      </nav>

      <div class="account-sidebar-footer">
        <button
          type="button"
          class="wiki-link"
          :disabled="blocked"
          @click="emit('back')"
        >
          Retour à Wikipath
        </button>
      </div>
    </aside>

    <div class="account-page-content">
      <slot />
    </div>
  </div>
</template>

<style src="../../account.css"></style>
