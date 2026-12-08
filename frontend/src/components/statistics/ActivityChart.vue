<script setup>
import { computed, ref } from 'vue'
const props = defineProps({ monthly: {type:Array, default:()=>[]} })
const metric = ref('visits'), period = ref(6)
const rows = computed(()=>props.monthly.slice(-period.value))
const max = computed(()=>Math.max(1,...rows.value.map(r=>r[metric.value] ?? 0)))
const label = month => new Intl.DateTimeFormat('fr-FR',{month:'short',year:'2-digit',timeZone:'UTC'}).format(new Date(month+'-01T00:00:00Z'))
const number = n => n == null ? '—' : n.toLocaleString('fr-FR')
</script>
<template>
  <section class="dashboard-section" aria-labelledby="activity-chart-title">
    <h2 id="activity-chart-title" class="wiki-section-title">Évolution mensuelle</h2>
    <div class="dashboard-chart-controls">
      <div class="dashboard-tabs" aria-label="Indicateur">
        <button :aria-pressed="metric==='visits'" @click="metric='visits'">Consultations</button>
        <button :aria-pressed="metric==='explorations'" @click="metric='explorations'">Explorations</button>
      </div>
      <label> Période <select v-model.number="period" class="wiki-input"><option :value="3">3 mois</option><option :value="6">6 mois</option><option :value="12">12 mois</option></select></label>
    </div>
    <div class="dashboard-chart" :style="{'--columns':rows.length}" aria-label="Activité par mois">
      <div v-for="row in rows" :key="row.month" class="dashboard-month" :title="label(row.month)+': '+number(row[metric])">
        <div class="dashboard-bar-area">
          <div v-if="row[metric]!=null" class="dashboard-bar" :class="{partial:row.partial}" :style="{height:(row[metric]/max*85)+'%'}"></div>
          <span class="dashboard-bar-value" :style="{bottom:((row[metric]??0)/max*85)+'%'}">{{ number(row[metric]) }}</span>
        </div>
        <span>{{ label(row.month) }}</span>
      </div>
    </div>
    <p class="wiki-muted">Mois en cours : barre atténuée. Un tiret indique une période antérieure aux premières données conservées. Les consultations mensuelles reposent sur les événements de visite encore conservés, datés à leur réception.</p>
  </section>
</template>
