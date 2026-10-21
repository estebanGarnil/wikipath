<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import { api, paginationPath } from '../lib/api.js'
const props = defineProps({ user: Object, hasSelection: Boolean })
defineEmits(['back', 'login'])
const scope = ref('all'), rows = ref([]), busy = ref(false), error = ref('')
const next = ref(null), previous = ref(null), page = ref(1), count = ref(0)
let controller, version = 0
async function load(url = null, pageNumber = 1) {
  controller?.abort()
  const token = ++version
  rows.value = []; error.value = ''; next.value = null; previous.value = null; count.value = 0
  page.value = pageNumber
  busy.value = false
  if (scope.value === 'me' && !props.user) return
  controller = new AbortController(); busy.value = true
  try {
    const result = await api(url || '/api/explorations/statistics/?scope=' + scope.value, {signal:controller.signal})
    if (token !== version) return
    rows.value = result.results; count.value = result.count
    next.value = paginationPath(result.next); previous.value = paginationPath(result.previous)
  } catch (err) {
    if (token === version && err.name !== 'AbortError') error.value = err.message
  } finally { if (token === version) busy.value = false }
}
watch([scope, () => props.user?.id], () => load(), {immediate:true})
onBeforeUnmount(() => { ++version; controller?.abort() })
</script>
<template>
  <section class="link-statistics" aria-labelledby="statistics-title">
    <header class="statistics-heading">
      <h1 id="statistics-title">Liens les plus parcourus</h1>
      <button @click="$emit('back')">{{ hasSelection ? 'Retour à l’exploration' : 'Retour à l’accueil' }}</button>
    </header>
    <div class="statistics-tabs" aria-label="Périmètre des statistiques">
      <button :aria-pressed="scope === 'all'" @click="scope = 'all'">Tout le monde</button>
      <button :aria-pressed="scope === 'me'" @click="scope = 'me'">Moi</button>
    </div>
    <button class="statistics-refresh" :disabled="busy" @click="load()">Actualiser</button>
    <p class="statistics-note">Passages enregistrés depuis l’activation des statistiques, pour les explorations des comptes connectés.</p>
    <div v-if="scope === 'me' && !user" class="statistics-empty">
      <p>Connectez-vous pour consulter vos passages.</p><button @click="$emit('login')">Se connecter</button>
    </div>
    <p v-else-if="busy" role="status">Chargement…</p>
    <div v-else-if="error" role="alert"><p>{{ error }}</p><button @click="load()">Réessayer</button></div>
    <template v-else>
      <p v-if="!rows.length" class="statistics-empty">Aucun passage enregistré pour le moment.</p>
      <template v-else>
        <p class="statistics-count">{{ count.toLocaleString('fr-FR') }} liens parcourus</p>
        <ol class="statistics-list" :start="(page - 1) * 20 + 1" aria-label="Classement des liens">
          <li v-for="(row, index) in rows" :key="row.source_page_id + ':' + row.target_page_id">
            <span class="statistics-rank" aria-hidden="true">{{ (page - 1) * 20 + index + 1 }}</span>
            <div class="statistics-link"><span>{{ row.source_page_title }}</span><span class="statistics-target"><span aria-hidden="true">→ </span><span class="sr-only">vers </span>{{ row.target_page_title }}</span></div>
            <span class="statistics-number"><strong>{{ row.passages.toLocaleString('fr-FR') }}</strong><span>{{ row.passages === 1 ? 'passage' : 'passages' }}</span></span>
          </li>
        </ol>
        <nav class="statistics-pagination" aria-label="Pages du classement">
          <button :disabled="!previous" @click="load(previous, page - 1)">Précédent</button>
          <span>Page {{ page }}</span>
          <button :disabled="!next" @click="load(next, page + 1)">Suivant</button>
        </nav>
      </template>
    </template>
  </section>
</template>
<style scoped>
.link-statistics{flex:1;min-height:0;overflow:auto;padding:32px max(24px,calc((100vw - 960px)/2)) 48px}
.statistics-heading{display:flex;align-items:center;justify-content:space-between;gap:24px;margin-bottom:24px}
.statistics-heading h1{font:400 32px/1.25 var(--wiki-font-heading,Georgia,serif);margin:0}
.statistics-tabs{display:flex;gap:8px;border-bottom:1px solid #a2a9b1;padding-bottom:8px}
.statistics-tabs button{border:0;padding:12px 16px}
.statistics-tabs button[aria-pressed=true]{background:#202122;color:#fff}
.statistics-refresh{margin-top:16px;padding:8px 12px;font-size:13px}
.statistics-note,.statistics-count{color:#54595d;font-size:13px;line-height:1.5;margin:16px 0}
.statistics-empty{padding:32px 0;line-height:1.6}
.statistics-list{list-style:none;margin:0;padding:0}
.statistics-list li{display:flex;gap:16px;align-items:center;padding:16px 0;border-bottom:1px solid #eaecf0}
.statistics-rank{width:24px;flex-shrink:0;color:#72777d;font-size:13px}
.statistics-link{flex:1;min-width:0;display:flex;flex-direction:column;gap:8px;overflow-wrap:anywhere;line-height:1.4}
.statistics-target{font-weight:600}
.statistics-number{display:flex;flex-direction:column;gap:4px;text-align:right;font-variant-numeric:tabular-nums}
.statistics-number strong{font-size:20px}.statistics-number>span{font-size:12px;color:#54595d}
.statistics-pagination{display:flex;gap:16px;justify-content:center;align-items:center;margin-top:24px;font-size:13px}
@media(max-width:650px){.link-statistics{padding:24px 16px 32px}.statistics-heading{align-items:flex-start;flex-direction:column;gap:16px}.statistics-heading h1{font-size:26px}.statistics-list li{gap:8px}.statistics-link{font-size:14px}.statistics-tabs button{min-height:44px}}
</style>
