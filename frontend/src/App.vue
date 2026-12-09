<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import GameHub from './components/GameHub.vue'
import AccountLayout from './components/accounts/AccountLayout.vue'
import AccountOverview from './components/accounts/AccountOverview.vue'
import AccountGames from './components/accounts/AccountGames.vue'
import AccountSettings from './components/accounts/AccountSettings.vue'
import EmailChangeConfirmation from './components/accounts/EmailChangeConfirmation.vue'
import HistoryPage from './components/HistoryPage.vue'
import HomePage from './components/HomePage.vue'
import LegalPage from './components/LegalPage.vue'
import './legal.css'
import PasswordReset from './components/PasswordReset.vue'
import EmailVerification from './components/EmailVerification.vue'
const legalRoutes = {'#/mentions-legales':'mentions','#/conditions-utilisation':'conditions','#/confidentialite':'confidentialite'}
const legalPage = ref(legalRoutes[location.hash] || null)
function syncLegalRoute() {
  legalPage.value = legalRoutes[location.hash] || null
  verificationRoute.value = readVerificationRoute()
  passwordResetRoute.value = readPasswordResetRoute()
  emailChangeRoute.value = readEmailChangeRoute()

  if (emailChangeRoute.value.active) {
    document.title = 'Confirmation de votre adresse — Wikipath'
  } else if (passwordResetRoute.value.active) {
    document.title = 'Réinitialisation du mot de passe — Wikipath'
  } else if (verificationRoute.value.active) {
    document.title = 'Vérification du compte — Wikipath'
  } else if (!legalPage.value) {
    document.title = 'Wikipath'
  }
}
function readVerificationRoute() {
  const [route, query = ''] = location.hash.split('?')

  return {
    active: route === '#/verification-email',
    token: new URLSearchParams(query).get('token') || '',
  }
}
function readPasswordResetRoute() {
  const [route, query = ''] = location.hash.split('?')
  const params = new URLSearchParams(query)

  return {
    active: route === '#/reinitialisation-mot-de-passe',
    uid: params.get('uid') || '',
    token: params.get('token') || '',
  }
}

function readEmailChangeRoute() {
  const [route, query = ''] = location.hash.split('?')

  return {
    active: route === '#/confirmation-adresse-email',
    token: new URLSearchParams(query).get('token') || '',
  }
}

const emailChangeRoute = ref(readEmailChangeRoute())

const passwordResetRoute = ref(readPasswordResetRoute())

const verificationRoute = ref(readVerificationRoute())
import PageStatistics from './components/PageStatistics.vue'
import { pageVisitEvent } from './lib/pageVisits.js'
import GraphView from './components/GraphView.vue'
import JourneyTree from './components/JourneyTree.vue'
import ArticlePanel from './components/ArticlePanel.vue'
import { ancestorPath, branchGraph } from './lib/branchGraph.js'
import { api, paginationPath } from './lib/api.js'

const journeyList = ref(null)
const journeyCollapsed = ref(false)
const readingMode = ref(false)
let previousJourneyCollapsed = false
function setReadingMode(value) {
  if (value === readingMode.value) return
  if (value) {
    previousJourneyCollapsed = journeyCollapsed.value
    journeyCollapsed.value = false
    graphController?.abort(); ++graphVersion; busy.value = false
  } else journeyCollapsed.value = previousJourneyCollapsed
  readingMode.value = value
  if (!value && selected.value) nextTick(loadWindow)
}
const accountMenu = ref(null), accountToggle = ref(null), accountMenuOpen = ref(false)
function dismissAccountMenu(event) {
  if (!accountMenu.value?.contains(event.target)) accountMenuOpen.value = false
}
function closeAccountMenu() {
  accountMenuOpen.value = false
  accountToggle.value?.focus()
}

const searchExpanded = ref(false), activeSearch = ref(null)
const headerSearch = ref(null), headerInput = ref(null), homePage = ref(null)
function openSearch(area) {
  accountMenuOpen.value = false
  activeSearch.value = area
  if (area === 'header') searchExpanded.value = true
}
function closeSearch() {
  searchExpanded.value = false; activeSearch.value = null
}
function dismissSearch(event) {
  const inside = activeSearch.value === 'header'
    ? headerSearch.value?.contains(event.target)
    : activeSearch.value === 'home' && homePage.value?.containsSearch(event.target)
  if (!inside) closeSearch()
}
function escapeSearch() {
  closeSearch()
  headerInput.value?.blur()
}

const home = computed(() => screen.value === 'graph' && !selected.value)
const recentJourney = ref(null), recentBusy = ref(false), recentError = ref('')
let recentVersion = 0
async function loadRecentJourney() {
  const version = ++recentVersion
  recentJourney.value = null; recentError.value = ''; recentBusy.value = false
  if (!user.value || !home.value) return
  recentBusy.value = true
  try {
    let next = '/api/explorations/', latest = null
    // L’API trie par création : parcourir la pagination pour retrouver la dernière activité.
    while (next && version === recentVersion) {
      const data = await api(next)
      for (const item of data.results) {
        if (!latest || new Date(item.updated_at) > new Date(latest.updated_at)) latest = item
      }
      next = paginationPath(data.next)
    }
    if (latest && version === recentVersion) {
      const info = await api(`/api/explorations/${latest.id}/`)
      if (version === recentVersion) recentJourney.value = info.last_visit ? info : null
    }
  } catch { if (version === recentVersion) recentError.value = 'Impossible de charger le dernier parcours.' }
  finally { if (version === recentVersion) recentBusy.value = false }
}
const readerLayout = ref({ open: false, height: 0 })
const query = ref(''), suggestions = ref([]), searching = ref(false), searchError = ref('')
const selected = ref(null), allVisits = ref([]), currentVisitId = ref(null)
const neighborhoods = shallowRef({})
let localVisitId = 0
const history = computed(() => ancestorPath(allVisits.value, currentVisitId.value))
const parentVisit = computed(() => history.value.length > 1 ? history.value[history.value.length - 2] : null)
function backToParent() { if (parentVisit.value) activateVisit(parentVisit.value) }
const historyIndex = computed(() => history.value.length - 1)
const journeyDialog = ref(null)
function chooseTreeVisit(visit) {
  activateVisit(visit)
  journeyDialog.value?.close()
}
const busy = ref(false), graphError = ref(''), direction = ref('out'), progress = ref({}), graph = ref(null)
const user = ref(null), sessionReady = ref(false), accountError = ref(''), authBusy = ref(false)
const authDialog = ref(null), authMode = ref('login'), username = ref(''), password = ref(''), confirmation = ref(''), authError = ref('')
const email = ref('')
const termsAccepted = ref(false)
const authNotice = ref('')
const screen = ref('graph'), explorationId = ref(null), visitPosition = ref(0)
const accountSection = ref('overview')
const accountGameId = ref(null)
const accountSettingsWorking = ref(false)

