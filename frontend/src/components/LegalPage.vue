<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { legalConfig as info } from '../legal-config.js'
const props = defineProps({ page: String })
const heading = ref(null), container = ref(null)
const pages = [
  { key: 'mentions', hash: '#/mentions-legales', title: 'Mentions légales' },
  { key: 'conditions', hash: '#/conditions-utilisation', title: 'Conditions générales d’utilisation' },
  { key: 'confidentialite', hash: '#/confidentialite', title: 'Politique de confidentialité' },
]
const title = computed(() => pages.find(item => item.key === props.page)?.title || pages[0].title)
watch(title, async value => {
  document.title = `${value} — Wikipath`
  await nextTick()
  container.value?.scrollTo(0, 0)
  heading.value?.focus({ preventScroll: true })
}, { immediate: true })
</script>

<template>
  <div class="legal-shell">
    <header class="legal-header">
      <a class="wordmark" href="/">Wikipath</a>
      <span class="legal-header-label">Informations légales</span>
      <a class="legal-home" href="/">Retour à l’accueil</a>
    </header>
    <div ref="container" class="legal-scroll">
      <div class="legal-layout">
        <nav class="legal-nav" aria-label="Informations légales">
          <a v-for="item in pages" :key="item.key" :href="item.hash" :aria-current="page === item.key ? 'page' : undefined">{{ item.title }}</a>
        </nav>
        <main class="legal-content">
          <h1 ref="heading" tabindex="-1">{{ title }}</h1>
          <p class="legal-version">Version du {{ info.version }}</p>
          <template v-if="page === 'mentions'">
            <section><h2>Éditeur et publication</h2><dl>
              <dt>Éditeur</dt><dd>{{ info.publisher }}</dd>
              <dt>Statut</dt><dd>{{ info.publisherStatus }}</dd>
              <dt>Directeur de la publication</dt><dd>{{ info.publicationDirector }}</dd>
              <dt>Site du développeur</dt><dd><a :href="info.developerWebsite">estebangarnil.com</a></dd>
              <dt>Contact</dt><dd><a :href="'mailto:' + info.contactEmail">{{ info.contactEmail }}</a></dd>
            </dl></section>
            <section><h2>Hébergement</h2><dl>
              <dt>Hébergeur</dt><dd>{{ info.hostName }}</dd>
              <dt>Adresse du siège social</dt><dd>{{ info.hostAddress }}</dd>
              <dt>Téléphone</dt><dd>{{ info.hostPhone }}</dd>
              <dt>Site internet</dt><dd><a :href="info.hostWebsite">pulseheberg.com</a></dd>
            </dl></section>
            <section><h2>À propos de Wikipath</h2><p>Wikipath est un projet indépendant permettant d’explorer les liens entre les articles de Wikipédia et de participer à des jeux de navigation. Il n’est ni affilié à Wikipédia ni exploité par la Wikimedia Foundation.</p><p>Les articles proviennent d’un import de Wikipédia en français et peuvent différer de leur version actuelle.</p></section>
            <section><h2>Contenus et licences</h2><p>Les textes de Wikipédia sont réutilisés sous les licences applicables, notamment <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.fr">CC BY-SA 4.0</a>, sauf indication contraire. Les liens vers les articles sources et leurs historiques permettent d’identifier leurs contributeurs. Leur présentation est adaptée à Wikipath.</p><p>Les médias peuvent relever de licences distinctes, indiquées sur leurs pages de description. Les marques de tiers appartiennent à leurs titulaires. Les licences applicables aux contenus de Wikipédia ne s’étendent pas automatiquement au code ou à l’identité de Wikipath.</p><p><a href="https://github.com/estebanGarnil/wikipath">Code source de Wikipath</a> · <a href="https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/fr">Conditions de Wikimedia</a>.</p></section>
            <section><h2>Signalement et contact</h2><p>Pour signaler une erreur, un contenu potentiellement illicite ou un problème de droits, écrivez à l’adresse de contact en précisant la page et le motif du signalement.</p></section>
          </template>
          <template v-else-if="page === 'conditions'">
            <section><h2>1. Objet et accès au service</h2><p>Wikipath est un service gratuit d’exploration encyclopédique et de jeu. L’exploration est accessible sans compte ; l’enregistrement des parcours et les jeux nécessitent un compte.</p></section>
            <section><h2>2. Compte utilisateur</h2><p>Choisissez un pseudonyme respectueux des droits d’autrui et conservez votre mot de passe confidentiel. Le pseudonyme est visible dans les classements et auprès de votre adversaire. Évitez d’y inclure des informations personnelles sensibles.</p><p>En cas de suspicion d’accès non autorisé, contactez l’éditeur. Les demandes de suppression de compte peuvent être adressées par e-mail.</p></section>
            <section><h2>3. Public et contenus</h2><p>Les articles encyclopédiques peuvent aborder des sujets sensibles ou contenir des médias inadaptés à certains publics. Un accompagnement des plus jeunes est recommandé. Les mineurs doivent disposer des autorisations nécessaires selon leur situation et la réglementation applicable. Les représentants légaux peuvent contacter l’éditeur concernant le compte d’un enfant.</p></section>
            <section><h2>4. Règles des jeux</h2><p>En contre-la-montre, un défi est attribué au lancement. En duel, les joueurs rejoignent un salon privé et découvrent le même défi lorsqu’ils sont prêts. Le serveur fixe le départ après un compte à rebours et valide les déplacements. La durée est indiquée dans l’interface, généralement cinq minutes.</p><p>Les retours dans le parcours ne suspendent pas le chronomètre. Quitter la page ne met pas la partie en pause. Un abandon en duel avant le départ annule la partie ; après le départ, il entraîne une victoire par forfait de l’adversaire. À l’expiration du temps sans arrivée, aucun vainqueur n’est désigné.</p><p>Le classement solo conserve le meilleur résultat retenu par joueur pour chaque défi. L’automatisation destinée à fausser les résultats, l’exploitation de failles et la manipulation des requêtes pour contourner les règles sont interdites.</p></section>
            <section><h2>5. Utilisation et sécurité</h2><p>Il est interdit de porter atteinte aux droits d’autrui, de tenter d’accéder sans autorisation à des comptes ou de perturber le service. En cas d’abus, des mesures proportionnées peuvent être prises, dont le retrait de résultats frauduleux ou la restriction d’accès. Une contestation peut être adressée à l’éditeur.</p></section>
            <section><h2>6. Disponibilité et responsabilité</h2><p>Les contenus encyclopédiques peuvent être incomplets ou inexacts. Les connexions sémantiques ne constituent pas une validation des informations. Le service peut être interrompu pour maintenance ou incident. Ces précisions ne limitent pas les responsabilités et droits auxquels la loi interdit de déroger.</p></section>
            <section><h2>7. Données et licences</h2><p>Consultez la <a href="#/confidentialite">politique de confidentialité</a> pour les traitements de données et les <a href="#/mentions-legales">mentions légales</a> pour les licences et crédits.</p></section>
            <section><h2>8. Évolution et contact</h2><p>Les conditions peuvent évoluer avec le service. Les modifications importantes seront portées à la connaissance des utilisateurs concernés. Pour toute question : <a :href="'mailto:' + info.contactEmail">{{ info.contactEmail }}</a>.</p></section>
          </template>
          <template v-else>
            <section><h2>Responsable du traitement</h2><p>{{ info.dataController }} est responsable du traitement des données liées à Wikipath. Contact : <a :href="'mailto:' + info.privacyEmail">{{ info.privacyEmail }}</a>.</p></section>
            <section><h2>Données et finalités</h2><p>Les données servent au fonctionnement du service, à la sauvegarde des explorations, aux jeux, aux statistiques et à la sécurité. Elles ne sont pas destinées à la vente ou à la publicité.</p><dl>
              <dt>Compte et authentification</dt><dd>Pseudonyme, identifiant, mot de passe sous forme de condensat sécurisé et informations de session.</dd>
              <dt>Explorations et visites</dt><dd>Articles consultés, parcours, branches, dates et compteurs associés au compte. Les statistiques globales publient des totaux par article.</dd>
              <dt>Jeux</dt><dd>Défis, salons, participations, déplacements, dates, temps et résultats. Le pseudonyme et les résultats peuvent être publics ; la navigation de l’adversaire n’est pas révélée pendant le duel.</dd>
              <dt>Fonctionnement technique</dt><dd>Les requêtes et journaux techniques peuvent contenir des adresses IP, dates et informations de connexion nécessaires au fonctionnement et à la sécurité.</dd>
            </dl><p>Le pseudonyme et le mot de passe sont nécessaires à l’inscription. Sans compte, les fonctions personnelles et les jeux ne sont pas accessibles.</p></section>
            <section><h2>Bases légales</h2><p>La fourniture du compte, des explorations sauvegardées et des parties repose sur l’exécution du service demandé. La sécurité, la prévention des abus et la production de statistiques de fréquentation reposent sur l’intérêt légitime de l’éditeur, sous réserve des droits des personnes. La publication des résultats des jeux participe au fonctionnement compétitif du service.</p></section>
            <section><h2>Conservation des données</h2><p>Les données du compte, des explorations et des parties sont conservées pour permettre leur consultation et la reprise du service, tant que le compte est utilisé et que ces données restent nécessaires. Une suppression peut être demandée à tout moment. Aucun délai automatique de suppression pour inactivité n’est annoncé.</p><p>Les journaux, échanges d’assistance et sauvegardes doivent être limités aux besoins de sécurité, de traitement des demandes et de restauration. Des données peuvent être conservées lorsque la loi l’impose ou pour la défense de droits en justice, pendant la durée nécessaire à cette finalité.</p></section>
            <section><h2>Destinataires et hébergement</h2><p>Les données sont accessibles à l’éditeur et aux prestataires nécessaires au fonctionnement, dans la limite de leurs missions. Le serveur principal est fourni par {{ info.hostName }}. L’adresse de son siège figure dans les <a href="#/mentions-legales">mentions légales</a>.</p><p>Le lecteur peut charger des médias depuis Wikimedia ou d’autres sources externes. Ces requêtes transmettent notamment l’adresse IP au serveur concerné. Les liens vers des sites tiers relèvent de leurs propres politiques. La localisation effective des traitements dépend des services sollicités ; l’adresse du siège de l’hébergeur ne garantit pas à elle seule une localisation exclusivement française.</p></section>
            <section><h2>Cookies et stockage local</h2><p>Les cookies de session et de protection contre les requêtes frauduleuses servent à l’authentification et à la sécurité. Le stockage de session du navigateur conserve les identifiants de parties et les actions en attente pour permettre leur reprise. Ces éléments sont utilisés pour les fonctions demandées, non pour la publicité.</p><p>Le stockage de session est normalement effacé à la fermeture de l’onglet, sous réserve des fonctions de restauration du navigateur. Les cookies peuvent être supprimés depuis les paramètres du navigateur, ce qui peut interrompre la connexion. Cette suppression n’efface pas les données du serveur.</p></section>
            <section><h2>Vos droits et suppression du compte</h2><p>Vous pouvez demander l’accès, la rectification, l’effacement, la limitation et, lorsque les conditions légales sont réunies, la portabilité ou l’opposition au traitement. Vous pouvez retirer un éventuel consentement à tout moment.</p><p>Écrivez à <a :href="'mailto:' + info.privacyEmail">{{ info.privacyEmail }}</a> en indiquant votre pseudonyme, sans transmettre votre mot de passe. Une vérification proportionnée de votre identité peut être nécessaire. Une réponse est apportée dans les délais prévus par le RGPD, en principe un mois.</p><p>Vous pouvez également déposer une réclamation auprès de la <a href="https://www.cnil.fr/fr/plaintes">CNIL</a>.</p></section>
          </template>
          <footer class="legal-page-footer"><a href="/">Revenir à Wikipath</a></footer>
        </main>
      </div>
    </div>
  </div>
</template>
<style src="../legal.css"></style>
