import test from 'node:test'
import assert from 'node:assert/strict'
import { eventId, traversalEvent } from './traversals.js'

test('identifiant UUID v4 utilisable même sans randomUUID', () => {
  const ids = Array.from({length:100}, eventId)
  assert.equal(new Set(ids).size, 100)
  for (const id of ids) assert.match(id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
})
test('pas de passage pour une exploration locale ou la page courante', () => {
  assert.equal(traversalEvent(null, 'x', 1, 3, 7), null)
  assert.equal(traversalEvent({id:1}, null, 1, 3, 7), null)
  assert.equal(traversalEvent({id:1}, 'x', 'local-1', 3, 7), null)
  assert.equal(traversalEvent({id:1}, 'x', 1, 3, 3), null)
})
test('le passage capture le compte et la visite avant la navigation', () => {
  const first = traversalEvent({id:2}, 'x', 54, 3, 251)
  assert.equal(first.userId, 2)
  assert.equal(first.body.source_visit_id, 54)
  assert.equal(first.body.target_page_id, 251)
  const next = traversalEvent({id:2}, 'x', 54, 3, 251)
  assert.notEqual(next.body.event_id, first.body.event_id)
})
