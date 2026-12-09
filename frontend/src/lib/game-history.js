
const dateFormatter = new Intl.DateTimeFormat(
  'fr-FR',
  {
    dateStyle: 'medium',
    timeStyle: 'short',
  },
)

const numberFormatter = new Intl.NumberFormat('fr-FR')

export function formatGameDate(value) {
  if (!value) return '—'

  return dateFormatter.format(new Date(value))
}

export function formatGameNumber(value) {
  return value == null
    ? '—'
    : numberFormatter.format(value)
}

export function formatGameDuration(value) {
  if (value == null) return '—'

  const totalSeconds = Math.floor(value / 1000)

  const hours = Math.floor(totalSeconds / 3600)

  const minutes = Math.floor(
    (totalSeconds % 3600) / 60,
  )

  const seconds = totalSeconds % 60

  const milliseconds = String(
    value % 1000,
  ).padStart(3, '0')

  const parts = []

  if (hours > 0) {
    parts.push(`${hours} h`)
  }

  if (minutes > 0 || hours > 0) {
    parts.push(`${minutes} min`)
  }

  parts.push(`${seconds},${milliseconds} s`)

  return parts.join(' ')
}

export function gameRoute(game) {
  if (
    !game.start_page_title ||
    !game.target_page_title
  ) {
    return 'Parcours non révélé'
  }

  return (
    `${game.start_page_title} → ` +
    game.target_page_title
  )
}

export function gameResultClass(game) {
  if (game.game_status === 'cancelled') {
    return 'is-neutral'
  }

  switch (game.status) {
    case 'succeeded':
    case 'won_forfeit':
      return 'is-success'

    case 'lost':
    case 'timed_out':
      return 'is-failure'

    default:
      return 'is-neutral'
  }
}

export function historyPaginationPath(url) {
  if (!url) return null

  const parsed = new URL(
    url,
    window.location.origin,
  )

  if (
    !parsed.pathname.startsWith(
      '/api/games/history/',
    )
  ) {
    throw new Error(
      'Adresse de pagination invalide.',
    )
  }

  return parsed.pathname + parsed.search
}
