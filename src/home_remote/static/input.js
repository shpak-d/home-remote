export const defaults = {sensitivity:1.3, scroll_speed:1, invert_scroll:false,
  acceleration:false, long_press:true, tap_click:true, two_finger_tap:true,
  frequency:60, layout:'uk', layout_chord:'alt-shift'};

export class Input {
  constructor(transport, settings={...defaults}, clock=() => performance.now()) {
    this.transport = transport; this.settings = settings; this.clock = clock;
    this.motion = [0,0]; this.wheel = [0,0]; this.held = new Map(); this.last = 0;
  }
  move(x,y,dt) {
    if (!this.transport.epoch) return;
    const velocity = Math.hypot(x,y) / Math.max(1,dt);
    const gain = this.settings.sensitivity * (this.settings.acceleration ? 1 + Math.min(1.5,velocity*0.35) : 1);
    this.motion[0] += x*gain; this.motion[1] += y*gain;
  }
  scroll(x,y) {
    if (!this.transport.epoch) return;
    const gain = this.settings.scroll_speed * (this.settings.invert_scroll ? -1 : 1) / 30;
    this.wheel[0] += x*gain; this.wheel[1] -= y*gain;
  }
  flush(force=false) {
    const now = this.clock();
    if (!force && now-this.last < 1000/this.settings.frequency) return;
    this.last = now;
    for (const [pending,type,limit] of [[this.motion,'move',1000],[this.wheel,'scroll',10]]) {
      const x = Math.max(-limit,Math.min(limit,Math.trunc(pending[0])));
      const y = Math.max(-limit,Math.min(limit,Math.trunc(pending[1])));
      if (x || y) this.transport.send({type,x,y});
      // Cap residual backlog to fractions: large deltas are bounded, never replayed over many frames.
      pending[0] -= Math.trunc(pending[0]); pending[1] -= Math.trunc(pending[1]);
    }
  }
  action(command) { this.flush(true); return this.transport.send(command); }
  hold(type,value,source,down) {
    const id = `${type}:${value}`, sources = this.held.get(id) || new Set();
    const before = sources.size;
    down ? sources.add(source) : sources.delete(source);
    if (sources.size) this.held.set(id,sources); else this.held.delete(id);
    if (!before && sources.size) this.action({type, [type==='key'?'key':'button']:value, action:'down'});
    if (before && !sources.size) this.action({type, [type==='key'?'key':'button']:value, action:'up'});
  }
  tap(type,value) { this.action({type,[type==='key'?'key':'button']:value,action:'tap'}); }
  chord(keys) { this.action({type:'chord',keys}); }
  reset(send=true) {
    this.motion = [0,0]; this.wheel = [0,0]; this.held.clear();
    if (send) this.transport.send({type:'release'});
  }
}
