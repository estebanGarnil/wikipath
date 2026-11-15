export function isDuelTerminal(state) {
  return ['finished', 'cancelled'].includes(state?.game?.status)
}
// remaining_ms excludes the pre-start countdown on the server.
export function duelClock(state, elapsed) {
  if (!state || state.game.status !== 'running') return { startsIn: 0, remaining: 0 }
  const delay = Math.max(0, state.starts_in_ms || 0)
  const delta = Math.max(0, elapsed)
  return {
    startsIn: Math.max(0, delay - delta),
    remaining: Math.max(0, state.remaining_ms - Math.max(0, delta - delay)),
  }
}
export function duelOutcome(state) {
  if (state?.game.status === 'cancelled') return 'Duel annulé'
  return ({ succeeded:'Victoire !', won_forfeit:'Victoire par forfait', lost:'Votre adversaire a gagné', timed_out:'Temps écoulé · aucun vainqueur', abandoned:'Vous avez abandonné' })[state?.participant?.status] || 'Duel terminé'
}
