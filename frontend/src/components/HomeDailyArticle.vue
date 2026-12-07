<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'

const props = defineProps({ disabled: Boolean })
const emit = defineEmits(['start'])

// Editorial selection. Titles must match the imported French Wikipedia articles.
// Summaries are written for Wikipath, not extracted from Wikipedia.
const articles = [
  { title: 'Machine d’Anticythère', lookupTitle: "Machine d'Anticythère", summary: 'Ce mécanisme à engrenages de la Grèce antique servait à représenter des cycles astronomiques. Sa découverte témoigne de la complexité des techniques mécaniques dans le monde antique.' },
  { title: 'Ada Lovelace', summary: 'Mathématicienne britannique du XIXe siècle, Ada Lovelace a étudié la machine analytique de Charles Babbage et décrit une méthode de calcul destinée à cette machine.' },
  { title: 'Pierre de Rosette', summary: 'Cette pierre porte un même décret rédigé dans trois écritures. Elle a joué un rôle déterminant dans le déchiffrement des hiéroglyphes égyptiens.' },
  { title: 'Dérive des continents', summary: 'La théorie de la dérive des continents propose que les masses continentales se déplacent à la surface de la Terre. Elle a contribué au développement de la tectonique des plaques.' },
  { title: 'Nombre premier', summary: 'Un nombre premier est un entier supérieur à un qui possède exactement deux diviseurs positifs. Ces nombres occupent une place centrale en arithmétique et en cryptographie.' },
  { title: 'Bibliothèque d’Alexandrie', lookupTitle: "Bibliothèque d'Alexandrie", summary: 'La bibliothèque d’Alexandrie fut un important centre de savoir du monde antique, associé à la conservation des textes et aux travaux des savants de l’époque hellénistique.' },
  { title: 'Photosynthèse', summary: 'La photosynthèse permet à certains organismes de convertir l’énergie lumineuse en énergie chimique. Elle joue un rôle essentiel dans le fonctionnement des écosystèmes.' },
  { title: 'Machine de Turing', summary: 'La machine de Turing est un modèle abstrait de calcul. Elle permet notamment d’étudier ce qu’un algorithme peut calculer et les limites de la calculabilité.' },
  { title: 'Route de la soie', summary: 'La route de la soie désigne un ensemble de voies commerciales reliant différentes régions d’Asie et d’Europe, par lesquelles circulaient marchandises, techniques et idées.' },
  { title: 'Éclipse solaire', summary: 'Une éclipse solaire se produit lorsque la Lune passe entre la Terre et le Soleil et masque une partie ou la totalité du disque solaire pour certains observateurs.' },
  { title: 'Imprimerie', summary: 'L’imprimerie a transformé les conditions de production et de diffusion des textes. Son histoire permet d’explorer les liens entre techniques, langues, sciences et circulation des idées.' },
  { title: 'Sélection naturelle', summary: 'La sélection naturelle est un mécanisme de l’évolution biologique. Les caractères héréditaires qui influencent la reproduction peuvent devenir plus ou moins fréquents au fil des générations.' },
  { title: 'Renaissance', summary: 'La Renaissance est une période de transformations culturelles et intellectuelles en Europe, marquée notamment par un renouvellement des arts et de l’étude des textes antiques.' },
  { title: 'Théorie des graphes', summary: 'La théorie des graphes étudie les ensembles de sommets reliés par des arêtes. Elle permet de modéliser des réseaux, des itinéraires et les liens entre les articles de Wikipath.' },
]

const timeZone = 'Europe/Paris'
const calendar = new Intl.DateTimeFormat('fr-FR', {
  timeZone, year: 'numeric', month: 'numeric', day: 'numeric',
})
const label = new Intl.DateTimeFormat('fr-FR', {
  timeZone, day: 'numeric', month: 'long', year: 'numeric',
})
const now = ref(new Date())
let timer

const article = computed(() => {
  const parts = Object.fromEntries(calendar.formatToParts(now.value).map(part => [part.type, part.value]))
  const day = Math.floor(Date.UTC(Number(parts.year), Number(parts.month) - 1, Number(parts.day)) / 86400000)
  return articles[((day % articles.length) + articles.length) % articles.length]
})

function openArticle() {
  if (!props.disabled) emit('start', { title: article.value.lookupTitle || article.value.title })
}

onMounted(() => {
  timer = setInterval(() => { now.value = new Date() }, 60000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <section class="home-daily" aria-labelledby="daily-title">
    <h2 id="daily-title">Article du jour</h2>
    <p class="home-daily-date">{{ label.format(now) }}</p>
    <button type="button" :disabled="props.disabled" @click="openArticle">
      {{ article.title }}
    </button>
    <p class="home-daily-summary">{{ article.summary }}</p>
  </section>
</template>
