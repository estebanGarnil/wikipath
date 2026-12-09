
<script setup>
import {
  computed,
  nextTick,
  ref,
  watch,
} from 'vue'

import { legalConfig as info } from '../legal-config.js'

const props = defineProps({
  page: String,
})

const heading = ref(null)
const container = ref(null)

const pages = [
  {
    key: 'mentions',
    hash: '#/mentions-legales',
    title: 'Mentions légales',
  },
  {
    key: 'conditions',
    hash: '#/conditions-utilisation',
    title: 'Conditions générales d’utilisation',
  },
  {
    key: 'confidentialite',
    hash: '#/confidentialite',
    title: 'Politique de confidentialité',
  },
]

const title = computed(() =>
  pages.find(item => item.key === props.page)?.title
  || pages[0].title,
)

watch(
  title,
  async value => {
    document.title = `${value} — Wikipath`

    await nextTick()

    container.value?.scrollTo(0, 0)
    heading.value?.focus({ preventScroll: true })
  },
  { immediate: true },
)
</script>

<template>
  <div class="legal-shell">

    <header class="legal-header">
      <a class="wordmark" href="/">
        Wikipath
      </a>

      <span class="legal-header-label">
        Informations légales
      </span>

      <a class="legal-home" href="/">
        Retour à l’accueil
      </a>
    </header>

    <div ref="container" class="legal-scroll">
      <div class="legal-layout">

        <nav
          class="legal-nav"
          aria-label="Informations légales"
        >
          <a
            v-for="item in pages"
            :key="item.key"
            :href="item.hash"
            :aria-current="
              page === item.key ? 'page' : undefined
            "
          >
            {{ item.title }}
          </a>
        </nav>

        <main class="legal-content">

          <h1 ref="heading" tabindex="-1">
            {{ title }}
          </h1>

          <p class="legal-version">
            Version du {{ info.version }}
          </p>

          <!-- ================================ -->
          <!-- MENTIONS LÉGALES                -->
          <!-- ================================ -->

          <template v-if="page === 'mentions'">

            <section>
              <h2>Éditeur et publication</h2>

              <dl>
                <dt>Éditeur</dt>
                <dd>{{ info.publisher }}</dd>

                <dt>Statut</dt>
                <dd>{{ info.publisherStatus }}</dd>

                <dt>Directeur de la publication</dt>
                <dd>{{ info.publicationDirector }}</dd>

                <dt>Site du développeur</dt>
                <dd>
                  <a :href="info.developerWebsite">
                    estebangarnil.com
                  </a>
                </dd>

                <dt>Contact</dt>
                <dd>
                  <a :href="'mailto:' + info.contactEmail">
                    {{ info.contactEmail }}
                  </a>
                </dd>
              </dl>
            </section>

            <section>
              <h2>Hébergement</h2>

              <dl>
                <dt>Hébergeur</dt>
                <dd>{{ info.hostName }}</dd>

                <dt>Adresse du siège social</dt>
                <dd>{{ info.hostAddress }}</dd>

                <dt>Téléphone</dt>
                <dd>{{ info.hostPhone }}</dd>

                <dt>Site internet</dt>
                <dd>
                  <a :href="info.hostWebsite">
                    pulseheberg.com
                  </a>
                </dd>
              </dl>
            </section>

            <section>
              <h2>À propos de Wikipath</h2>

              <p>
                Wikipath est un projet personnel,
                indépendant et gratuit permettant
                d’explorer les relations entre les
                articles de Wikipédia et de participer
                à des jeux de navigation encyclopédique.
              </p>

              <p>
                Wikipath n’est ni affilié à Wikipédia
                ni exploité ou approuvé par la
                Wikimedia Foundation.
              </p>

              <p>
                Les articles et les relations entre
                les pages proviennent notamment
                d’imports de Wikipédia en français.
                Ils peuvent différer de leur version
                actuellement publiée sur Wikipédia.
              </p>
            </section>

            <section>
              <h2>Contenus et licences</h2>

              <p>
                Les textes issus de Wikipédia sont
                réutilisés sous les licences
                applicables, notamment la licence

                <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.fr">
                  Creative Commons Attribution —
                  Partage dans les mêmes conditions 4.0
                </a>,

                sauf indication contraire.
              </p>

              <p>
                Les liens vers les articles sources
                et leurs historiques permettent
                d’identifier les contributeurs.
                La présentation et l’organisation
                des contenus sont adaptées aux
                fonctionnalités de Wikipath.
              </p>

              <p>
                Les images et autres médias peuvent
                être soumis à des licences distinctes,
                précisées sur leurs pages de
                description respectives.
              </p>

              <p>
                Les marques et signes distinctifs
                de tiers appartiennent à leurs
                titulaires respectifs.
              </p>

              <p>
                Les licences applicables aux contenus
                de Wikipédia ne s’étendent pas
                automatiquement au code source,
                aux interfaces ou à l’identité
                graphique de Wikipath.
              </p>

              <p>
                Le code source du projet est
                consultable sur

                <a href="https://github.com/estebanGarnil/wikipath">
                  GitHub
                </a>.

                Les droits de réutilisation du code
                dépendent des licences éventuellement
                indiquées dans le dépôt.
              </p>

              <p>
                Consultez également les

                <a href="https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/fr">
                  conditions d’utilisation de Wikimedia
                </a>.
              </p>
            </section>

            <section>
              <h2>Signalement et contact</h2>

              <p>
                Pour signaler une erreur, un contenu
                potentiellement illicite, une atteinte
                aux droits d’un tiers ou un problème
                relatif à la sécurité du service,
                vous pouvez contacter l’éditeur.
              </p>

              <p>
                Indiquez si possible l’adresse de
                la page concernée, la nature du
                problème et les éléments nécessaires
                à son examen.
              </p>

              <p>
                Contact :

                <a :href="'mailto:' + info.contactEmail">
                  {{ info.contactEmail }}
                </a>.
              </p>
            </section>

          </template>

          <!-- ================================ -->
          <!-- CONDITIONS D'UTILISATION         -->
          <!-- ================================ -->

          <template v-else-if="page === 'conditions'">

            <section>
              <h2>1. Objet des conditions</h2>

              <p>
                Les présentes conditions définissent
                les modalités d’accès et d’utilisation
                de Wikipath.
              </p>

              <p>
                Wikipath est un service gratuit
                d’exploration encyclopédique et
                de jeu, proposé dans le cadre
                d’un projet personnel indépendant.
              </p>

              <p>
                La création d’un compte implique
                l’acceptation des présentes conditions
                générales d’utilisation.
              </p>
            </section>

            <section>
              <h2>2. Accès au service</h2>

              <p>
                L’exploration des articles et la
                consultation des fonctionnalités
                publiques sont accessibles sans compte.
              </p>

              <p>
                L’enregistrement des explorations,
                la participation aux jeux, les
                statistiques personnelles et
                l’espace personnel nécessitent
                un compte utilisateur.
              </p>

              <p>
                Le service ne nécessite aucun paiement
                pour accéder aux fonctionnalités
                actuellement proposées.
              </p>
            </section>

            <section>
              <h2>3. Création et utilisation du compte</h2>

              <p>
                L’inscription nécessite un pseudonyme,
                une adresse e-mail valide et un
                mot de passe respectant les exigences
                de sécurité indiquées dans le formulaire.
              </p>

              <p>
                Le compte doit être activé par
                confirmation de l’adresse e-mail.
                Un compte non confirmé peut être
                supprimé après sept jours.
              </p>

              <p>
                L’utilisateur doit choisir un
                pseudonyme respectueux des droits
                d’autrui et ne doit pas usurper
                l’identité d’une autre personne.
              </p>

              <p>
                Le pseudonyme peut être visible
                dans les classements et auprès
                des autres participants aux jeux.
                L’adresse e-mail n’est pas destinée
                à être rendue publique.
              </p>

              <p>
                L’utilisateur doit préserver la
                confidentialité de son mot de passe.
                En cas de suspicion d’accès non
                autorisé, il est invité à modifier
                son mot de passe, à invalider ses
                autres sessions ou à contacter l’éditeur.
              </p>
            </section>

            <section>
              <h2>4. Gestion du compte</h2>

              <p>
                L’espace personnel permet notamment
                de consulter les informations du
                compte, les explorations, les parties
                et les statistiques individuelles.
              </p>

              <p>
                L’utilisateur peut modifier son
                pseudonyme, son adresse e-mail et
                son mot de passe depuis les paramètres.
              </p>

              <p>
                La modification de l’adresse e-mail
                nécessite la confirmation de la
                nouvelle adresse. Certaines opérations
                sensibles nécessitent une nouvelle
                saisie du mot de passe.
              </p>

              <p>
                Des courriels peuvent être envoyés
                pour la vérification du compte,
                la récupération du mot de passe,
                la sécurité ou la gestion de
                l’inactivité.
              </p>
            </section>

            <section>
              <h2>5. Public et contenus encyclopédiques</h2>

              <p>
                Les articles encyclopédiques peuvent
                aborder des sujets sensibles ou
                contenir des médias inadaptés à
                certains publics.
              </p>

              <p>
                Un accompagnement des plus jeunes
                est recommandé. Les mineurs doivent
                disposer des autorisations nécessaires
                selon leur situation et la réglementation
                applicable.
              </p>

              <p>
                Les représentants légaux peuvent
                contacter l’éditeur pour toute
                question concernant le compte
                d’un enfant.
              </p>
            </section>

            <section>
              <h2>6. Règles des jeux</h2>

              <p>
                Les jeux proposés consistent à
                atteindre un article cible en
                suivant les liens entre les articles
                de Wikipédia.
              </p>

              <p>
                En contre-la-montre, un défi est
                attribué au lancement de la partie.
                En duel, les joueurs rejoignent
                un salon privé et découvrent le
                même défi lorsqu’ils sont prêts.
              </p>

              <p>
                Le serveur fixe le début de la
                partie après un compte à rebours,
                mesure le temps écoulé et valide
                les déplacements.
              </p>

              <p>
                La durée de la partie est indiquée
                dans l’interface. Les retours en
                arrière et les interruptions de
                navigation ne suspendent pas
                le chronomètre.
              </p>

              <p>
                Un abandon en duel avant le départ
                entraîne l’annulation de la partie.
                Après le départ, il peut entraîner
                une victoire par forfait de l’adversaire.
                Les salons restés en attente pendant
                plus de vingt-quatre heures peuvent
                être annulés automatiquement.
              </p>

              <p>
                À l’expiration du temps sans arrivée,
                aucun vainqueur n’est désigné.
              </p>

              <p>
                Le classement solo conserve le
                meilleur résultat retenu par joueur
                pour chaque défi, selon les règles
                applicables à celui-ci.
              </p>

              <p>
                Les jeux ne comportent actuellement
                ni mise financière ni gain monétaire.
              </p>
            </section>

            <section>
              <h2>7. Utilisations interdites</h2>

              <p>
                Il est notamment interdit :
              </p>

              <ul>
                <li>
                  D’utiliser un pseudonyme portant
                  atteinte aux droits d’autrui.
                </li>

                <li>
                  De tenter d’accéder sans autorisation
                  au compte ou aux données d’un tiers.
                </li>

                <li>
                  De contourner les règles des jeux
                  ou de manipuler les résultats.
                </li>

                <li>
                  D’exploiter une vulnérabilité
                  au détriment du service ou
                  de ses utilisateurs.
                </li>

                <li>
                  D’effectuer des requêtes automatisées
                  abusives susceptibles de perturber
                  le fonctionnement du site.
                </li>
              </ul>

              <p>
                En cas d’abus, l’éditeur peut prendre
                des mesures proportionnées, notamment
                retirer des résultats frauduleux
                ou restreindre l’accès au service.
              </p>

              <p>
                Une contestation ou un signalement
                de sécurité peut être adressé
                à l’éditeur.
              </p>
            </section>

            <section>
              <h2>8. Historique et données personnelles</h2>

              <p>
                Les explorations enregistrées,
                les participations aux jeux et
                les statistiques individuelles
                sont consultables depuis l’espace
                personnel.
              </p>

              <p>
                L’utilisateur peut télécharger
                une copie des données mises
                à sa disposition au format JSON
                depuis les paramètres du compte.
              </p>

              <p>
                Les traitements de données
                personnelles sont détaillés dans la

                <a href="#/confidentialite">
                  politique de confidentialité
                </a>.
              </p>
            </section>

            <section>
              <h2>9. Suppression et inactivité du compte</h2>

              <p>
                L’utilisateur peut demander la
                suppression définitive de son compte
                depuis les paramètres de l’espace
                personnel ou en contactant l’éditeur.
              </p>

              <p>
                Certaines parties en cours doivent
                être terminées ou abandonnées avant
                que la suppression autonome puisse
                être effectuée.
              </p>

              <p>
                En cas de difficulté, notamment
                lorsqu’une ancienne partie empêche
                la suppression, l’utilisateur peut
                contacter l’éditeur.
              </p>

              <p>
                La suppression entraîne l’effacement
                des données personnelles associées
                au compte dans les systèmes actifs,
                sous réserve des exceptions précisées
                dans la politique de confidentialité.
              </p>

              <p>
                Les résultats appartenant aux
                autres participants aux jeux
                peuvent être conservés.
              </p>

              <p>
                Dans le cadre de la politique
                de conservation du service, les
                comptes inactifs peuvent faire
                l’objet d’un avertissement après
                onze mois d’inactivité, puis être
                supprimés à partir de douze mois.
              </p>

              <p>
                Un délai d’au moins trente jours
                après l’envoi réussi de l’avertissement
                est respecté avant toute suppression
                automatique pour inactivité.
              </p>

              <p>
                Une nouvelle activité enregistrée
                ou une connexion au compte
                interrompt cette procédure.
              </p>
            </section>

            <section>
              <h2>10. Disponibilité et responsabilité</h2>

              <p>
                Wikipath est développé et maintenu
                dans le cadre d’un projet personnel.
                Sa disponibilité permanente
                n’est pas garantie.
              </p>

              <p>
                Le service peut être temporairement
                interrompu pour des opérations
                de maintenance, des mises à jour
                ou des incidents techniques.
              </p>

              <p>
                Les contenus encyclopédiques peuvent
                être incomplets, anciens ou inexacts.
                Les relations entre articles et
                les traitements sémantiques ne
                constituent pas une validation
                scientifique ou éditoriale
                des informations présentées.
              </p>

              <p>
                Ces dispositions ne limitent pas
                les responsabilités et les droits
                auxquels la loi interdit de déroger.
              </p>
            </section>

            <section>
              <h2>11. Propriété intellectuelle</h2>

              <p>
                Les contenus issus de Wikipédia
                restent soumis à leurs licences
                respectives.
              </p>

              <p>
                Les informations relatives aux
                licences, aux crédits et au code
                source figurent dans les

                <a href="#/mentions-legales">
                  mentions légales
                </a>.
              </p>
            </section>

            <section>
              <h2>12. Évolution des conditions</h2>

              <p>
                Les présentes conditions peuvent
                évoluer pour tenir compte des
                modifications du service, de ses
                fonctionnalités ou de la réglementation.
              </p>

              <p>
                Les modifications importantes
                seront portées à la connaissance
                des utilisateurs concernés avant
                leur application, lorsque nécessaire.
              </p>
            </section>

            <section>
              <h2>13. Contact</h2>

              <p>
                Pour toute question concernant
                l’utilisation du service :

                <a :href="'mailto:' + info.contactEmail">
                  {{ info.contactEmail }}
                </a>.
              </p>
            </section>

          </template>

          <!-- ================================ -->
          <!-- POLITIQUE DE CONFIDENTIALITÉ     -->
          <!-- ================================ -->

          <template v-else>

            <section>
              <h2>1. Responsable du traitement</h2>

              <p>
                {{ info.dataController }} est
                responsable du traitement des
                données personnelles dans le
                cadre du fonctionnement de Wikipath.
              </p>

              <p>
                Pour toute question relative à
                la protection des données personnelles :

                <a :href="'mailto:' + info.privacyEmail">
                  {{ info.privacyEmail }}
                </a>.
              </p>
            </section>

            <section>
              <h2>2. Données collectées</h2>

              <dl>

                <dt>Compte utilisateur</dt>

                <dd>
                  Identifiant interne, pseudonyme,
                  adresse e-mail, mot de passe
                  conservé sous forme de condensat
                  cryptographique salé, date de
                  création du compte, informations
                  de vérification de l’adresse,
                  date et version d’acceptation
                  des conditions d’utilisation.
                </dd>

                <dt>Authentification et sécurité</dt>

                <dd>
                  Informations de session, dernière
                  connexion, dernière activité
                  enregistrée, informations de
                  vérification et de récupération
                  du compte, compteurs de limitation
                  des tentatives et adresses IP
                  nécessaires à la sécurité.
                </dd>

                <dt>Explorations</dt>

                <dd>
                  Explorations enregistrées, articles
                  consultés, parcours, relations
                  entre les étapes, branches
                  et dates de consultation.
                </dd>

                <dt>Jeux</dt>

                <dd>
                  Participations, défis, salons,
                  déplacements, retours en arrière,
                  temps réalisés, résultats,
                  dates et informations nécessaires
                  au fonctionnement des parties.
                </dd>

                <dt>Statistiques</dt>

                <dd>
                  Compteurs de consultations,
                  articles distincts consultés,
                  explorations, participations
                  aux jeux et résultats individuels.
                </dd>

                <dt>Communications</dt>

                <dd>
                  Adresse e-mail, messages
                  transactionnels et éventuels
                  échanges avec l’éditeur concernant
                  l’assistance ou l’exercice
                  des droits.
                </dd>

                <dt>Informations techniques</dt>

                <dd>
                  Les requêtes et journaux
                  techniques peuvent contenir
                  des adresses IP, dates,
                  informations de connexion
                  et informations nécessaires
                  au diagnostic des incidents.
                </dd>

              </dl>

              <p>
                Le pseudonyme, l’adresse e-mail
                et le mot de passe sont nécessaires
                à la création d’un compte.
                En leur absence, les fonctionnalités
                nécessitant une authentification
                ne sont pas accessibles.
              </p>

              <p>
                Wikipath ne demande pas de nom
                civil, de photographie de profil,
                d’adresse postale ou de numéro
                de téléphone pour créer un compte.
              </p>
            </section>

            <section>
              <h2>3. Finalités et bases légales</h2>

              <dl>

                <dt>Fourniture du service</dt>

                <dd>
                  Création et gestion du compte,
                  authentification, vérification
                  de l’adresse e-mail, sauvegarde
                  des explorations, participation
                  aux jeux et consultation des
                  données personnelles.

                  Base légale : exécution du
                  service demandé, conformément
                  à l’article 6, paragraphe 1,
                  point b du RGPD.
                </dd>

                <dt>Fonctionnement des jeux</dt>

                <dd>
                  Validation des déplacements,
                  mesure des résultats et
                  établissement des classements
                  prévus par les règles du service.

                  Base légale : exécution du
                  service demandé.
                </dd>

                <dt>Sécurité et prévention des abus</dt>

                <dd>
                  Protection des comptes,
                  limitation des tentatives,
                  prévention de la fraude,
                  gestion des incidents et
                  notifications de sécurité.

                  Base légale : intérêt légitime
                  de l’éditeur à protéger le
                  service et ses utilisateurs,
                  conformément à l’article 6,
                  paragraphe 1, point f du RGPD.
                </dd>

                <dt>Statistiques globales</dt>

                <dd>
                  Production d’indicateurs
                  agrégés concernant l’activité
                  du site et la consultation
                  des articles.

                  Base légale : intérêt légitime
                  à comprendre l’utilisation
                  du service et à améliorer
                  son fonctionnement.
                </dd>

                <dt>Conservation et inactivité</dt>

                <dd>
                  Suivi de l’activité nécessaire
                  à la gestion des comptes,
                  avertissements d’inactivité
                  et limitation de la conservation
                  des données.

                  Base légale : intérêt légitime
                  à maintenir des comptes utiles
                  et à limiter la conservation
                  des informations personnelles.
                </dd>

                <dt>Exercice des droits</dt>

                <dd>
                  Traitement des demandes
                  relatives aux données personnelles.

                  Base légale : respect des
                  obligations légales applicables,
                  conformément à l’article 6,
                  paragraphe 1, point c du RGPD.
                </dd>

              </dl>

              <p>
                Les données personnelles ne sont
                pas destinées à être vendues ni
                utilisées pour le ciblage publicitaire.
              </p>
            </section>

            <section>
              <h2>4. Visibilité des données</h2>

              <p>
                L’adresse e-mail et les informations
                privées du compte ne sont pas
                destinées à être accessibles
                aux autres utilisateurs.
              </p>

              <p>
                Le pseudonyme et certains résultats
                peuvent être visibles dans les
                classements publics ou auprès
                des autres participants aux jeux.
              </p>

              <p>
                L’historique personnel des explorations
                et les déplacements individuels
                enregistrés dans l’historique des
                parties sont réservés au compte
                concerné et aux accès techniques
                nécessaires à la gestion du service.
              </p>

              <p>
                Les statistiques globales présentent
                des informations agrégées et non
                des historiques individuels nominatifs.
              </p>
            </section>

            <section>
              <h2>5. Destinataires des données</h2>

              <p>
                Les données sont accessibles à
                l’éditeur et aux prestataires
                intervenant dans le fonctionnement
                du service, dans la limite de
                leurs missions respectives.
              </p>

              <dl>

                <dt>Hébergement</dt>

                <dd>
                  {{ info.hostName }} fournit
                  l’infrastructure principale
                  d’hébergement du site et
                  des bases de données.
                </dd>

                <dt>Messagerie</dt>

                <dd>
                  {{ info.mailProviderName }}
                  fournit le service de messagerie
                  utilisé pour les communications
                  transactionnelles de Wikipath.
                </dd>

                <dt>Autres utilisateurs</dt>

                <dd>
                  Certaines informations publiques
                  ou nécessaires aux jeux, notamment
                  le pseudonyme et les résultats,
                  peuvent être communiquées aux
                  autres utilisateurs.
                </dd>

                <dt>Autorités compétentes</dt>

                <dd>
                  Des informations peuvent être
                  communiquées lorsqu’une obligation
                  légale le prévoit.
                </dd>

              </dl>

              <p>
                Les coordonnées de l’hébergeur
                figurent dans les

                <a href="#/mentions-legales">
                  mentions légales
                </a>.
              </p>
            </section>

            <section>
              <h2>6. Services externes et localisation</h2>

              <p>
                Le lecteur encyclopédique peut
                charger des médias provenant
                de Wikimedia ou d’autres sources
                externes.
              </p>

              <p>
                Ces requêtes peuvent communiquer
                des informations techniques,
                notamment l’adresse IP du visiteur,
                au serveur qui fournit la ressource.
              </p>

              <p>
                Ces services disposent de leurs
                propres politiques de confidentialité,
                notamment celle de la

                <a href="https://foundation.wikimedia.org/wiki/Policy:Privacy_policy/fr">
                  Wikimedia Foundation
                </a>.
              </p>

              <p>
                La localisation effective des
                traitements dépend des infrastructures
                et des prestataires sollicités.
                Certains services externes peuvent
                traiter des informations hors de
                l’Espace économique européen.
              </p>

              <p>
                Pour les transferts de données
                effectués sous la responsabilité
                de Wikipath, les exigences du
                RGPD relatives aux transferts
                internationaux doivent être respectées.
                Des informations complémentaires
                sur les garanties applicables
                peuvent être demandées à l’éditeur.
              </p>
            </section>

            <section>
              <h2>7. Durées de conservation</h2>

              <dl>

                <dt>Inscriptions non confirmées</dt>

                <dd>
                  Les comptes dont l’adresse
                  e-mail n’a jamais été confirmée
                  peuvent être supprimés après
                  sept jours à compter de
                  leur inscription.
                </dd>

                <dt>Comptes utilisés</dt>

                <dd>
                  Les données personnelles du
                  compte sont conservées tant
                  que le compte est utilisé et
                  que leur conservation est
                  nécessaire au service.
                </dd>

                <dt>Comptes inactifs</dt>

                <dd>
                  Un avertissement peut être
                  envoyé après onze mois
                  d’inactivité. La suppression
                  automatique peut intervenir
                  à partir de douze mois,
                  avec un délai minimal de
                  trente jours après l’envoi
                  réussi de l’avertissement.

                  Une connexion ou une nouvelle
                  activité enregistrée interrompt
                  la procédure d’inactivité.
                </dd>

                <dt>Explorations et jeux</dt>

                <dd>
                  Les historiques et résultats
                  individuels sont conservés
                  pendant la durée d’existence
                  du compte, sous réserve
                  des suppressions effectuées
                  par l’utilisateur ou des
                  nécessités du service.
                </dd>

                <dt>Sessions</dt>

                <dd>
                  Les sessions expirent selon
                  leur durée de validité.
                  Les sessions expirées font
                  l’objet d’opérations de nettoyage.
                </dd>

                <dt>Journaux techniques</dt>

                <dd>
                  Leur conservation est limitée
                  aux besoins de sécurité,
                  de diagnostic et aux éventuelles
                  obligations légales applicables.
                </dd>

                <dt>Échanges d’assistance</dt>

                <dd>
                  Ils sont conservés pendant la
                  durée nécessaire au traitement
                  de la demande et, si nécessaire,
                  à la défense de droits en justice.
                </dd>

                <dt>Sauvegardes</dt>

                <dd>
                  Les données supprimées des
                  systèmes actifs peuvent rester
                  temporairement présentes dans
                  les sauvegardes techniques,
                  jusqu’à leur renouvellement
                  ou leur expiration.
                </dd>

              </dl>

              <p>
                Certaines informations peuvent
                être conservées au-delà de ces
                durées lorsqu’une obligation
                légale le nécessite ou pour
                la constatation, l’exercice
                ou la défense de droits en justice.
              </p>
            </section>

            <section>
              <h2>8. Cookies et stockage du navigateur</h2>

              <p>
                Wikipath utilise des mécanismes
                de stockage nécessaires à
                l’authentification, à la sécurité
                et aux fonctionnalités demandées
                par les utilisateurs.
              </p>

              <dl>

                <dt>Cookie de session</dt>

                <dd>
                  Permet de maintenir l’utilisateur
                  authentifié. En production,
                  sa durée de validité configurée
                  est de quatorze jours, sauf
                  expiration ou invalidation
                  anticipée.
                </dd>

                <dt>Cookie de protection CSRF</dt>

                <dd>
                  Protège contre les requêtes
                  frauduleuses effectuées à
                  l’insu de l’utilisateur.
                </dd>

                <dt>Stockage de session du navigateur</dt>

                <dd>
                  Peut conserver des identifiants
                  de parties et des actions en
                  attente afin de permettre
                  leur reprise. Sa durée dépend
                  de la session de navigation
                  et des mécanismes de restauration
                  du navigateur.
                </dd>

              </dl>

              <p>
                Ces mécanismes sont utilisés
                pour les fonctionnalités
                nécessaires au service, et
                non pour le ciblage publicitaire.
              </p>

              <p>
                Vous pouvez supprimer les
                cookies et les données de
                navigation depuis les paramètres
                de votre navigateur. Cette action
                peut entraîner une déconnexion
                ou interrompre la reprise
                d’une partie.
              </p>

              <p>
                La suppression des cookies
                n’entraîne pas la suppression
                des données enregistrées
                sur le serveur.
              </p>
            </section>

            <section>
              <h2>9. Sécurité des données</h2>

              <p>
                Des mesures techniques sont
                mises en œuvre pour protéger
                les comptes et les données
                personnelles, notamment :
              </p>

              <ul>

                <li>
                  Hachage cryptographique salé
                  des mots de passe.
                </li>

                <li>
                  Vérification des adresses
                  e-mail.
                </li>

                <li>
                  Utilisation de connexions
                  HTTPS en production.
                </li>

                <li>
                  Protection des sessions et
                  des requêtes sensibles.
                </li>

                <li>
                  Limitation des tentatives
                  et des envois de courriels.
                </li>

                <li>
                  Contrôles d’accès aux
                  données personnelles.
                </li>

              </ul>

              <p>
                Aucun dispositif ne permet
                cependant de garantir une
                sécurité absolue.
              </p>

              <p>
                En cas de suspicion d’incident,
                vous pouvez contacter l’éditeur.
              </p>
            </section>

            <section>
              <h2>10. Communications par e-mail</h2>

              <p>
                Les communications transactionnelles
                peuvent concerner :
              </p>

              <ul>

                <li>
                  La confirmation de l’inscription.
                </li>

                <li>
                  La récupération du mot de passe.
                </li>

                <li>
                  La modification de l’adresse
                  e-mail.
                </li>

                <li>
                  Les notifications de sécurité.
                </li>

                <li>
                  Les avertissements d’inactivité.
                </li>

              </ul>

              <p>
                Ces communications sont liées
                au fonctionnement et à la
                sécurité du compte. Elles ne
                constituent pas des communications
                publicitaires.
              </p>

              <p>
                L’adresse utilisée pour les
                messages transactionnels est

                {{ info.serviceEmail }}.
              </p>
            </section>

            <section>
              <h2>11. Export et suppression</h2>

              <p>
                Les paramètres de l’espace
                personnel permettent de télécharger
                un fichier JSON contenant les
                informations du compte et les
                données d’activité mises
                à disposition.
              </p>

              <p>
                Ce fichier peut contenir des
                informations personnelles.
                Il appartient à l’utilisateur
                de le conserver dans un
                emplacement approprié.
              </p>

              <p>
                Pour obtenir des informations
                complémentaires qui ne figureraient
                pas dans cet export, l’utilisateur
                peut contacter l’éditeur.
              </p>

              <p>
                Le compte peut également être
                supprimé depuis ses paramètres,
                après confirmation de l’identité
                par le mot de passe.
              </p>

              <p>
                En cas d’impossibilité d’utiliser
                cette fonctionnalité, une demande
                peut être adressée directement
                à l’éditeur.
              </p>

              <p>
                La suppression entraîne l’effacement
                du compte et des données individuelles
                associées dans les systèmes actifs,
                sous réserve des obligations
                légales et des durées techniques
                de conservation applicables.
              </p>

              <p>
                Les résultats des autres joueurs
                ayant participé aux mêmes duels
                peuvent être conservés.
              </p>
            </section>

            <section>
              <h2>12. Décisions automatisées</h2>

              <p>
                Certaines opérations sont
                automatisées, notamment la
                validation des déplacements
                en jeu, le calcul des résultats,
                la limitation des tentatives
                et la gestion des délais
                de conservation.
              </p>

              <p>
                Wikipath ne met pas en œuvre
                de profilage publicitaire ni
                de prise de décision automatisée
                destinée à produire des effets
                juridiques ou des effets similaires
                significatifs au sens de
                l’article 22 du RGPD.
              </p>

              <p>
                En cas de contestation d’une
                restriction ou d’une suppression,
                l’utilisateur peut contacter
                l’éditeur.
              </p>
            </section>

            <section>
              <h2>13. Vos droits</h2>

              <p>
                Dans les conditions prévues
                par le RGPD, vous disposez
                notamment des droits suivants :
              </p>

              <ul>
                <li>
                  Droit d’accès à vos données.
                </li>

                <li>
                  Droit de rectification.
                </li>

                <li>
                  Droit à l’effacement.
                </li>

                <li>
                  Droit à la limitation
                  du traitement.
                </li>

                <li>
                  Droit à la portabilité,
                  lorsque ses conditions
                  d’application sont réunies.
                </li>

                <li>
                  Droit d’opposition aux
                  traitements fondés sur
                  l’intérêt légitime.
                </li>
              </ul>

              <p>
                Lorsqu’un traitement repose
                sur votre consentement,
                celui-ci peut être retiré
                à tout moment, sans remettre
                en cause les traitements
                antérieurs licites.
              </p>

              <p>
                Vous pouvez exercer vos droits
                en contactant :

                <a :href="'mailto:' + info.privacyEmail">
                  {{ info.privacyEmail }}
                </a>.
              </p>

              <p>
                Indiquez les informations
                nécessaires à l’identification
                de votre compte et à la
                compréhension de votre demande,
                sans communiquer votre mot de passe.
              </p>

              <p>
                En cas de doute raisonnable,
                une vérification proportionnée
                de votre identité peut être
                nécessaire.
              </p>

              <p>
                Une réponse est apportée dans
                les délais prévus par le RGPD,
                en principe dans un délai
                d’un mois à compter de la
                réception de la demande.
              </p>

              <p>
                Vous pouvez également introduire
                une réclamation auprès de la

                <a href="https://www.cnil.fr/fr/plaintes">
                  Commission nationale de
                  l’informatique et des libertés
                  (CNIL)
                </a>.
              </p>
            </section>

            <section>
              <h2>14. Évolution de la politique</h2>

              <p>
                Cette politique de confidentialité
                peut évoluer afin de tenir compte
                des modifications du service
                et des traitements de données
                personnelles.
              </p>

              <p>
                La date de la dernière version
                figure en haut de cette page.
                Les utilisateurs concernés seront
                informés des modifications
                importantes, conformément aux
                exigences applicables.
              </p>
            </section>

          </template>

          <footer class="legal-page-footer">
            <a href="/">Revenir à Wikipath</a>
          </footer>

        </main>
      </div>
    </div>
  </div>
</template>

<style src="../legal.css"></style>