function updateAccountUser(data) {
  if (user.value?.id === data.id) {
    user.value = {
      ...user.value,
      username: data.username,
    }
  }
}
const accountOrigin = ref('graph')
const gameHub = ref(null)
const gameMode = ref(null)
const gameWorking = ref(false)
const gameHeaderLabel = computed(() => ({ solo: 'Contre-la-montre', duel: 'Duel' })[gameMode.value] || 'Jeux')
const gameNavigationLocked = computed(() => screen.value === 'games' && gameWorking.value)
function returnToGameMenu() {
  if (gameNavigationLocked.value) return
  closeSearch()
  accountMenuOpen.value = false
  gameHub.value?.menu()
}
watch(screen, value => {
  if (value !== 'games') { gameMode.value = null; gameWorking.value = false }
})
const saving = ref(false), saveError = ref(''), pendingVisit = ref(null)
const journeys = ref([]), journeysNext = ref(null), historyBusy = ref(false), historyError = ref('')
const detail = ref(null), visits = ref([]), visitsNext = ref(null)
let searchController, graphController, timer, searchVersion = 0, graphVersion = 0, historyVersion = 0
const blocked = computed(() =>
  saving.value ||
  authBusy.value ||
  accountSettingsWorking.value ||
  !sessionReady.value
)
const pageProgress = computed(() => selected.value ? progress.value[`${selected.value.page_id}:${direction.value}`] : null)
const visibleGraph = computed(() => branchGraph(history.value, neighborhoods.value, direction.value))
const pageVisitQueue = ref([]), pageVisitError = ref(''), pageVisitSending = ref(false)
function queuePageVisit(event) {
  if (!event || event.userId !== user.value?.id) return
  pageVisitQueue.value.push(event)
  if (!pageVisitError.value) flushPageVisits()
}
async function flushPageVisits() {
  if (pageVisitSending.value) return
  pageVisitSending.value = true; pageVisitError.value = ''
  try {
    while (pageVisitQueue.value.length) {
      const event = pageVisitQueue.value[0]
      if (event.userId !== user.value?.id) { pageVisitQueue.value.shift(); continue }
      await api('/api/explorations/page-visits/', {method:'POST', body:event.body})
      if (pageVisitQueue.value[0] === event) pageVisitQueue.value.shift()
    }
  } catch (error) {
    if (pageVisitQueue.value.length) pageVisitError.value = 'Certaines visites n’ont pas été comptabilisées. ' + error.message
  } finally { pageVisitSending.value = false }
}
watch(() => user.value?.id, () => { pageVisitQueue.value = []; pageVisitError.value = '' })
function showAccount(section = 'overview') {
  if (
    gameNavigationLocked.value ||
    blocked.value ||
    pendingVisit.value ||
    !user.value
  ) return

  if (screen.value !== 'account' && screen.value !== 'history') {
    accountOrigin.value = screen.value
  }

  closeSearch()
  accountMenuOpen.value = false

  graphController?.abort()
  ++graphVersion
  busy.value = false

  navigateAccount(section)
}

function navigateAccount(section) {
  if (blocked.value || pendingVisit.value || !user.value) return

  if (!['overview', 'explorations', 'games', 'statistics', 'settings'].includes(section)) {
    return
  }

  closeSearch()
  accountMenuOpen.value = false

  ++historyVersion
  historyBusy.value = false

  accountGameId.value = null
  accountSection.value = section
  screen.value = 'account'

  if (section === 'explorations') {
    void showHistory(true)
  }
}

function leaveAccount() {
  if (blocked.value || pendingVisit.value) return

  ++historyVersion
  historyBusy.value = false

  accountSection.value = 'overview'

  screen.value = accountOrigin.value === 'statistics'
    ? 'statistics'
    : 'graph'

  if (screen.value === 'graph') {
    nextTick(loadWindow)
  }
}

function openAccountGame(game) {
  if (
    blocked.value ||
    pendingVisit.value ||
    !user.value
  ) return

  navigateAccount('games')
  accountGameId.value = game.id
}

async function openAccountExploration(item) {
  if (blocked.value || pendingVisit.value) return

  navigateAccount('explorations')
  await openJourney(item)
}

function showGames() {
  if (gameNavigationLocked.value) return
  if (blocked.value || pendingVisit.value) return
  closeSearch(); accountMenuOpen.value = false
  graphController?.abort(); ++graphVersion; busy.value = false
  screen.value = 'games'
}
function showStatistics() {
  if (gameNavigationLocked.value) return
  if (blocked.value || pendingVisit.value) return
  closeSearch(); accountMenuOpen.value = false
  graphController?.abort(); ++graphVersion; busy.value = false
  screen.value = 'statistics'
}
function leaveStatistics() {
  if (gameNavigationLocked.value) return
  screen.value = 'graph'
  nextTick(loadWindow)
}
const date = value => new Date(value).toLocaleString('fr-FR', {dateStyle:'medium', timeStyle:'short'})

async function loadSession() {
  accountError.value = ''; sessionReady.value = false
  try { const data = await api('/api/auth/me/'); user.value = data.authenticated ? data.user : null; sessionReady.value = true }
  catch { accountError.value = 'Impossible de vérifier votre session.' }
}
function openAuth() {
  if (saving.value) return

  authError.value = ''
  authNotice.value = ''
  password.value = ''
  confirmation.value = ''
  email.value = ''
  termsAccepted.value = false
  authMode.value = 'login'

  authDialog.value.showModal()
}
function closeAuth() { if (!authBusy.value) { authDialog.value.close(); password.value = ''; confirmation.value = '' } }

async function submitAuth() {
  if (authBusy.value) return

  authBusy.value = true
  authError.value = ''
  authNotice.value = ''

  try {
    if (authMode.value === 'register') {
      const data = await api('/api/auth/register/', {
        method: 'POST',
        body: {
          username: username.value,
          email: email.value,
          password: password.value,
          password_confirm: confirmation.value,
          terms_accepted: termsAccepted.value,
        },
      })

      password.value = ''
      confirmation.value = ''
      authNotice.value = data.detail
      authMode.value = 'pending'
      return
    }

    if (authMode.value === 'pending') {
      const data = await api('/api/auth/resend-verification/', {
        method: 'POST',
        body: {
          email: email.value,
        },
      })

      authNotice.value = data.detail
      return
    }

    if (authMode.value === 'forgot') {
      const data = await api('/api/auth/password-reset/', {
        method: 'POST',
        body: {
          email: email.value,
        },
      })

      authNotice.value = data.detail
      return
    }

    const data = await api('/api/auth/login/', {
      method: 'POST',
      body: {
        identifier: username.value,
        password: password.value,
      },
    })

    user.value = data.user
    sessionReady.value = true
    accountError.value = ''
    password.value = ''
    authDialog.value.close()

  } catch (error) {
    if (
      authMode.value === 'login' &&
      error.status === 403 &&
      error.data?.verification_required
    ) {
      email.value = error.data.email
      password.value = ''
      confirmation.value = ''

      authMode.value = 'pending'
      authNotice.value = error.data.detail
      authError.value = ''
    } else {
      authError.value = error.message
    }
  } finally {
    authBusy.value = false
  }
}

