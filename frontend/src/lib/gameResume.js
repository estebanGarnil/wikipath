export const finishedGame = data => ['finished', 'cancelled'].includes(data?.game?.status)
export async function findResumableGame(mode, userId, storage, request) {
  if (!userId) return null
  const key = `wikipath-${mode}-v1:${userId}`
  let saved
  try { saved = JSON.parse(storage.getItem(key) || 'null') } catch { return null }
  if (!saved?.gameId && !saved?.pending) return null
  const id = saved.gameId || saved.pending?.body?.game_id
  if (!id) return { pending: true }
  try {
    const data = await request(`/api/games/${mode === 'solo' ? 'solo' : 'duels'}/${id}/${mode === 'duel' ? 'state/' : ''}`)
    if (finishedGame(data)) { storage.removeItem(key); return null }
    return { pending: !!saved.pending, title: `${data.game.rules_snapshot.start_page_title} → ${data.game.rules_snapshot.target_page_title}` }
  } catch (error) {
    if (error.status === 404) { storage.removeItem(key); return null }
    // A network failure must not erase a running game or an uncertain action.
    return { pending: !!saved.pending, uncertain: true }
  }
}
