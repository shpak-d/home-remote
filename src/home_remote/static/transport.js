export class Transport extends EventTarget {
  constructor(api) { super(); this.api = api; this.ws = null; this.epoch = null; this.seq = 0; this.stopped = true; }
  status(value) { this.dispatchEvent(new CustomEvent('status', {detail: value})); }
  async start() {
    this.stop(); this.stopped = false;
    await this.connect();
  }
  async connect() {
    if (this.stopped || document.hidden) return;
    const generation=this.generation;
    this.status('reconnecting');
    try {
      const session = await this.api('/api/session');
      if (this.stopped || generation!==this.generation) return;
      this.dispatchEvent(new CustomEvent('session', {detail: session}));
      if (!session.ready) throw new Error('backend');
      const ws = new WebSocket(`ws://${location.host}/api/ws`);
      this.ws = ws;
      ws.onopen = () => { if(this.ws===ws) ws.send(JSON.stringify({type:'hello', csrf:session.csrf, now:performance.now()})); };
      ws.onmessage = ({data}) => {
        if (this.ws !== ws) return;
        const message = JSON.parse(data);
        if (message.type === 'welcome' && message.ready) {
          this.epoch = message.epoch; this.seq = 0; this.lastBeat = performance.now();
          this.status('connected');
          this.beat = setInterval(() => {
            if (performance.now() - this.lastBeat > 3000) return ws.close();
            this.send({type:'heartbeat'});
          }, 1000);
        } else if (message.type === 'heartbeat') this.lastBeat = performance.now();
        else if (message.type === 'rejected') this.dispatchEvent(new CustomEvent('rejected', {detail:message.reason}));
      };
      ws.onclose = () => {
        if (this.ws !== ws) return;
        this.epoch = null; clearInterval(this.beat); this.status('offline');
        if (!this.stopped) this.retry = setTimeout(() => this.connect(), 1500);
      };
      ws.onerror = () => this.status('error');
    } catch (error) {
      if(this.stopped || generation!==this.generation)return;
      this.status(error.status === 401 ? 'auth' : 'error');
      if (!this.stopped && error.status !== 401) this.retry = setTimeout(() => this.connect(), 2000);
    }
  }
  send(command) {
    if (!this.epoch || this.ws?.readyState !== 1) return false;
    if (this.ws.bufferedAmount > 16384) { this.ws.close(); return false; }
    this.ws.send(JSON.stringify({...command, v:1, epoch:this.epoch, seq:++this.seq, sent_ms:performance.now()}));
    return true;
  }
  stop() {
    this.generation=(this.generation||0)+1;
    this.stopped = true; clearTimeout(this.retry); clearInterval(this.beat);
    this.send({type:'release'}); this.epoch = null;
    const ws = this.ws; this.ws = null; ws?.close();
    this.status('offline');
  }
}
