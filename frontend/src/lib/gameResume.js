
export const finishedGame = data =>
  ['finished', 'cancelled'].includes(data?.game?.status)

export async function findResumableGame(mode, userId, storage, request) {
  if (!userId) return null

  const key = `wikipath-${mode}-v1:${userId}`

  let saved

  try {
    saved = JSON.parse(storage.getItem(key) || 'null')
  } catch {
    return null
  }

  if (!saved?.gameId && !saved?.pending) return null

  const id = saved.gameId || saved.pending?.body?.game_id

  if (!id) return { pending: true }

  try {
    const data = await request(
      `/api/games/${mode === 'solo' ? 'solo' : 'duels'}/${id}/${mode === 'duel' ? 'state/' : ''}`
    )

    if (finishedGame(data)) {
      storage.removeItem(key)
      return null
    }

    const rules = data.game.rules_snapshot || {}

    const title = rules.start_page_title && rules.target_page_title
      ? `${rules.start_page_title} → ${rules.target_page_title}`
      : 'Salon de duel en attente'

    return {
      pending: !!saved.pending,
      title
    }

  } catch (error) {
    if (error.status === 404) {
      // Une création incertaine doit être réessayée
      // avec le même identifiant.
      if (
        saved.pending?.kind === 'create' ||
        saved.pending?.kind === 'start'
      ) {
        return {
          pending: true,
          uncertain: true
        }
      }

      storage.removeItem(key)
      return null
    }

    return {
      pending: !!saved.pending,
      uncertain: true
    }
  }
}
