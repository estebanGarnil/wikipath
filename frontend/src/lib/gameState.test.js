import test from 'node:test'
import assert from 'node:assert/strict'
import { clockLabel, moveBody, gamePaginationPath } from './gameState.js'
const state = {participant:{current_page_id:1249},navigation:{can_move:true,next_position:4,path:[{position:0,page_id:63},{position:3,page_id:1249}]}}
test('clock rounds up, clamps expiration',()=>{assert.equal(clockLabel(300000),'5:00');assert.equal(clockLabel(1),'0:01');assert.equal(clockLabel(-100),'0:00')})
test('forward move uses action cursor, not visible path length',()=>{assert.deepEqual(moveBody(state,233075,null,'id'),{request_id:'id',position:4,source_page_id:1249,target_page_id:233075,kind:'link',back_to_position:null})})
test('back targets an occurrence of the current branch',()=>{assert.equal(moveBody(state,63,0,'id').kind,'back');assert.throws(()=>moveBody(state,63,1,'id'))})
test('finished games and same-page clicks are rejected',()=>{assert.throws(()=>moveBody({...state,navigation:{can_move:false}},63,null,'id'));assert.throws(()=>moveBody(state,1249,null,'id'))})
test('pagination accepts proxy hostname but only expected path',()=>{assert.equal(gamePaginationPath('http://backend:8000/api/games/challenges/ab-12/leaderboard/?page=2'),'/api/games/challenges/ab-12/leaderboard/?page=2');assert.throws(()=>gamePaginationPath('https://example.com/api/auth/logout/'))})
