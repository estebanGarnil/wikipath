<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { api, paginationPath } from '../lib/api.js'
import ActivityChart from './statistics/ActivityChart.vue'
const props = defineProps({user:Object,hasSelection:Boolean,personalOnly:Boolean})
const emit = defineEmits(['back','login'])
const scope=ref(props.personalOnly ? 'me' : 'all'), dashboard=ref(null), rows=ref([]), busy=ref(false), rankBusy=ref(false), error=ref(''), rankError=ref('')
const next=ref(null), previous=ref(null), page=ref(1), count=ref(0)
let controller, rankController, version=0, rankVersion=0
const number = n => n==null ? '—' : n.toLocaleString('fr-FR')
const maxVisits = computed(()=>Math.max(1,...rows.value.map(r=>r.total_visits)))
const encyclopedia = computed(()=>dashboard.value?.encyclopedia)
const activity = computed(()=>dashboard.value?.activity)
const encyclopediaMetrics = computed(()=>[
  ['Articles disponibles',encyclopedia.value?.articles],['Nœuds du graphe',encyclopedia.value?.nodes],
  ['Relations du graphe',encyclopedia.value?.relationships],['Relations par nœud',encyclopedia.value?.relationships_per_node],
])
const activityMetrics = computed(()=>[
  ['Consultations enregistrées',activity.value?.visits],['Articles distincts consultés',activity.value?.distinct_articles],
  ['Explorations créées',activity.value?.explorations],['Parties solo lancées',activity.value?.solo_games],
  ['Duels lancés',activity.value?.duels],['Cibles atteintes en jeu',activity.value?.successful_participations],
])
async function loadDashboard(){
  controller?.abort(); const token=++version
  dashboard.value=null; error.value=''; busy.value=false
  if(scope.value==='me'&&!props.user)return
  controller=new AbortController(); busy.value=true
  try{const data=await api('/api/explorations/dashboard/?scope='+scope.value,{signal:controller.signal}); if(token===version)dashboard.value=data}
  catch(err){if(token===version&&err.name!=='AbortError')error.value=err.message}
  finally{if(token===version)busy.value=false}
}
async function loadRanking(url=null,pageNumber=1){
  rankController?.abort();const token=++rankVersion
  rows.value=[];rankError.value='';next.value=null;previous.value=null;count.value=0;page.value=pageNumber;rankBusy.value=false
  if(scope.value==='me'&&!props.user)return
  rankController=new AbortController();rankBusy.value=true
  try{const data=await api(url||'/api/explorations/page-statistics/?scope='+scope.value,{signal:rankController.signal});if(token!==rankVersion)return;rows.value=data.results;count.value=data.count;next.value=paginationPath(data.next);previous.value=paginationPath(data.previous)}
  catch(err){if(token===rankVersion&&err.name!=='AbortError')rankError.value=err.message}
  finally{if(token===rankVersion)rankBusy.value=false}
}
function refresh(){void loadDashboard();void loadRanking()}
watch([scope,()=>props.user?.id],refresh,{immediate:true})
onBeforeUnmount(()=>{++version;++rankVersion;controller?.abort();rankController?.abort()})
</script>
<template>
  <section class="wiki-dashboard" aria-labelledby="dashboard-title">
    <div class="dashboard-content">
      <button v-if="!personalOnly" class="wiki-link" @click="emit('back')">{{ hasSelection?'Retour à l’exploration':'Retour à l’accueil' }}</button>
      <header class="dashboard-heading">
        <h1 id="dashboard-title" class="wiki-page-title">{{ personalOnly ? 'Mes statistiques' : 'Statistiques de Wikipath' }}</h1>
        <p class="wiki-description">{{ personalOnly ? 'Consultez vos indicateurs et votre activité sur Wikipath.' : 'Découvrez la richesse du graphe encyclopédique et l’activité de ses explorateurs.' }}</p>
      </header>
      <div class="dashboard-toolbar">
        <div v-if="!personalOnly" class="dashboard-tabs" aria-label="Périmètre des statistiques">
          <button :aria-pressed="scope==='all'" @click="scope='all'">Vue d’ensemble</button>
          <button :aria-pressed="scope==='me'" @click="scope='me'">Mes statistiques</button>
        </div>
        <button class="wiki-link" :disabled="busy||rankBusy" @click="refresh">Actualiser</button>
      </div>
      <div v-if="scope==='me'&&!user" class="dashboard-section"><p>Connectez-vous pour consulter vos statistiques personnelles.</p><button class="wiki-link" @click="emit('login')">Se connecter</button></div>
      <template v-else>
        <p v-if="busy" role="status" class="wiki-muted">Chargement des indicateurs…</p>
        <div v-if="error" role="alert"><p>{{ error }}</p><button class="wiki-link" @click="loadDashboard">Réessayer</button></div>
        <template v-if="dashboard">
          <section v-if="encyclopedia" class="dashboard-section">
            <h2 class="wiki-section-title">La base encyclopédique</h2>
            <dl class="dashboard-metrics"><div v-for="[name,value] in encyclopediaMetrics" :key="name"><dt>{{ name }}</dt><dd>{{ number(value) }}</dd></div></dl>
            <p class="wiki-muted">Volumes PostgreSQL et Neo4j, mis en cache jusqu’à 24 heures. Les relations incluent tous les types du graphe ; le ratio est calculé par nœud. Un tiret indique une donnée indisponible.</p>
          </section>
          <section class="dashboard-section">
            <h2 class="wiki-section-title">{{scope==='me'?'Votre activité':'Activité des explorateurs'}}</h2>
            <dl class="dashboard-metrics"><div v-for="[name,value] in activityMetrics" :key="name"><dt>{{ name }}</dt><dd>{{ number(value) }}</dd></div></dl>
            <p class="wiki-muted">Consultations enregistrées pour les comptes connectés, et parties ayant effectivement commencé (hors annulations). Les consultations anonymes ne sont pas comptées.</p>
          </section>
          <ActivityChart :monthly="activity.monthly" />
        </template>
        <section class="dashboard-section" aria-labelledby="ranking-title">
          <h2 id="ranking-title" class="wiki-section-title">Articles les plus consultés</h2>
          <p v-if="rankBusy" role="status" class="wiki-muted">Chargement du classement…</p>
          <div v-else-if="rankError" role="alert"><p>{{rankError}}</p><button class="wiki-link" @click="loadRanking()">Réessayer</button></div>
          <p v-else-if="!rows.length" class="wiki-muted">Aucune visite enregistrée pour le moment.</p>
          <template v-else>
            <p class="wiki-muted">{{number(count)}} articles distincts consultés. Barres relatives au premier résultat de cette page.</p>
            <table class="dashboard-ranking"><thead><tr><th scope="col">Rang</th><th scope="col">Article</th><th scope="col">Visites</th></tr></thead><tbody>
              <tr v-for="(row,index) in rows" :key="row.page_id"><td>{{(page-1)*20+index+1}}</td><td>{{row.title}}</td><td><div class="dashboard-rank-value"><span class="dashboard-rank-track" aria-hidden="true"><span :style="{width:row.total_visits/maxVisits*100+'%'}"></span></span><span>{{number(row.total_visits)}}</span></div></td></tr>
            </tbody></table>
            <nav class="dashboard-pagination" aria-label="Pages du classement"><button class="wiki-link" :disabled="!previous" @click="loadRanking(previous,page-1)">Précédent</button><span>Page {{page}} sur {{Math.ceil(count/20)}}</span><button class="wiki-link" :disabled="!next" @click="loadRanking(next,page+1)">Suivant</button></nav>
          </template>
        </section>
      </template>
    </div>
  </section>
</template>
<style src="../statistics.css"></style>
