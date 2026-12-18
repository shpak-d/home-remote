import {Transport} from './transport.js';
import {Input,defaults} from './input.js';
import {Gestures,bindPad} from './gestures.js';
import {rows,modifiers,layoutChords,shiftLabels} from './keyboard.js';
import {TvRemote} from './tv.js';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
let session=null, csrf='', pinTimer=null, noticeTimer;
const toast=message=>{ $('#toast').textContent=message; $('#toast').hidden=false; clearTimeout(noticeTimer); noticeTimer=setTimeout(()=>$('#toast').hidden=true,3500); };
async function api(path,method='GET',data,signal) {
  const response=await fetch(path,{method,signal,credentials:'same-origin',headers:{'Content-Type':'application/json',...(csrf?{'X-CSRF-Token':csrf}:{})},...(data===undefined?{}:{body:JSON.stringify(data)})});
  if(!response.ok) {const error=new Error('request'); error.status=response.status;try{error.code=(await response.json()).error;}catch{}throw error;}
  return response.json();
}
const transport=new Transport(api), input=new Input(transport), gestures=new Gestures(input);
const tv=new TvRemote(api,view=>{
  $('#tv-status').textContent=view.status;$('#tv-result').textContent=view.result;
  $$('[data-tv-command]').forEach(button=>button.disabled=view.disabled);
  $('#tv-refresh').disabled=view.refreshDisabled;
},()=>{transport.stop();transport.status('auth');});
$$('[data-tv-command]').forEach(button=>button.addEventListener('click',()=>tv.send(button.dataset.tvCommand)));
$('#tv-refresh').addEventListener('click',()=>tv.refresh());
bindPad($('#pad'),gestures);
function reset(send=true){gestures.reset();input.reset(send);$$('.latched,.pressed').forEach(b=>b.classList.remove('latched','pressed'));}
transport.addEventListener('status',({detail:status})=>{
  $('#status').className=`status ${status}`;
  $('#status span').textContent={connected:'Підключено',reconnecting:'Перепідключення',offline:"Немає зв’язку",error:'Помилка сервера',auth:'Потрібен вхід'}[status];
  if(status!=='connected')reset(false);
  if(status==='auth'){tv.setActive(false);$('#login').hidden=false;$('#remote').hidden=true;}
});
transport.addEventListener('session',({detail:data})=>{
  session=data;csrf=data.csrf;input.settings=data.settings;
  tv.setActive(true);if(!$('#television').hidden)tv.refresh();
  $('#login').hidden=true;$('#remote').hidden=false;
  window.scrollTo(0,0);
  $('#admin-controls').hidden=data.role!=='admin';$('#device-name').value=data.name;
  populateSettings();renderKeys();if(data.role==='admin')loadDevices();
  if(data.backend==='dry-run')toast('Dry-run: фізичне введення вимкнено');
});
transport.addEventListener('rejected',()=>{reset();toast('Дію відхилено. Відпустіть клавіші й повторіть.');});
for(const [id,path] of [['pair-form','/api/pair'],['admin-form','/api/login']]) $("#"+id).addEventListener('submit',async e=>{
  e.preventDefault();const form=e.target,button=form.querySelector('button');button.disabled=true;
  try{await api(path,'POST',Object.fromEntries(new FormData(form)));form.reset();await transport.start();}
  catch(error){toast(error.status===429?'Забагато спроб. Зачекайте 5 хвилин.':'Не вдалося увійти. Перевірте дані та зв’язок із сервером.');}
  finally{button.disabled=false;}
});
$$('[data-tab]').forEach(button=>button.addEventListener('click',()=>{
  reset();$$('.panel').forEach(p=>p.hidden=p.id!==button.dataset.tab);
  $$('[data-tab]').forEach(b=>b.classList.toggle('selected',b===button));
  if(button.dataset.tab==='television')tv.refresh();
  window.scrollTo(0,0);
}));
function bindHold(button,type,value){
  button.addEventListener('pointerdown',e=>{e.preventDefault();button.setPointerCapture(e.pointerId);input.hold(type,value,`button-${e.pointerId}`,true);button.classList.add('pressed');});
  const up=e=>{input.hold(type,value,`button-${e.pointerId}`,false);button.classList.remove('pressed');};
  for(const name of ['pointerup','pointercancel','lostpointercapture'])button.addEventListener(name,up);
  button.addEventListener('contextmenu',e=>e.preventDefault());
}
$$('[data-button]').forEach(b=>bindHold(b,'button',b.dataset.button));
$$('[data-key]').forEach(b=>b.addEventListener('click',()=>input.tap('key',b.dataset.key)));
function keyButton(code,label){
  const button=document.createElement('button');button.type='button';button.textContent=label;button.dataset.code=code;
  if(modifiers.has(code))button.addEventListener('click',()=>{
    const down=!button.classList.contains('latched');button.classList.toggle('latched',down);
    input.hold('key',code,'modifier',down);updateLabels();
  });else bindHold(button,'key',code);
  return button;
}
function renderKeys(){
  const target=$('#keys');target.replaceChildren();
  const functions=document.createElement('div');functions.className='key-row function-row';
  functions.append(keyButton('KEY_ESC','Esc'));
  for(const key of ['F1','F2','F3','F4','F5','F6','F7','F8','F9','F10','F11','F12'])functions.append(keyButton('KEY_'+key,key));
  target.append(functions);
  for(const row of rows){const div=document.createElement('div');div.className='key-row';for(const [code,en,uk] of row)div.append(keyButton(code,input.settings.layout==='uk'?uk:en));target.append(div);}
  $('#layout-label').textContent=input.settings.layout==='uk'?'УКР':'ENG';
}
function updateLabels(){
  const shift=[...input.held.keys()].some(k=>k==='key:KEY_LEFTSHIFT'||k==='key:KEY_RIGHTSHIFT');
  for(const row of rows)for(const [code,en,uk]of row){const b=$(`#keys [data-code=${code}]`);let label=input.settings.layout==='uk'?uk:en;if(shift)label=shiftLabels[input.settings.layout][code]||label.toUpperCase();b.textContent=label;}
}
for(const [label,key]of [['Усе','A'],['Копія','C'],['Вставити','V'],['Вирізати','X'],['Скасувати','Z'],['Повторити','Y'],['Пошук','F'],['Зберегти','S']]){
  const b=document.createElement('button');b.textContent=`Ctrl+${key} · ${label}`;b.addEventListener('click',()=>input.chord(['KEY_LEFTCTRL','KEY_'+key]));$('#shortcuts').append(b);
}
for(const [label,key]of [['Home','HOME'],['End','END'],['PgUp','PAGEUP'],['PgDn','PAGEDOWN'],['←','LEFT'],['↑','UP'],['↓','DOWN'],['→','RIGHT']])$('#nav-keys').append(keyButton('KEY_'+key,label));
$('#switch-layout').addEventListener('click',()=>input.chord(layoutChords[input.settings.layout_chord]));
$('#layout-label').addEventListener('click',async()=>{reset();input.settings.layout=input.settings.layout==='uk'?'en':'uk';renderKeys();populateSettings();try{await api('/api/settings','PUT',input.settings);}catch{toast('Не вдалося зберегти підписи');}});
function populateSettings(){
  for(const [key,value]of Object.entries(input.settings)){const element=$(`#settings-form [name=${key}]`);if(!element)continue;if(element.type==='checkbox')element.checked=value;else element.value=value;}
  for(const key of ['sensitivity','scroll_speed'])$(`#${key}-value`).textContent=`${input.settings[key].toFixed(1)}×`;
}
for(const key of ['sensitivity','scroll_speed'])$(`[name=${key}]`).addEventListener('input',e=>$(`#${key}-value`).textContent=`${Number(e.target.value).toFixed(1)}×`);
$('#settings-form').addEventListener('submit',async e=>{
  e.preventDefault();reset();const data={};
  for(const [key,value]of Object.entries(defaults)){const el=$(`[name=${key}]`);data[key]=typeof value==='boolean'?el.checked:typeof value==='number'?Number(el.value):el.value;}
  try{await api('/api/settings','PUT',data);await api('/api/name','PUT',{name:$('#device-name').value});input.settings=data;renderKeys();toast('Налаштування збережено для цього пристрою');}catch{toast('Не вдалося зберегти налаштування');}
});
$('#reset-settings').addEventListener('click',async()=>{reset();try{await api('/api/settings','PUT',defaults);input.settings={...defaults};populateSettings();renderKeys();toast('Стандартні налаштування відновлено');}catch{toast('Не вдалося скинути налаштування');}});
async function loadDevices(){try{const data=await api('/api/devices');$('#devices').replaceChildren();for(const d of data.devices){if(d.revoked)continue;const row=document.createElement('div');row.className='device-row';const label=document.createElement('span');label.textContent=d.name+(d.id===session.device?' · цей пристрій':'');const b=document.createElement('button');b.textContent='Відкликати';b.addEventListener('click',async()=>{try{await api('/api/devices/'+d.id,'DELETE',{});if(d.id===session.device){transport.stop();location.reload();}else loadDevices();}catch{toast('Не вдалося відкликати доступ');}});row.append(label,b);$('#devices').append(row);}}catch{toast('Не вдалося отримати список пристроїв');}}
$('#new-pin').addEventListener('click',async()=>{try{const data=await api('/api/pins','POST',{});$('#pin-output').textContent=data.pin;const small=document.createElement('small');small.textContent='Одноразовий · чинний 2 хвилини';$('#pin-output').append(small);clearTimeout(pinTimer);pinTimer=setTimeout(()=>$('#pin-output').textContent='',120000);}catch{toast('Не вдалося створити PIN');}});
$('.brand').addEventListener('click',()=>reset());
$$('.release').forEach(b=>b.addEventListener('click',()=>{reset();toast('Клавіші цього з’єднання відпущено');}));
$('#logout').addEventListener('click',async()=>{reset();try{await api('/api/logout','POST',{});transport.stop();location.reload();}catch{toast('Не вдалося завершити сесію');}});
function suspend(){reset();tv.setActive(false);transport.stop();$('#pin-output').textContent='';}
window.addEventListener('pagehide',suspend);
document.addEventListener('visibilitychange',()=>{if(document.hidden)suspend();else transport.start();});
window.addEventListener('pageshow',e=>{if(e.persisted)transport.start();});
function frame(){input.flush();requestAnimationFrame(frame);}requestAnimationFrame(frame);
transport.start();