function switchAuth(mode) {
  authMode.value = mode
  authError.value = ''
  authNotice.value = ''
  password.value = ''
  confirmation.value = ''
  termsAccepted.value = false
}
async function signOut() {
  if (gameNavigationLocked.value) return
  if (blocked.value || pendingVisit.value) return
  authBusy.value = true; accountError.value = ''
  try {
    await api('/api/auth/logout/', {method:'POST'})
    user.value = null; ++historyVersion; journeys.value = []; detail.value = null; visits.value = []
    explorationId.value = null; visitPosition.value = 0; screen.value = 'graph'; resetGraph()
  } catch (error) { accountError.value = error.message }
  finally { authBusy.value = false }
}
function goHome() {
  if (gameNavigationLocked.value) return
  if (saving.value || authBusy.value || accountSettingsWorking.value) return
  if (pendingVisit.value) {
    saveError.value = 'Une visite reste à enregistrer. Réessayez son enregistrement ou reprenez le parcours depuis l’historique avant de revenir à l’accueil.'
    return
  }
  ++historyVersion
  historyBusy.value = false
  screen.value = 'graph'
  closeSearch()
  query.value = ''; suggestions.value = []; searchError.value = ''
  searchController?.abort(); clearTimeout(timer); ++searchVersion; searching.value = false
  explorationId.value = null; visitPosition.value = 0; saveError.value = ''
  detail.value = null; visits.value = []; visitsNext.value = null
  resetGraph()
}
function resetGraph() {
  setReadingMode(false)
  graphController?.abort(); ++graphVersion; busy.value = false; graphError.value = ''
  selected.value = null; progress.value = {}; allVisits.value = []; currentVisitId.value = null; neighborhoods.value = {}
  readerLayout.value = {open:false,height:0}
}
watch(query, value => {
  clearTimeout(timer); searchController?.abort(); const version = ++searchVersion
  suggestions.value = []; searchError.value = ''; searching.value = false
  if (value.trim().length < 3) return
  searching.value = true
  timer = setTimeout(async () => {
    searchController = new AbortController()
    try { const data = await api(`/api/articles/suggest/?q=${encodeURIComponent(value.trim())}&limit=8`, {signal:searchController.signal}); if (version === searchVersion) suggestions.value = data.results }
    catch (error) { if (version === searchVersion && error.name !== 'AbortError') searchError.value = error.message }
    finally { if (version === searchVersion) searching.value = false }
  }, 300)
})
function cacheNeighborhood(key, entry) {
  const cache = {...neighborhoods.value}
  delete cache[key]; cache[key] = entry
  const protectedKeys = new Set(history.value.slice(-4).map(v => `${v.page_id}:${direction.value}`))
  for (const old of Object.keys(cache)) {
    if (Object.keys(cache).length <= 40) break
    if (!protectedKeys.has(old)) {
      delete cache[old]
      const remaining = {...progress.value}; delete remaining[old]; progress.value = remaining
    }
  }
  neighborhoods.value = cache
}
async function loadNeighbors(page = selected.value, dir = direction.value) {
  if (!page || readingMode.value) return
  const key = `${page.page_id}:${dir}`, previous = progress.value[key]
  if (previous && (!previous.has_more || previous.capped)) return
  graphController?.abort(); graphController = new AbortController(); const version = ++graphVersion
  busy.value = true; graphError.value = ''
  try {
    const after = previous?.next_cursor ?? 0
    const data = await api(`/api/graph/pages/${page.page_id}/neighbors/?direction=${dir}&limit=20&after=${encodeURIComponent(after)}`, {signal:graphController.signal})
    if (version !== graphVersion) return
    const old = neighborhoods.value[key] || {nodes:[],edges:[]}
    const mergedNodes = new Map(old.nodes.map(n => [n.page_id,n])); data.nodes.forEach(n => mergedNodes.set(n.page_id,n))
    const mergedEdges = new Map(old.edges.map(e => [`${e.source}:${e.target}:${e.type}`,e])); data.edges.forEach(e => mergedEdges.set(`${e.source}:${e.target}:${e.type}`,e))
    cacheNeighborhood(key, {nodes:[...mergedNodes.values()], edges:[...mergedEdges.values()]})
    progress.value = {...progress.value,[key]:{has_more:data.has_more,next_cursor:data.next_cursor,total_neighbors:data.total_neighbors,capped:mergedEdges.size >= 80}}
  } catch (error) { if (version === graphVersion && error.name !== 'AbortError') graphError.value = error.status === 409 ? 'Le classement a changé. Relancez cette exploration.' : error.message }
  finally { if (version === graphVersion) busy.value = false }
}
function applyPage(page) {
  const event = pageVisitEvent(user.value, selected.value?.page_id, page.page_id)

  graphController?.abort(); ++graphVersion; busy.value = false; graphError.value = ''
  selected.value = {page_id:page.page_id,title:page.title}
  queuePageVisit(event)
  loadWindow()
}
async function loadWindow() {
  // Reload only absent neighborhoods, current page first.
  const current = currentVisitId.value
  for (const visit of [...history.value.slice(-4)].reverse()) {
    if (readingMode.value || current !== currentVisitId.value || screen.value !== 'graph') return
    if (!neighborhoods.value[`${visit.page_id}:${direction.value}`]) await loadNeighbors(visit)
  }
}
function activateVisit(visit) {
  if (blocked.value || pendingVisit.value) return
  currentVisitId.value = visit.id
  applyPage(visit)
}
function recordVisit(visit) {
  const normalized = {...visit, title:visit.page_title ?? visit.title}
  allVisits.value = [...allVisits.value, normalized]
  currentVisitId.value = normalized.id
  applyPage(normalized)
}
async function start(page) {
  if (blocked.value || pendingVisit.value) return
  saving.value = true; saveError.value = ''
  try {
    // Valider la page avant de modifier l'exploration affichée.
    let pageId = page.page_id
    if (!pageId) {
      const matches = await api(`/api/articles/suggest/?q=${encodeURIComponent(page.title)}&limit=8`)
      pageId = matches.results.find(item => item.title === page.title)?.page_id
      if (!pageId) throw new Error('Cet article est indisponible. Essayez la recherche.')
    }
    const valid = await api(`/api/graph/pages/${pageId}/`)
    let created = null
    let root
    if (user.value) {
      created = await api('/api/explorations/', {method:'POST',body:{page_id:valid.page_id}})
      const batch = await api(`/api/explorations/${created.id}/visits/`)
      root = batch.results.find(v => v.position === 1)
      if (!root) throw new Error('Visite initiale introuvable.')
    } else root = {...valid,id:`local-${++localVisitId}`,parent_id:null}
    resetGraph(); explorationId.value = created?.id ?? null; visitPosition.value = created ? 1 : 0
    screen.value = 'graph'; ++historyVersion; closeSearch(); query.value = ''; suggestions.value = []; recordVisit(root)
  } catch (error) {
    saveError.value = `${error.message} Si la connexion a été interrompue, consultez l’historique avant de recommencer : le parcours a peut-être été créé.`
  } finally { saving.value = false }
}
async function selectPage(page) {
  if (blocked.value || pendingVisit.value || selected.value?.page_id === page.page_id) return
  const ancestor = [...history.value].reverse().find(v => v.page_id === page.page_id)
  if (ancestor) { activateVisit(ancestor); return }
  if (blocked.value || pendingVisit.value || selected.value?.page_id === page.page_id) return
  if (explorationId.value) {
    pendingVisit.value = {page:{...page}, exploration:explorationId.value, position:visitPosition.value + 1, parent_id:currentVisitId.value}
    await retryVisit()
  } else recordVisit({...page,id:`local-${++localVisitId}`,parent_id:currentVisitId.value})
}
async function retryVisit() {
  if (saving.value || !pendingVisit.value) return
  const pending = pendingVisit.value; saving.value = true; saveError.value = ''
  try {
    const saved = await api(`/api/explorations/${pending.exploration}/visits/`, {method:'POST',body:{page_id:pending.page.page_id,position:pending.position,parent_id:pending.parent_id}})
    visitPosition.value = saved.position; pendingVisit.value = null
    recordVisit(saved)
  } catch (error) { saveError.value = `${error.message} La navigation est suspendue pour préserver l’ordre des visites.` }
  finally { saving.value = false }
}
function navigateGraph(page) { if (visibleGraph.value.navigable.has(page.page_id)) selectPage(page) }
function followArticle(data) {
  if (blocked.value || pendingVisit.value || !selected.value || data.source_id !== selected.value.page_id) return
  const page = data.node, edge = data.edge
  if (edge.source !== data.source_id || edge.target !== page.page_id || edge.type !== 'LINKS_TO') return
  selectPage(page)
}
async function showHistory(inAccount = false) {
  if (gameNavigationLocked.value) return
  if (!user.value || blocked.value) return
  closeSearch(); accountMenuOpen.value = false
  graphController?.abort(); ++graphVersion; busy.value = false
  screen.value = inAccount === true ? 'account' : 'history'; detail.value = null; visits.value = []; journeys.value = []; journeysNext.value = null
  const version = ++historyVersion; historyBusy.value = true; historyError.value = ''
  try { const data = await api('/api/explorations/'); if (version === historyVersion) {journeys.value = data.results; journeysNext.value = paginationPath(data.next)} }
  catch (error) { if (version === historyVersion) historyError.value = error.message }
  finally { if (version === historyVersion) historyBusy.value = false }
}
async function moreJourneys() {
  if (historyBusy.value || !journeysNext.value) return
  const version = historyVersion; historyBusy.value = true; historyError.value = ''
  try { const data = await api(journeysNext.value); if (version === historyVersion) {journeys.value.push(...data.results); journeysNext.value = paginationPath(data.next)} }
  catch(error) {if(version === historyVersion) historyError.value = error.message}
  finally {if(version === historyVersion) historyBusy.value = false}
}
async function openJourney(item) {
  const version = ++historyVersion; historyBusy.value = true; historyError.value = ''; detail.value = null; visits.value = []; visitsNext.value = null
  try {
    const [info, data] = await Promise.all([api(`/api/explorations/${item.id}/`),api(`/api/explorations/${item.id}/visits/`)])
    if (version === historyVersion) {detail.value = info; visits.value = data.results; visitsNext.value = paginationPath(data.next)}
  } catch(error) {if(version === historyVersion) historyError.value = error.message}
  finally {if(version === historyVersion) historyBusy.value = false}
}
async function moreVisits() {
  if(historyBusy.value || !visitsNext.value) return
  const version = historyVersion; historyBusy.value = true; historyError.value = ''
  try {const data = await api(visitsNext.value); if(version === historyVersion) {visits.value.push(...data.results); visitsNext.value = paginationPath(data.next)}}
  catch(error) {if(version === historyVersion) historyError.value = error.message}
  finally {if(version === historyVersion) historyBusy.value = false}
}
async function resume(item, targetVisit = null) {
  if(blocked.value) return
  saving.value = true; historyError.value = ''
  try {
    const info = await api(`/api/explorations/${item.id}/`)
    const restored = []
    let next = `/api/explorations/${info.id}/visits/`
    while (next) {
      const batch = await api(next); restored.push(...batch.results)
      next = paginationPath(batch.next)
    }
    const target = restored.find(v => v.id === (targetVisit?.id ?? info.last_visit?.id))
    if (!target) throw new Error('Visite introuvable.')
    const page = await api(`/api/graph/pages/${target.page_id}/`)
    resetGraph(); pendingVisit.value = null; saveError.value = ''; explorationId.value = info.id
    visitPosition.value = restored.reduce((maximum,v) => Math.max(maximum,v.position),0)
    allVisits.value = restored.map(v => ({...v,title:v.page_title}))
    currentVisitId.value = target.id
    query.value = ''; screen.value = 'graph'; ++historyVersion
    applyPage(page)
  } catch(error) {historyError.value = error.message}
  finally {saving.value = false}
}
watch(() => history.value.length, async () => {
  await nextTick()
  const list = journeyList.value
  if (list && window.matchMedia('(max-width: 650px)').matches) {
    list.scrollLeft = list.scrollWidth
  }
})
watch(direction, () => {graphController?.abort(); ++graphVersion; busy.value = false; graphError.value = ''; if(selected.value) loadWindow()})
watch([home, () => user.value?.id], loadRecentJourney)
watch([screen, () => user.value?.id], () => { accountMenuOpen.value = false })
onMounted(() => {
  loadSession()
  window.addEventListener('hashchange', syncLegalRoute)
  document.addEventListener('pointerdown', dismissAccountMenu, true)
  document.addEventListener('focusin', dismissAccountMenu)
  document.addEventListener('pointerdown', dismissSearch)
  document.addEventListener('focusin', dismissSearch)
})
onBeforeUnmount(() => {window.removeEventListener('hashchange', syncLegalRoute);document.removeEventListener('pointerdown', dismissAccountMenu, true); document.removeEventListener('focusin', dismissAccountMenu);document.removeEventListener('pointerdown', dismissSearch); document.removeEventListener('focusin', dismissSearch); clearTimeout(timer); searchController?.abort(); graphController?.abort(); ++historyVersion; ++recentVersion})
</script>

