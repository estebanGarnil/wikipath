import test from 'node:test'
import assert from 'node:assert/strict'
import { pageVisitEvent } from './pageVisits.js'

test('première page issue de recherche ou reprise', () => {
  const event = pageVisitEvent({id:2}, undefined, 3)
  assert.equal(event.userId, 2)
  assert.equal(event.body.page_id, 3)
  assert.match(event.body.event_id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
})
test('aucun comptage anonyme ni doublon de page sélectionnée', () => {
  assert.equal(pageVisitEvent(null, 3, 7), null)
  assert.equal(pageVisitEvent({id:2}, 3, 3), null)
})
test('navigation et retour comptent deux événements distincts', () => {
  const go = pageVisitEvent({id:2}, 3, 7)
  const back = pageVisitEvent({id:2}, 7, 3)
  assert.equal(go.body.page_id, 7)
  assert.equal(back.body.page_id, 3)
  assert.notEqual(go.body.event_id, back.body.event_id)
})
test('nouvelle recherche identique après remise à zéro du graphe', () => {
  const a = pageVisitEvent({id:2}, null, 3)
  const b = pageVisitEvent({id:2}, null, 3)
  assert.notEqual(a.body.event_id, b.body.event_id)
})
test('identifiants de page invalides rejetés', () => {
  for (const id of [0, -1, NaN, undefined, '3', 1.5]) {
    assert.equal(pageVisitEvent({id:2}, null, id), null)
  }
})
