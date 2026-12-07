import test from 'node:test';
import assert from 'node:assert/strict';
import {Input,defaults} from '../../src/home_remote/static/input.js';
import {Gestures} from '../../src/home_remote/static/gestures.js';
import {rows,layoutChords} from '../../src/home_remote/static/keyboard.js';

function fixture(){
  const events=[],transport={epoch:'test',send:event=>{events.push(event);return true;}};
  let time=0,timer=null;
  const input=new Input(transport,{...defaults},()=>time);
  const gestures=new Gestures(input,{clock:()=>time,later:fn=>{timer=fn;return 1;},cancel:()=>{timer=null;}});
  return {input,gestures,events,transport,time:value=>time=value,long:()=>timer?.()};
}
test('tap and double tap emit native clicks without timeout',()=>{
  const f=fixture();for(let i=0;i<2;i++){f.gestures.down(1,10,10);f.time(50+i*100);f.gestures.up(1);}
  assert.deepEqual(f.events.map(e=>e.action),['tap','tap']);
});
test('two finger tap is one right click',()=>{
  const f=fixture();f.gestures.down(1,0,0);f.gestures.down(2,20,0);f.time(50);f.gestures.up(1);f.gestures.up(2);
  assert.deepEqual(f.events,[{type:'button',button:'right',action:'tap'}]);
});
test('centroid scroll on both axes produces no click or leftover one finger motion',()=>{
  const f=fixture();f.gestures.down(1,0,0);f.gestures.down(2,20,0);
  f.time(20);f.gestures.move(1,60,60);f.gestures.move(2,80,60);f.input.flush(true);
  f.gestures.up(1);f.gestures.move(2,100,100);f.gestures.up(2);f.input.flush(true);
  assert.deepEqual(f.events,[{type:'scroll',x:2,y:-2}]);
});
test('long press drag balanced on cancellation',()=>{
  const f=fixture();f.gestures.down(1,0,0);f.time(400);f.long();f.gestures.reset();
  assert.deepEqual(f.events.map(e=>e.action),['down','up']);
});
test('independent left button hold survives pad drag release',()=>{
  const f=fixture();f.input.hold('button','left','separate',true);
  f.gestures.down(1,0,0);f.long();f.gestures.up(1);
  assert.equal(f.events.length,1);f.input.hold('button','left','separate',false);
  assert.deepEqual(f.events.map(e=>e.action),['down','up']);
});
test('fractional movement accumulates and respects discrete barrier',()=>{
  const f=fixture();f.input.settings.sensitivity=1;
  f.input.move(.4,0,10);f.input.flush(true);assert.equal(f.events.length,0);
  f.input.move(.7,0,10);f.input.hold('button','left','a',true);
  assert.deepEqual(f.events,[{type:'move',x:1,y:0},{type:'button',button:'left',action:'down'}]);
});
test('frequency coalesces and offline motion is not replayed',()=>{
  const f=fixture();f.input.move(2,0,16);f.input.flush();assert.equal(f.events.length,0);
  f.time(20);f.input.flush();assert.equal(f.events.length,1);
  f.input.reset(false);f.transport.epoch=null;f.input.move(100,0,16);
  f.transport.epoch='new';f.input.flush(true);assert.equal(f.events.length,1);
});
test('velocity gain uses elapsed time; default acceleration is off',()=>{
  const f=fixture();assert.equal(f.input.settings.acceleration,false);
  f.input.settings.acceleration=true;f.input.move(10,0,10);const fast=f.input.motion[0];
  f.input.reset(false);f.input.move(10,0,100);assert.ok(f.input.motion[0]<fast);
});
test('scroll inversion and fractional detents',()=>{
  const f=fixture();f.input.settings.invert_scroll=true;
  f.input.scroll(15,15);f.input.flush(true);assert.equal(f.events.length,0);
  f.input.scroll(15,15);f.input.flush(true);assert.deepEqual(f.events,[{type:'scroll',x:-1,y:1}]);
});
test('reset discards all offline state',()=>{
  const f=fixture();f.input.hold('key','KEY_LEFTCTRL','mod',true);f.input.move(5,0,10);f.input.reset();
  assert.equal(f.input.held.size,0);assert.deepEqual(f.input.motion,[0,0]);assert.equal(f.events.at(-1).type,'release');
});
test('physical English and Ukrainian labels use explicit positions',()=>{
  const flat=rows.flat();assert.deepEqual(flat.find(k=>k[0]==='KEY_S'),['KEY_S','s','і']);
  assert.deepEqual(flat.find(k=>k[0]==='KEY_B'),['KEY_B','b','и']);
  assert.deepEqual(flat.find(k=>k[0]==='KEY_BACKSLASH'),['KEY_BACKSLASH','\\','ґ']);
  assert.deepEqual(layoutChords['alt-shift'],['KEY_LEFTALT','KEY_LEFTSHIFT']);
});
