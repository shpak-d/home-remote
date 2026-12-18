export const tvCommands = Object.freeze({power_on:'Увімкнення', power_off:'Вимкнення',
  power_toggle:'Перемикання живлення', volume_up:'Гучніше', volume_down:'Тихіше'});
const errors = {busy:'Передавач зайнятий. Перевірте доступність через мить.',
  device_busy:'USB-порт зайнятий іншою програмою.', permission_denied:'Немає доступу до USB-порту.',
  disabled:'USB ІЧ вимкнено в конфігурації.', ack_timeout:'Немає ACK у відведений час.',
  unexpected_ack:'Передавач повернув неочікувану відповідь.', device_unavailable:'Передавач недоступний.'};

// No offline queue, polling, held-button repeat or automatic command retry.
export class TvRemote {
  constructor(api, render, onAuth=()=>{}) {
    this.api=api;this.render=render;this.onAuth=onAuth;
    this.active=false;this.pending=false;this.generation=0;
    this.state={enabled:false,available:false,busy:false};this.result='';
    this.publish();
  }
  publish() {
    const status=!this.active?'Потрібен вхід':this.pending?'Очікування передавача…':
      !this.state.enabled?'USB ІЧ вимкнено':this.state.busy?'Передавач зайнятий':
      this.state.available?'USB ІЧ доступний':(errors[this.state.error]||'Передавач недоступний');
    this.render({status,result:this.result,
      disabled:!this.active||this.pending||!this.state.available||this.state.busy,
      refreshDisabled:!this.active||this.pending});
  }
  setActive(active) {
    if(this.active===active)return;
    this.active=active;this.generation++;this.state={enabled:false,available:false,busy:false};
    this.result='';this.publish();
  }
  async request(command) {
    if(!this.active||this.pending)return;
    if(command!==undefined&&(!Object.hasOwn(tvCommands,command)||!this.state.available||this.state.busy))return;
    const generation=this.generation, controller=new AbortController();
    const timer=setTimeout(()=>controller.abort(),3500);
    this.pending=true;
    if(command!==undefined)this.result=`${tvCommands[command]}: надсилання…`;
    this.publish();
    try {
      const data=await this.api(command===undefined?'/api/tv/status':'/api/tv/command',
        command===undefined?'GET':'POST',command===undefined?undefined:{command},controller.signal);
      if(generation!==this.generation)return;
      if(command===undefined)this.state=data;
      else if(data.transmitted===true)this.result=`${tvCommands[command]}: передавання підтверджено (ACK). Стан телевізора невідомий.`;
      else throw new Error('unconfirmed');
    } catch(error) {
      if(generation!==this.generation)return;
      if(error.status===401){this.setActive(false);this.onAuth();return;}
      this.state={...this.state,available:false,error:error.code||'device_unavailable'};
      this.result=(errors[error.code]||'Немає підтвердження передавання.')+
        (command===undefined?'':' Результат невідомий. Команду не повторено; перевірте телевізор.');
    } finally {
      clearTimeout(timer);this.pending=false;this.publish();
    }
  }
  refresh(){return this.request();}
  send(command){return this.request(command);}
}
