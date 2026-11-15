import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {parse,compileScript} from '@vue/compiler-sfc'
import {computed,ref,shallowRef,watch,effectScope} from 'vue'
import {duelClock,duelOutcome,isDuelTerminal} from './duelState.js'
import {clockLabel,durationLabel,moveBody} from './gameState.js'
import {branchGraph} from './branchGraph.js'
// Exercise the component's actual setup code with HTTP/WS and browser storage doubles.
const source=readFileSync(new URL('../components/DuelHub.vue',import.meta.url),'utf8')
const compiled=compileScript(parse(source).descriptor,{id:'duel-flow'}).content
  .replace(/^import .*$/gm,'').replace('export default','return')
const id='10000000-0000-4000-8000-000000000001'
function snapshot(status='waiting') {
  return {game:{id,status,invite_code:'A123456789BC',rules_snapshot:{start_page_id:63,start_page_title:'Apple',target_page_id:233075}},
    participant:{status:status==='finished'?'succeeded':status==='waiting'?'waiting':'playing',current_page_id:63,current_page_title:'Apple',move_count:0},
    participants:[{user_id:1,username:'Alice',is_ready:false}],
    navigation:{path:[{position:0,page_id:63,title:'Apple'}],next_position:1,can_move:status==='running'},remaining_ms:300000,starts_in_ms:0}
}
function harness(t,api,initial={}) {
  const scope=effectScope(), cleanup=[], sockets=[], timers=[]
  class Socket {
    static OPEN=1
    constructor(url){this.url=url;this.readyState=1;this.sent=[];sockets.push(this)}
    send(message){this.sent.push(JSON.parse(message))}
    close(){this.closed=true}
  }
  const saved=new Map(Object.entries(initial))
  const env={computed,ref,shallowRef,watch,onMounted:()=>{},onBeforeUnmount:f=>cleanup.push(f),GraphView:{},ArticlePanel:{},
    api,eventId:()=>id,branchGraph,clockLabel,durationLabel,moveBody,duelClock,duelOutcome,isDuelTerminal,
    location:{origin:'http://localhost:5173',host:'localhost:5173',protocol:'http:'},WebSocket:Socket,
    sessionStorage:{getItem:k=>saved.get(k),setItem:(k,v)=>saved.set(k,v),removeItem:k=>saved.delete(k)},
    document:{visibilityState:'visible',removeEventListener(){}},window:{removeEventListener(){}},
    setInterval:f=>{timers.push(f);return timers.length},clearInterval:()=>{},
    setTimeout:f=>{timers.push(f);return timers.length},clearTimeout:()=>{}}
  const component=new Function(...Object.keys(env),compiled)(...Object.values(env))
  const vm=scope.run(()=>component.setup({user:{id:1}}, {expose(){},emit(){}}))
  // The graph is tested separately; bypass its HTTP requests in these state tests.
  vm.fullscreen.value=true
  t.after(()=>{cleanup.forEach(f=>f());scope.stop()})
  return {vm,saved,sockets,timers}
}
test('lost creation response retries identical game ID and restores authoritative state', async t=>{
  let calls=0;const posted=[]
  const {vm,saved}=harness(t,async(url,options)=>{
    if(options){posted.push(options.body);if(++calls===1)throw new Error('network');return {game:{id}}}
    return snapshot()
  })
  vm.selectedChallenge.value='challenge';await vm.createRoom()
  assert.equal(vm.pending.value.kind,'create')
  assert.equal(JSON.parse(saved.get('wikipath-duel-v1:1')).pending.body.game_id,id)
  await vm.retry()
  assert.deepEqual(posted[0],posted[1]);assert.equal(vm.pending.value,null)
  assert.equal(vm.state.value.game.status,'waiting')
})
test('state response started before a ready mutation cannot restore the old lobby', async t=>{
  let release;let reads=0
  const {vm}=harness(t,async(url,options)=>{
    if(options)return {game:{id}}
    if(++reads===1)return new Promise(resolve=>{release=resolve})
    return snapshot('running')
  })
  vm.remembered.value=id
  const old=vm.refresh()
  await vm.submit('ready',{is_ready:true})
  release(snapshot());await old
  assert.equal(vm.state.value.game.status,'running')
})
test('room event reloads private state instead of replacing it with public room data',async t=>{
  let reads=0
  const {vm,sockets}=harness(t,async()=>{reads++;return snapshot('running')})
  vm.adopt(snapshot())
  sockets[0].onmessage({data:JSON.stringify({type:'duel.room_state',state:{game:{id,status:'running'}}})})
  await vm.refreshFlight
  assert.equal(reads,1);assert.equal(vm.state.value.participant.current_page_id,63)
  assert.equal(vm.state.value.navigation.can_move,true)
})
test('rejected move refreshes canonical state and drops the rejected pending action',async t=>{
  const {vm}=harness(t,async(url,options)=>{
    if(options)throw Object.assign(new Error('Already finished'),{status:409})
    return snapshot('finished')
  })
  vm.adopt(snapshot('running'))
  await vm.move(1249)
  assert.equal(vm.pending.value,null);assert.equal(vm.locked.value,true)
  assert.equal(vm.state.value.game.status,'finished')
})
test('disconnect schedules reconnect and terminal state closes socket',async t=>{
  const {vm,sockets,timers}=harness(t,async()=>snapshot())
  vm.adopt(snapshot());assert.match(sockets[0].url,/\/ws\/games\/duels\//)
  sockets[0].onclose({code:1006});assert.equal(vm.connection.value,'offline')
  timers.at(-1)();assert.equal(sockets.length,2)
  vm.adopt(snapshot('finished'));assert.equal(sockets[1].closed,true)
})
