// getRandomValues also works on HTTP phone connections without randomUUID.
export function eventId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 15) | 64
  bytes[8] = (bytes[8] & 63) | 128
  const hex = [...bytes].map(b => b.toString(16).padStart(2, '0')).join('')
  return [hex.slice(0,8), hex.slice(8,12), hex.slice(12,16), hex.slice(16,20), hex.slice(20)].join('-')
}

export function pageVisitEvent(user, currentPageId, nextPageId) {
  if (!user || currentPageId === nextPageId || !Number.isSafeInteger(nextPageId) || nextPageId < 1) return null
  return {
    userId: user.id,
    body: {event_id: eventId(), page_id: nextPageId},
  }
}
