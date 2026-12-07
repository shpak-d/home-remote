export class Gestures {
  constructor(input, {clock=() => performance.now(), later=(fn,ms)=>setTimeout(fn,ms), cancel=id=>clearTimeout(id)}={}) {
    this.input=input; this.clock=clock; this.later=later; this.cancelTimer=cancel;
    this.points=new Map(); this.reset(false);
  }
  reset(release=true) {
    this.cancelTimer(this.timer); this.timer=null;
    if (release && this.drag) this.input.hold('button','left','pad',false);
    this.points.clear(); this.drag=false; this.moved=false; this.maxCount=0; this.start=0;
  }
  centroid() {
    const pts=[...this.points.values()];
    return [pts.reduce((n,p)=>n+p.x,0)/pts.length,pts.reduce((n,p)=>n+p.y,0)/pts.length];
  }
  down(id,x,y) {
    if (!this.points.size) { this.reset(); this.start=this.clock(); }
    this.points.set(id,{x,y,startX:x,startY:y});
    this.maxCount=Math.max(this.maxCount,this.points.size);
    this.last=this.centroid(); this.lastTime=this.clock();
    this.cancelTimer(this.timer);
    if (this.points.size===1 && this.input.settings.long_press) {
      this.timer=this.later(()=> {
        if (this.points.size===1 && !this.moved && this.maxCount===1) {
          this.drag=true; this.input.hold('button','left','pad',true);
        }
      },400);
    } else if (this.drag) { this.input.hold('button','left','pad',false); this.drag=false; }
  }
  move(id,x,y) {
    const p=this.points.get(id); if (!p) return;
    p.x=x; p.y=y;
    if (Math.hypot(x-p.startX,y-p.startY)>6) { this.moved=true; this.cancelTimer(this.timer); }
    const center=this.centroid(), now=this.clock();
    const dx=center[0]-this.last[0], dy=center[1]-this.last[1];
    if (this.points.size===2) { if(this.moved) this.input.scroll(dx,dy); }
    else if (this.points.size===1 && this.maxCount===1) this.input.move(dx,dy,now-this.lastTime);
    this.last=center; this.lastTime=now;
  }
  up(id) {
    if (!this.points.has(id)) return;
    this.cancelTimer(this.timer); this.points.delete(id);
    if (this.points.size) { this.last=this.centroid(); return; }
    const elapsed=this.clock()-this.start;
    if (this.drag) this.input.hold('button','left','pad',false);
    else if (!this.moved && elapsed<350) {
      // Two short taps emit two native clicks, allowing the host to detect double-click.
      if (this.maxCount===1 && this.input.settings.tap_click) this.input.tap('button','left');
      if (this.maxCount===2 && this.input.settings.two_finger_tap) this.input.tap('button','right');
    }
    this.reset(false);
  }
}

export function bindPad(element, gestures) {
  element.addEventListener('pointerdown', e=> {
    e.preventDefault(); element.setPointerCapture(e.pointerId);
    gestures.down(e.pointerId,e.clientX,e.clientY); element.classList.add('touching');
  });
  element.addEventListener('pointermove', e=> {
    e.preventDefault(); gestures.move(e.pointerId,e.clientX,e.clientY);
  });
  element.addEventListener('pointerup', e=> {
    gestures.up(e.pointerId); if(!gestures.points.size) element.classList.remove('touching');
  });
  for(const event of ['pointercancel','lostpointercapture']) element.addEventListener(event,e=> {
    if(gestures.points.has(e.pointerId)) gestures.reset();
    element.classList.remove('touching');
  });
  element.addEventListener('contextmenu',e=>e.preventDefault());
}
