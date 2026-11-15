import test from 'node:test'
import assert from 'node:assert/strict'
import {findResumableGame} from './gameResume.js'
function storage(saved,mode='solo') {
  const values=new Map([[`wikipath-${mode}-v1:1`,JSON.stringify(saved)]])
  return {getItem:k=>values.get(k),removeItem:k=>values.delete(k),values}
}
test('completed solo is removed from resume without deleting server results',async()=>{
  const store=storage({gameId:'old'})
  const result=await findResumableGame('solo',1,store,async url=>{
    assert.equal(url,'/api/games/solo/old/')
    return {game:{status:'finished'}}
  })
  assert.equal(result,null);assert.equal(store.values.size,0)
})
test('cancelled duel is not offered for resume',async()=>{
  const store=storage({gameId:'old'},'duel')
  assert.equal(await findResumableGame('duel',1,store,async()=>({game:{status:'cancelled'}})),null)
})
test('running game stays available by explicit resume',async()=>{
  const store=storage({gameId:'active'})
  const result=await findResumableGame('solo',1,store,async()=>({game:{status:'running',rules_snapshot:{start_page_title:'Apple',target_page_title:'Larry Page'}}}))
  assert.equal(result.title,'Apple → Larry Page');assert.equal(store.values.size,1)
})
test('network failure preserves pending action for retry',async()=>{
  const store=storage({gameId:'active',pending:{kind:'move'}})
  const result=await findResumableGame('solo',1,store,async()=>{throw new Error('offline')})
  assert.equal(result.uncertain,true);assert.equal(result.pending,true);assert.equal(store.values.size,1)
})
test('join with unknown room ID is preserved',async()=>{
  const store=storage({pending:{kind:'join',body:{invite_code:'ABC'}}},'duel')
  assert.deepEqual(await findResumableGame('duel',1,store,async()=>{throw new Error('must not fetch')}),{pending:true})
})
