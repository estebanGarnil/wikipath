import test from 'node:test'
import assert from 'node:assert/strict'
import { duelClock, duelOutcome, isDuelTerminal } from './duelState.js'
const running = {game:{status:'running'},starts_in_ms:3000,remaining_ms:300000}
test('countdown does not consume the playing time', () => {
  assert.deepEqual(duelClock(running,2000),{startsIn:1000,remaining:300000})
  assert.deepEqual(duelClock(running,4000),{startsIn:0,remaining:299000})
})
test('reconnected running game uses remaining time and clamps expiry', () => {
  assert.deepEqual(duelClock({...running,starts_in_ms:0,remaining_ms:1200},500),{startsIn:0,remaining:700})
  assert.deepEqual(duelClock(running,400000),{startsIn:0,remaining:0})
})
test('cancelled countdown is not an abandonment victory', () => {
  const s={game:{status:'cancelled'},participant:{status:'abandoned'}}
  assert.equal(duelOutcome(s),'Duel annulé')
  assert.equal(isDuelTerminal(s),true)
})
test('forfeit and reaching the target have distinct outcomes', () => {
  assert.equal(duelOutcome({game:{status:'finished'},participant:{status:'won_forfeit'}}),'Victoire par forfait')
  assert.equal(duelOutcome({game:{status:'finished'},participant:{status:'succeeded'}}),'Victoire !')
  assert.equal(isDuelTerminal(running),false)
})