<template>
  <EmailChangeConfirmation
    v-if="emailChangeRoute.active"
    :key="emailChangeRoute.token"
    :token="emailChangeRoute.token"
    :user="user"
    :session-ready="sessionReady"
    @login="openAuth"
  />

  <PasswordReset
    v-else-if="passwordResetRoute.active"
    :key="passwordResetRoute.uid + ':' + passwordResetRoute.token"
    :uid="passwordResetRoute.uid"
    :token="passwordResetRoute.token"
  />

  <EmailVerification
    v-else-if="verificationRoute.active"
    :key="verificationRoute.token"
    :token="verificationRoute.token"
  />

  <LegalPage
    v-else-if="legalPage"
    :page="legalPage"
  />
  <main v-else class="app-shell" :class="{'is-home': home, 'is-exploring': screen === 'graph' && !!selected}">
    <header class="topbar" :class="{'search-expanded': searchExpanded, 'is-game-header': ['games', 'history', 'statistics', 'account'].includes(screen)}">
      <a class="wordmark" href="/" :aria-disabled="gameNavigationLocked || undefined" @click.prevent="goHome">Wikipath</a>
      <div v-if="!home && screen === 'graph'" ref="headerSearch" class="search header-search" @focusin="openSearch('header')" @keydown.esc.prevent="escapeSearch">
        <button class="mobile-search-trigger" type="button" aria-label="Rechercher un article" @click="openSearch('header'); nextTick(() => headerInput?.focus())"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg></button>
        <label class="sr-only" for="search">Rechercher une page Wikipédia</label>
        <div class="search-field" @click="openSearch('header'); headerInput?.focus()"><span aria-hidden="true">⌕</span><input ref="headerInput" id="search" @click="openSearch('header')" v-model="query" type="search" autocomplete="off" placeholder="Rechercher une page Wikipédia…" /></div>
        <div v-if="activeSearch === 'header' && query.trim().length >= 3" class="suggestions">
          <p v-if="searching" role="status">Recherche…</p><p v-else-if="searchError" role="alert">{{ searchError }}</p>
          <template v-else><button v-for="item in suggestions" :key="item.page_id" :disabled="blocked || !!pendingVisit" @click="start(item)">{{ item.title }} <span aria-hidden="true">↗</span></button><p v-if="!suggestions.length">Aucune page trouvée.</p></template>
        </div>
      </div>
      <span v-if="screen === 'account'" class="game-header-label">Mon espace</span>
      <span v-if="screen === 'history'" class="game-header-label">Historique</span>
      <span v-if="screen === 'statistics'" class="game-header-label">Statistiques</span>
      <span v-if="screen === 'games'" class="game-header-label" :title="gameHeaderLabel">{{ gameHeaderLabel }}</span>
      <button v-if="screen === 'games' && gameMode" type="button" class="wiki-link game-header-menu" :disabled="gameNavigationLocked || blocked" @click="returnToGameMenu">Modes de jeu</button>
      <nav
        ref="accountMenu"
        class="account-actions"
        aria-label="Compte"
        @keydown.esc.stop.prevent="closeAccountMenu"
      >
        <template v-if="user">

          <button
            ref="accountToggle"
            type="button"
            class="account-toggle"
            :class="{ 'is-open': accountMenuOpen }"
            :aria-label="'Compte de ' + user.username"
            :disabled="blocked"
            :aria-expanded="accountMenuOpen"
            :aria-controls="accountMenuOpen ? 'account-dropdown' : undefined"
            @click="accountMenuOpen = !accountMenuOpen"
          >
            <svg
              class="account-toggle-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              stroke-width="1.5"
              aria-hidden="true"
            >
              <circle cx="12" cy="8" r="4"/>
              <path d="M4 21v-2a8 8 0 0 1 16 0v2"/>
            </svg>

            <span
              class="account-username"
              :title="user.username"
            >
              {{ user.username }}
            </span>
          </button>

          <div
            v-if="accountMenuOpen"
            id="account-dropdown"
            class="account-dropdown account-dropdown--refined"
          >

            <div class="account-dropdown-heading">
              <span class="account-dropdown-username">
                {{ user.username }}
              </span>

              <span class="account-dropdown-caption">
                Compte personnel
              </span>
            </div>

            <div class="account-dropdown-group">

              <button
                type="button"
                :class="{
                  'is-current':
                    screen === 'account' &&
                    accountSection === 'overview'
                }"
                :disabled="blocked || !!pendingVisit || gameNavigationLocked"
                @click="showAccount()"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <circle cx="12" cy="8" r="4"/>
                  <path d="M4 21v-2a8 8 0 0 1 16 0v2"/>
                </svg>

                <span>Mon espace personnel</span>
              </button>

              <button
                type="button"
                :disabled="blocked || !!pendingVisit || gameNavigationLocked"
                @click="showGames"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M7 7h10a4 4 0 0 1 4 3l1 5a3 3 0 0 1-5 3l-3-3h-4l-3 3a3 3 0 0 1-5-3l1-5a4 4 0 0 1 4-3Z"/>
                  <path d="M7 10v5m-2.5-2.5h5"/>
                  <path d="M16 11h.01M19 14h.01"/>
                </svg>

                <span>Jouer</span>
              </button>

            </div>

            <div class="account-dropdown-group">

              <button
                type="button"
                :class="{
                  'is-current':
                    screen === 'account' &&
                    accountSection === 'explorations'
                }"
                :disabled="blocked || gameNavigationLocked"
                @click="
                  closeAccountMenu();
                  pendingVisit
                    ? showHistory()
                    : showAccount('explorations')
                "
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <circle cx="12" cy="12" r="9"/>
                  <path d="m15.5 8.5-2 5-5 2 2-5 5-2Z"/>
                </svg>

                <span>Mes explorations</span>
              </button>

              <button
                type="button"
                :class="{
                  'is-current':
                    screen === 'account' &&
                    accountSection === 'games'
                }"
                :disabled="blocked || !!pendingVisit || gameNavigationLocked"
                @click="showAccount('games')"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M5 22V3m0 1c5-5 9 5 15 0v12c-6 5-10-5-15 0"/>
                </svg>

                <span>Mes parties</span>
              </button>

              <button
                type="button"
                :class="{
                  'is-current':
                    screen === 'account' &&
                    accountSection === 'statistics'
                }"
                :disabled="blocked || !!pendingVisit || gameNavigationLocked"
                @click="showAccount('statistics')"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M4 3v17h17M8 16v-5m5 5V7m5 9V4"/>
                </svg>

                <span>Mes statistiques</span>
              </button>

            </div>

            <div class="account-dropdown-group">

              <button
                type="button"
                :class="{
                  'is-current':
                    screen === 'account' &&
                    accountSection === 'settings'
                }"
                :disabled="blocked || !!pendingVisit || gameNavigationLocked"
                @click="showAccount('settings')"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M4 6h16M4 12h16M4 18h16"/>
                  <circle cx="8" cy="6" r="2" fill="white"/>
                  <circle cx="16" cy="12" r="2" fill="white"/>
                  <circle cx="10" cy="18" r="2" fill="white"/>
                </svg>

                <span>Paramètres</span>
              </button>

            </div>

            <div class="account-dropdown-group account-dropdown-footer">

              <button
                type="button"
                :disabled="blocked || !!pendingVisit || gameNavigationLocked"
                @click="closeAccountMenu(); signOut()"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M10 4H4v16h6M9 12h12m-5-5 5 5-5 5"/>
                </svg>

                <span>Se déconnecter</span>
              </button>

            </div>

          </div>

        </template>

        <button
          v-else
          type="button"
          :disabled="!sessionReady || authBusy"
          @click="openAuth"
        >
          {{ sessionReady ? 'Se connecter' : 'Connexion…' }}
        </button>
      </nav>
    </header>
    <div v-if="accountError" class="app-notice" role="alert">{{ accountError }} <button @click="loadSession">Réessayer</button></div>
    <div v-if="saveError" class="app-notice" role="alert">{{ saveError }} <template v-if="pendingVisit"><button :disabled="saving" @click="retryVisit">Réessayer l’enregistrement</button><button :disabled="saving" @click="showHistory">Ouvrir l’historique pour reprendre</button><button :disabled="saving" @click="openAuth">Se reconnecter</button></template></div>
    <div v-if="pageVisitError" class="app-notice" role="alert">{{ pageVisitError }} <button :disabled="pageVisitSending" @click="flushPageVisits">Réessayer le comptage</button></div>
    <div v-if="saving" class="app-notice" role="status">Enregistrement / chargement du parcours…</div>

    <AccountLayout
      v-if="screen === 'account' && user"
      :active="accountSection"
      :blocked="blocked || !!pendingVisit"
      @navigate="navigateAccount"
      @back="leaveAccount"
    >
      <AccountOverview
        v-if="accountSection === 'overview'"
        :key="user.id"
        :user="user"
        :blocked="blocked || !!pendingVisit"
        @navigate="navigateAccount"
        @open-exploration="openAccountExploration"
        @open-game="openAccountGame"
        @home="goHome"
        @play="showGames"
      />

      <HistoryPage
        v-else-if="accountSection === 'explorations'"
        :journeys="journeys"
        :detail="detail"
        :visits="visits"
        :has-more-journeys="!!journeysNext"
        :has-more-visits="!!visitsNext"
        :busy="historyBusy"
        :blocked="blocked"
        :error="historyError"
        :has-selection="!!selected"
        :embedded="true"
        @back="navigateAccount('overview')"
        @list="showHistory(true)"
        @open="openJourney"
        @more-journeys="moreJourneys"
        @more-visits="moreVisits"
        @resume="resume(detail, $event)"
      />

      <PageStatistics
        v-else-if="accountSection === 'statistics'"
        :user="user"
        :personal-only="true"
        @back="navigateAccount('overview')"
        @login="openAuth"
      />

      <AccountGames
        v-else-if="accountSection === 'games'"
        :key="user.id"
        :initial-game-id="accountGameId"
        :blocked="blocked || !!pendingVisit"
        @play="showGames"
      />

      <AccountSettings
        v-else-if="accountSection === 'settings'"
        :key="user.id"
        :user="user"
        :blocked="blocked"
        @user-updated="updateAccountUser"
        @sign-out="signOut"
        @working="accountSettingsWorking = $event"
      />
    </AccountLayout>

    <GameHub v-if="screen === 'games'" ref="gameHub" :key="user?.id ?? 'anonymous'" :user="user" @mode-change="gameMode = $event" @working="gameWorking = $event" @login="openAuth" @back="leaveStatistics" />

    <PageStatistics v-if="screen === 'statistics'" :user="user" :has-selection="!!selected" @back="leaveStatistics" @login="openAuth" />

    <HistoryPage
      v-if="screen === 'history'"
      :journeys="journeys"
      :detail="detail"
      :visits="visits"
      :has-more-journeys="!!journeysNext"
      :has-more-visits="!!visitsNext"
      :busy="historyBusy"
      :blocked="blocked"
      :error="historyError"
      :has-selection="!!selected"
      @back="leaveStatistics"
      @list="showHistory"
      @open="openJourney"
      @more-journeys="moreJourneys"
      @more-visits="moreVisits"
      @resume="resume(detail, $event)"
    />

    <div v-if="screen === 'graph'" class="workspace" :style="{'--reader-height': selected && !readingMode ? readerLayout.height + 'px' : '0px'}" :class="{'home-workspace': home, 'reading-mode':readingMode}">
      <aside v-if="selected" class="journey" :class="{'is-collapsed':journeyCollapsed}" aria-label="Parcours actuel"><h2><button class="journey-toggle" type="button" :aria-expanded="!journeyCollapsed" aria-controls="desktop-journey" :aria-label="journeyCollapsed ? 'Déplier le parcours' : 'Replier le parcours'" @click="journeyCollapsed = !journeyCollapsed"><span>Parcours</span><span aria-hidden="true">{{ journeyCollapsed ? '›' : '‹' }}</span></button></h2><p v-if="!history.length" class="muted">Votre exploration commence ici.</p>
        <nav class="mobile-journey-bar" aria-label="Parcours actuel">
          <button type="button" class="mobile-parent" :disabled="!parentVisit || blocked || !!pendingVisit" :aria-label="parentVisit ? 'Revenir à ' + parentVisit.title : 'Aucune étape précédente'" @click="backToParent"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="m10 5-7 7 7 7M3 12h18"/></svg></button>
          <span class="mobile-current-title" :title="selected.title">{{ selected.title }}</span>
          <button type="button" class="mobile-tree" :aria-label="'Voir le parcours complet, ' + allVisits.length + ' visites'" @click="journeyDialog.showModal()"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><circle cx="6" cy="4" r="2"/><circle cx="6" cy="20" r="2"/><circle cx="18" cy="8" r="2"/><path d="M6 6v12m0-6h6a6 6 0 0 0 6-2"/></svg></button>
        </nav>
        <div id="desktop-journey" class="desktop-journey-tree" data-journey-scroll tabindex="0" aria-label="Défilement du parcours"><JourneyTree :compact="journeyCollapsed" :visits="allVisits" :current-id="currentVisitId" :disabled="blocked || !!pendingVisit" @select="activateVisit" /></div>

      </aside>
      <section v-if="!readingMode" class="explorer" aria-label="Exploration du graphe"><div class="graph-area">
        <GraphView v-if="screen === 'graph' && selected" ref="graph" :layout-key="journeyCollapsed" :nodes="visibleGraph.nodes" :edges="visibleGraph.edges" :selected="selected?.page_id" @select="navigateGraph" />
        <HomePage
          v-if="!selected"
          ref="homePage"
          v-model:query="query"
          :search-open="activeSearch === 'home'"
          :suggestions="suggestions"
          :searching="searching"
          :search-error="searchError"
          :blocked="blocked"
          :pending-visit="!!pendingVisit"
          :has-user="!!user"
          :recent-busy="recentBusy"
          :recent-journey="recentJourney"
          :recent-error="recentError"
          :history-error="historyError"
          :date="date"
          @open-search="openSearch('home')"
          @close-search="closeSearch"
          @start="start"
          @show-games="showGames"
          @show-statistics="showStatistics"
          @resume="resume"
          @retry-recent="loadRecentJourney"
        />
        <div v-if="selected" class="graph-toolbar"><span class="neighbor-counter" role="status">{{ visibleGraph.navigable.size.toLocaleString('fr-FR') }} / {{ pageProgress?.total_neighbors == null ? '…' : pageProgress.total_neighbors.toLocaleString('fr-FR') }} voisins</span><button class="load-neighbors-button" :aria-label="busy ? 'Chargement des voisins' : 'Charger 20 voisins supplémentaires'" :disabled="busy || pageProgress?.has_more === false || pageProgress?.capped" @click="loadNeighbors()"><span class="desktop-control-label">{{ busy ? 'Chargement…' : pageProgress?.capped ? 'Limite de 80 voisins chargés' : pageProgress?.has_more === false ? 'Tous les voisins chargés' : pageProgress ? 'Charger 20 de plus' : 'Charger les voisins' }}</span><span class="mobile-control-label">{{ busy ? '…' : pageProgress?.has_more === false || pageProgress?.capped ? '✓' : '+20' }}</span></button><button class="recenter-button" aria-label="Recentrer sur la page courante" @click="graph?.fit()"><span class="desktop-control-label">Recentrer</span><svg class="mobile-control-label" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 1v5m0 12v5M1 12h5m12 0h5"/></svg></button></div>
        <div v-if="graphError" class="graph-error" role="alert">{{ graphError }} <button @click="loadNeighbors()">Réessayer</button></div>
        <div v-if="selected" class="graph-caption"><span>{{ visibleGraph.nodes.length }} pages visibles · {{ visibleGraph.edges.length }} liens</span><span>Cliquez sur une page voisine pour continuer. · Glissez pour déplacer, faites défiler pour zoomer.</span></div>
      </div><div v-if="selected" class="reader-space" :style="{height:readerLayout.height+'px'}" aria-hidden="true"></div></section>
      <ArticlePanel v-if="selected" :page="selected" :fullscreen="readingMode" @fullscreen="setReadingMode" @follow="followArticle" @layout="readerLayout = $event" />
    </div>

    <dialog ref="journeyDialog" class="journey-tree-dialog" data-journey-scroll aria-labelledby="journey-tree-title">
      <header><h2 id="journey-tree-title">Votre parcours</h2><button type="button" aria-label="Fermer le parcours" @click="journeyDialog.close()">Fermer</button></header>
      <p class="muted">Choisissez une visite pour revenir à cette étape.</p>
      <JourneyTree :visits="allVisits" :current-id="currentVisitId" :disabled="blocked || !!pendingVisit" @select="chooseTreeVisit" />
    </dialog>



  </main>

    <dialog
      ref="authDialog"
      class="account-dialog"
      aria-labelledby="auth-title"
      @cancel.prevent="closeAuth"
    >
      <div class="account-dialog-heading">
        <h2 id="auth-title">
          {{
            {
              login: 'Se connecter',
              register: 'Créer un compte',
              pending: 'Vérification de votre adresse',
              forgot: 'Mot de passe oublié'
            }[authMode]
          }}
        </h2>

        <button
          type="button"
          :disabled="authBusy"
          aria-label="Fermer"
          @click="closeAuth"
        >
          ×
        </button>
      </div>

      <form @submit.prevent="submitAuth">
        <fieldset :disabled="authBusy">

          <template v-if="['login', 'register'].includes(authMode)">
            <label for="username">
              {{
                authMode === 'login'
                  ? 'Pseudonyme ou adresse e-mail'
                  : 'Pseudonyme'
              }}
            </label>

            <input
              id="username"
              v-model="username"
              autocomplete="username"
              :maxlength="authMode === 'login' ? 254 : 150"
              :placeholder="authMode === 'login' ? 'Pseudonyme ou e-mail' : ''"
              required
            />
          </template>

          <template v-if="authMode !== 'login'">
            <label for="account-email">
              Adresse e-mail
            </label>

            <input
              id="account-email"
              v-model="email"
              type="email"
              autocomplete="email"
              maxlength="254"
              required
            />

            <p v-if="authMode === 'register'" class="muted">
              Votre adresse e-mail ne sera pas affichée publiquement.
            </p>
          </template>

          <template v-if="['login', 'register'].includes(authMode)">
            <label for="password">Mot de passe</label>

            <input
              id="password"
              v-model="password"
              type="password"
              :autocomplete="
                authMode === 'login'
                  ? 'current-password'
                  : 'new-password'
              "
              maxlength="128"
              :minlength="authMode === 'register' ? 12 : undefined"
              required
            />
          </template>

          <template v-if="authMode === 'register'">
            <p class="muted">
              Au moins 12 caractères, sans mot de passe courant
              ni uniquement des chiffres.
            </p>

            <label for="confirmation">
              Confirmer le mot de passe
            </label>

            <input
              id="confirmation"
              v-model="confirmation"
              type="password"
              autocomplete="new-password"
              maxlength="128"
              required
            />

            <label class="auth-terms">
              <input
                v-model="termsAccepted"
                type="checkbox"
                required
              />

              <span>
                J’accepte les
                <a
                  href="/#/conditions-utilisation"
                  target="_blank"
                  rel="noopener"
                >
                  conditions d’utilisation
                </a>
                et reconnais avoir pris connaissance de la
                <a
                  href="/#/confidentialite"
                  target="_blank"
                  rel="noopener"
                >
                  politique de confidentialité
                </a>.
              </span>
            </label>
          </template>

          <template v-if="authMode === 'pending'">
            <p>
              Consultez votre boîte de réception pour activer
              votre compte. Pensez également à vérifier vos
              courriers indésirables.
            </p>
          </template>

          <p v-if="authMode === 'forgot'" class="muted">
            Renseignez l’adresse e-mail associée à votre compte.
            Un lien de réinitialisation vous permettra de choisir
            un nouveau mot de passe.
          </p>

          <p
            v-if="authNotice"
            class="auth-notice"
            role="status"
          >
            {{ authNotice }}
          </p>

          <p
            v-if="authError"
            class="auth-error"
            role="alert"
          >
            {{ authError }}
          </p>

          <button class="account-submit" type="submit">
            {{
              authBusy
                ? 'Veuillez patienter…'
                : {
                    login: 'Se connecter',
                    register: 'Créer mon compte',
                    pending: 'Renvoyer le lien',
                    forgot: 'Envoyer un lien'
                  }[authMode]
            }}
          </button>

          <button
            v-if="authMode === 'login'"
            class="account-switch"
            type="button"
            @click="switchAuth('forgot')"
          >
            Mot de passe oublié ?
          </button>

          <button
            v-if="authMode === 'login'"
            class="account-switch"
            type="button"
            @click="switchAuth('register')"
          >
            Pas encore de compte ? S’inscrire
          </button>

          <button
            v-if="authMode !== 'login'"
            class="account-switch"
            type="button"
            @click="switchAuth('login')"
          >
            Revenir à la connexion
          </button>

        </fieldset>
      </form>
    </dialog>
