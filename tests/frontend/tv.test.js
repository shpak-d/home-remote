import test from 'node:test';
import assert from 'node:assert/strict';
import {TvRemote,tvCommands} from '../../src/home_remote/static/tv.js';

function fixture(api=async()=>({enabled:true,available:true,busy:false})){
  const calls=[],views=[];
  const tv=new TvRemote(async(...args)=>{calls.push(args);return api(...args);},view=>views.push(view));
  return {tv,calls,views,last:()=>views.at(-1)};
}
test('authentication and unavailable status disable all TV commands',async()=>{
  const f=fixture(async()=>({enabled:true,available:false,error:'device_unavailable'}));
  await f.tv.send('power_on');assert.equal(f.calls.length,0);
  f.tv.setActive(true);await f.tv.refresh();
  assert.equal(f.last().disabled,true);assert.match(f.last().status,/недоступний/);
  await f.tv.send('power_on');assert.equal(f.calls.length,1);
});
test('disabled optional module and server busy remain separate from TV state',async()=>{
  for(const state of [{enabled:false,available:false},{enabled:true,available:true,busy:true}]){
    const f=fixture(async()=>state);f.tv.setActive(true);await f.tv.refresh();
    assert.equal(f.last().disabled,true);assert.equal(f.last().refreshDisabled,false);
  }
});
test('allowlist sends one symbolic command; ACK never claims television power state',async()=>{
  const f=fixture(async(path,method,data)=>path.endsWith('status')?{enabled:true,available:true}:
    {transmitted:true,ack:'OK: POWER ON',command:data.command,tv_state:'unknown'});
  f.tv.setActive(true);await f.tv.refresh();
  await f.tv.send('bytes');assert.equal(f.calls.length,1);
  for(const command of Object.keys(tvCommands)){
    await f.tv.send(command);
    assert.deepEqual(f.calls.at(-1).slice(0,3),['/api/tv/command','POST',{command}]);
    assert.match(f.last().result,/передавання підтверджено/);
    assert.match(f.last().result,/Стан телевізора невідомий/);
  }
});
test('concurrent clicks are not queued and Toggle timeout is never retried',async()=>{
  let reject;
  const f=fixture(path=>path.endsWith('status')?{enabled:true,available:true}:
    new Promise((_,bad)=>{reject=bad;}));
  f.tv.setActive(true);await f.tv.refresh();const pending=f.tv.send('power_toggle');
  await f.tv.send('volume_up');assert.equal(f.calls.length,2);assert.equal(f.last().disabled,true);
  reject(Object.assign(new Error(),{code:'ack_timeout',status:504}));await pending;
  assert.equal(f.calls.length,2);assert.match(f.last().result,/Команду не повторено/);
  assert.equal(f.last().disabled,true);
});
test('network failure leaves unknown result without replay after refresh',async()=>{
  const f=fixture(path=>path.endsWith('status')?{enabled:true,available:true}:Promise.reject(new Error('network')));
  f.tv.setActive(true);await f.tv.refresh();await f.tv.send('power_toggle');await f.tv.refresh();
  assert.equal(f.calls.filter(c=>c[1]==='POST').length,1);
  assert.match(f.last().result,/Результат невідомий/);
});
test('logout invalidates in-flight success and session expiry requires login',async()=>{
  let resolve;
  const f=fixture(()=>new Promise(done=>{resolve=done;}));f.tv.setActive(true);
  const pending=f.tv.refresh();f.tv.setActive(false);resolve({enabled:true,available:true});await pending;
  assert.equal(f.last().disabled,true);assert.equal(f.last().status,'Потрібен вхід');
  let auth=0;
  const tv=new TvRemote(async()=>{throw Object.assign(new Error(),{status:401});},()=>{},()=>auth++);
  tv.setActive(true);await tv.refresh();assert.equal(auth,1);assert.equal(tv.active,false);
});
