import { eventId } from './pageVisits.js'
export function clockLabel(milliseconds) {
  const seconds = Math.max(0, Math.ceil(milliseconds / 1000))
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}
export function durationLabel(milliseconds) {
  return `${(milliseconds / 1000).toLocaleString('fr-FR', { maximumFractionDigits: 3 })} s`
}
export function moveBody(state, target, backTo = null, requestId = eventId()) {
  if (!state?.navigation?.can_move) throw new Error('La partie est terminée.')
  if (target === state.participant.current_page_id) throw new Error('Vous êtes déjà sur cette page.')
  if (backTo !== null && !state.navigation.path.slice(0, -1).some(step => step.position === backTo && step.page_id === target)) {
    throw new Error('Cette étape ne fait pas partie des ancêtres actuels.')
  }
  return { request_id: requestId, position: state.navigation.next_position,
    source_page_id: state.participant.current_page_id, target_page_id: target,
    kind: backTo === null ? 'link' : 'back', back_to_position: backTo }
}
export function gamePaginationPath(value) {
  if (!value) return null
  const url = new URL(value, 'http://local.invalid')
  if (!/^\/api\/games\/challenges\/[0-9a-f-]+\/leaderboard\/$/i.test(url.pathname)) throw new Error('Pagination invalide.')
  return url.pathname + url.search
}