</template>


<style scoped>
.workspace.reading-mode{overflow:hidden;padding-bottom:16px}
.workspace.reading-mode>.reader-panel{position:relative;inset:auto;flex:1;min-width:0;min-height:0;height:100%;max-height:100%;border:1px solid #a2a9b1;box-shadow:none;z-index:auto}
.workspace.reading-mode>.journey{margin-bottom:0}
@media(max-width:650px){
 .workspace.reading-mode>.reader-panel{height:0;flex:1;min-height:0}
}

.workspace{min-width:0}
.journey{min-width:0}
.desktop-journey-tree{min-width:0;overflow-x:hidden;overflow-y:auto;overscroll-behavior:contain;scrollbar-gutter:stable;padding:8px 0}
.desktop-journey-tree,.journey-tree-dialog{scrollbar-width:thin;scrollbar-color:#c8ccd1 transparent}
.desktop-journey-tree:hover,.desktop-journey-tree:focus-within,.journey-tree-dialog:hover{scrollbar-color:#72777d transparent}
.desktop-journey-tree::-webkit-scrollbar,.journey-tree-dialog::-webkit-scrollbar{width:6px}
.desktop-journey-tree::-webkit-scrollbar-thumb,.journey-tree-dialog::-webkit-scrollbar-thumb{background:#c8ccd1;border-radius:8px}
.journey-tree-dialog{overflow-x:hidden}
@media(min-width:651px){
 .workspace>.journey{position:relative;flex:0 0 320px;width:320px;max-width:36%;display:flex;flex-direction:column;overflow:hidden;margin:0 0 calc(var(--reader-height,0px) + 16px);padding:0 8px 0 0;min-height:0;background:#fff}
 .workspace>.explorer{flex:1;min-width:0}
 .workspace>.journey.is-collapsed{flex-basis:96px;width:96px}
 .journey .journey-toggle{position:static;display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;padding:8px 0;border:0;background:white;font:inherit;color:inherit;text-align:left}
 .journey.is-collapsed .journey-toggle{font-size:14px}
 .journey .journey-toggle:hover{color:#54595d}
 .journey .journey-toggle>span:last-child{font:24px/1 Arial,sans-serif}

 .journey>h2{flex-shrink:0;margin:8px 0 16px}
 .journey>.desktop-journey-tree{flex:1;min-height:0}
 .desktop-journey-tree:focus-visible{outline-offset:-2px}
}

.journey .mobile-journey-trail,.journey .open-journey-tree{display:none}
.journey-tree-dialog{width:min(540px,calc(100vw - 24px));max-height:85dvh;overflow:auto;padding:20px;border:1px solid #202122;color:#202122;background:#fff}
.journey-tree-dialog::backdrop{background:#0006}
.journey-tree-dialog header{display:flex;align-items:center;justify-content:space-between;gap:12px}
.journey-tree-dialog h2{font:normal 24px Georgia,'Times New Roman',serif;margin:0}

@media(max-width:650px){
 .journey .desktop-journey-tree{display:none}
 .journey .mobile-journey-trail{display:flex}
 .journey .open-journey-tree{display:block;position:static;width:auto;padding:7px 10px;margin:8px 0;border:1px solid #a2a9b1;font:12px Arial,Helvetica,sans-serif;background:#fff}
}
</style>


<style src="./home.css"></style>

<style src="./mobile.css"></style>


<style scoped>
.app-shell .topbar.is-game-header .wordmark {
  min-width: 0;
  flex-shrink: 0;
}
.app-shell .topbar.is-game-header .game-header-label {
  flex: 1 1 auto;
  min-width: 0;
  padding-left: 20px;
  border-left: 1px solid var(--wiki-color-border, #c8ccd1);
  font-size: 15px;
  line-height: 1.5;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.app-shell .topbar.is-game-header .game-header-menu {
  flex-shrink: 0;
  min-height: 44px;
  padding: 4px 0;
  white-space: nowrap;
}
.app-shell .topbar.is-game-header .account-actions {
  margin-left: 0;
  flex-shrink: 0;
}
.app-shell .topbar.is-game-header .wordmark[aria-disabled="true"] {
  cursor: default;
  opacity: .6;
}
@media (max-width: 650px) {
  .app-shell .topbar.is-game-header { gap: 8px; }
  .app-shell .topbar.is-game-header .game-header-label {
    padding-left: 8px;
    font-size: 12px;
    white-space: normal;
    overflow-wrap: normal;
  }
  .app-shell .topbar.is-game-header .game-header-menu {
    font-size: 12px;
    white-space: normal;
    text-align: center;
    max-width: 58px;
  }
}
@media (max-width: 360px) {
  .app-shell .topbar.is-game-header { gap: 5px; }
  .app-shell .topbar.is-game-header .game-header-label { padding-left: 5px; font-size: 11px; }
  .app-shell .topbar.is-game-header .game-header-menu { font-size: 11px; max-width: 48px; }
}

.account-dialog .auth-terms {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin: 14px 0;
  font-size: 13px;
  font-weight: normal;
  line-height: 1.5;
}

.account-dialog .auth-terms input[type="checkbox"] {
  flex: 0 0 auto;
  width: 16px;
  height: 16px;
  margin: 2px 0 0;
  accent-color: #0645ad;
}

.account-dialog .auth-terms a {
  color: #0645ad;
}

.account-dialog .auth-notice {
  padding: 12px;
  border: 1px solid #c8ccd1;
  background: #f8f9fa;
  color: #202122;
  font-size: 14px;
  line-height: 1.5;
}
</style>
