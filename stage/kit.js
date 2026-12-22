// A small box of original toys: people, all built from simple shapes.
// Everything is posed from numbers, so any moment can be drawn on its own.
import * as T from './three.module.js';
export {T};
export const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),lerp=(a,b,k)=>a+(b-a)*k,ease=x=>{x=clamp(x);return x*x*(3-2*x)},into=(t,a,d)=>ease((t-a)/d);
export const pop=x=>{x=clamp(x);return x==0?0:1+2.2*Math.pow(x-1,3)+1.2*Math.pow(x-1,2)}; // arrives a little too far, then settles
export const drop=x=>{x=clamp(x);return x<.6?1-(x/.6)**2:Math.sin((x-.6)/.4*Math.PI)*.10}; // height of something let go, with one bounce
let seed=5;export const R=()=>(seed=(seed*16807)%2147483647)/2147483647;
export const M=(c,o={})=>new T.MeshStandardMaterial({color:c,roughness:.82,flatShading:true,...o});
export const mesh=(g,m,p=[0,0,0],r=[0,0,0],s=1)=>{const o=new T.Mesh(g,m);o.position.set(...p);o.rotation.set(...r);Array.isArray(s)?o.scale.set(...s):o.scale.setScalar(s);o.castShadow=o.receiveShadow=true;return o};
export const G=(...c)=>{const g=new T.Group();c.forEach(x=>g.add(x));return g};
export const box=(w,h,d,c,p,r)=>mesh(new T.BoxGeometry(w,h,d),c.isMaterial?c:M(c),p,r);
export const cap=(r,l,c,p,q)=>mesh(new T.CapsuleGeometry(r,l,3,9),c.isMaterial?c:M(c),p,q);
export const ball=(r,c,p,s,d=2)=>mesh(new T.IcosahedronGeometry(r,d),c.isMaterial?c:M(c),p,[0,0,0],s);
export const cyl=(a,b,h,c,p,r,n=14)=>mesh(new T.CylinderGeometry(a,b,h,n),c.isMaterial?c:M(c),p,r);

export function person(o={}){
 const skin=M(o.skin||'#e2a67e'),top=M(o.top||'#f2762e'),leg=M(o.legs||'#31456b'),shoe=M(o.shoes||'#f4efe6'),hat=M(o.hat||'#17807a'),dark=new T.MeshStandardMaterial({color:'#1c1a1e',roughness:.35}),white=M('#fff');
 const root=G(),hips=G(),torso=G(),neck=G(),head=G();root.add(hips);hips.position.y=.56;hips.add(torso);
 const body=cap(.27,.26,top,[0,.36,0]);body.scale.set(1.12,1,.86);torso.add(body,cyl(.285,.29,.1,M(o.trim||'#d95f1c'),[0,.10,0]));
 if(o.hood!==false)torso.add(mesh(new T.TorusGeometry(.17,.075,6,12),top,[0,.66,-.05],[1.35,0,0]));
 torso.add(neck);neck.position.y=.68;neck.add(cyl(.09,.1,.14,skin,[0,.02,0]),head);head.position.y=.36;
 const skull=ball(.36,skin,[0,0,0],[1,.96,.94]);head.add(skull,ball(.075,skin,[0,-.04,.35]),ball(.085,skin,[-.36,-.03,0],[.6,1,.8]),ball(.085,skin,[.36,-.03,0],[.6,1,.8]));
 const eyes=[-1,1].map(s=>{const e=G(mesh(new T.SphereGeometry(.052,12,10),dark,[0,0,0],[0,0,0],[1,1.25,.6]),mesh(new T.SphereGeometry(.017,8,6),new T.MeshBasicMaterial({color:'#fff'}),[.016,.026,.03]));e.position.set(s*.135,.045,.318);head.add(e);return e});
 const hair=M(o.hair||'#3a2417'),brows=[-1,1].map(s=>{const b=box(.12,.03,.035,hair,[s*.137,.155,.325]);head.add(b);return b});
 const mouth=mesh(new T.SphereGeometry(.07,14,10),M('#6b1f24'),[0,-.17,.312],[0,0,0],[1,.2,.4]);head.add(mouth);const grin=mesh(new T.TorusGeometry(.085,.017,6,14,2.5),M('#4a1a1c'),[0,-.13,.348],[0,0,0]);head.add(grin);
 if(o.style==='beanie'||!o.style){head.add(mesh(new T.SphereGeometry(.385,12,7,0,7,0,1.30),hat,[0,.075,-.04],[-.26,0,0]),mesh(new T.TorusGeometry(.362,.05,6,16),M(o.band||'#0f5f5b'),[0,.175,-.055],[1.31,0,0]),ball(.085,white,[0,.47,-.14],1,1))}
 if(o.style==='bun'){head.add(mesh(new T.SphereGeometry(.40,12,8,0,7,0,1.5),hair,[0,.03,-.05],[-.42,0,0]),ball(.17,hair,[0,.44,-.14],1,1));for(const s of[-1,1])head.add(cap(.055,.22,hair,[s*.335,-.10,.05],[0,0,s*.1]))}
 if(o.style==='cap'){head.add(mesh(new T.SphereGeometry(.385,12,7,0,7,0,1.36),hat,[0,.06,-.01],[-.12,0,0]),box(.42,.045,.32,hat,[0,.15,.42],[.12,0,0]))}
 if(o.beard){const b=mesh(new T.SphereGeometry(.345,12,8,0,7,1.75,1.4),hair,[0,.03,.035],[.12,0,0],[1.02,1,1]);head.add(b)}
 if(o.glasses){const g=M('#1c1a1e');for(const s of[-1,1])head.add(mesh(new T.TorusGeometry(.10,.016,6,18),g,[s*.135,.045,.345]));head.add(box(.07,.018,.018,g,[0,.05,.36]))}
 const arm=s=>{const sh=G(),el=G();sh.position.set(s*.335,.53,0);sh.add(cap(.078,.17,top,[0,-.13,0]),el);el.position.y=-.27;el.add(cap(.07,.14,top,[0,-.10,0]),ball(.092,skin,[0,-.27,0],1,1));torso.add(sh);return[sh,el]};
 const lg=s=>{const h=G(),k=G();h.position.set(s*.145,.02,0);h.add(cap(.10,.13,leg,[0,-.12,0]),k);k.position.y=-.25;k.add(cap(.09,.11,leg,[0,-.10,0]),mesh(new T.BoxGeometry(.19,.12,.32),shoe,[0,-.25,.05]));hips.add(h);return[h,k]};
 return{root,hips,torso,neck,head,eyes,brows,mouth,grin,armL:arm(1),armR:arm(-1),legL:lg(1),legR:lg(-1)}}

// a pose is plain numbers; missing ones are zero
export const mix=(a,b,k)=>{const o={};for(const n of new Set([...Object.keys(a),...Object.keys(b)])){const x=a[n]??(Array.isArray(b[n])?b[n].map(()=>0):0),y=b[n]??(Array.isArray(x)?x.map(()=>0):0);o[n]=Array.isArray(x)?x.map((v,i)=>lerp(v,y[i]??0,k)):lerp(x,y,k)}return o};
export function pose(p,o,t=0){const g=(n,d=0)=>o[n]??d;
 p.hips.position.y=.56+g('y');p.hips.rotation.set(g('tip'),0,g('roll'));p.torso.rotation.set(g('lean'),g('twist'),g('side'));p.torso.scale.set(1,1+Math.sin(t*2.1)*.008+g('puff'),1);
 p.head.rotation.set(g('nod'),g('look'),g('tilt'));
 const L=(q,v,s)=>{q[0].rotation.set(-(v?.[0]??0),0,s*(.16+(v?.[1]??0)));q[1].rotation.set(-(v?.[2]??.25),0,0)};L(p.armL,o.armL,1);L(p.armR,o.armR,-1);
 const K=(q,v)=>{q[0].rotation.x=-(v?.[0]??0);q[1].rotation.x=v?.[1]??0};K(p.legL,o.legL);K(p.legR,o.legR);
 const beat=(t*.31+.2)%1,b=Math.min(1,Math.abs(beat-.5)*60),lid=clamp(1-g('lid'))*(b<1?Math.max(.08,b):1);
 p.eyes.forEach((e,i)=>{e.scale.set(1+g('wide')*.35,Math.max(.07,lid)*(1+g('wide')*.4),1);e.position.x=(i?1:-1)*.135+g('glance')*.03;e.position.y=.045+g('up')*.02});
 p.brows.forEach((e,i)=>{e.position.y=.145+g('brow')*.035+g('wide')*.03;e.rotation.z=(i?1:-1)*g('cross')*-.45});
 const m=g('mouth'),s=g('smile'),line=m<.2;p.mouth.visible=!line||Math.abs(s)<.12;p.grin.visible=line&&Math.abs(s)>=.12;p.grin.rotation.z=s>0?Math.PI+.32:.32;p.grin.position.y=s>0?-.125:-.235;p.grin.scale.set(.75+Math.abs(s)*.4,Math.abs(s)*.95,1);p.mouth.scale.set(1+s*.55-m*.15,.16+m*1.05+Math.max(0,s)*.12,.4);p.mouth.position.y=-.17-m*.012}
export const walk=(f,k=1)=>{const s=Math.sin(f),c=Math.cos(f);return{y:Math.abs(c)*.035*k,lean:.06*k,side:s*.04*k,twist:s*.10*k,armL:[-s*.62*k,.02,.5],armR:[s*.62*k,.02,.5],legL:[s*.58*k,Math.max(0,-c)*.85*k],legR:[-s*.58*k,Math.max(0,c)*.85*k]}};
export const stand={armL:[0,0,.25],armR:[0,0,.25]};
export const flail=t=>({wide:1,mouth:.9,armL:[2.6+Math.sin(t*23)*.5,.5+Math.sin(t*19)*.4,.3],armR:[2.6+Math.sin(t*21+2)*.5,.5+Math.cos(t*20)*.4,.3],legL:[.5+Math.sin(t*17)*.7,.7],legR:[.5-Math.sin(t*17)*.7,.7]});

export function studio(cv,W,H,sky){const r=new T.WebGLRenderer({canvas:cv,antialias:true,preserveDrawingBuffer:true});r.setSize(W,H,false);r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;r.toneMapping=T.ACESFilmicToneMapping;r.toneMappingExposure=1.08;const s=new T.Scene();s.background=new T.Color(sky);s.add(new T.HemisphereLight('#eaf4ff','#c9a27c',1.75));const k=new T.DirectionalLight('#fff0d8',3);k.position.set(5,9,7);k.castShadow=true;k.shadow.mapSize.set(1536,1536);Object.assign(k.shadow.camera,{left:-7,right:7,top:7,bottom:-7,near:1,far:32});k.shadow.bias=-.0008;k.shadow.normalBias=.03;s.add(k,k.target);return{r,s,key:k}}
// when things are said: at('lens') is the start of a line, w('lens','rings') the moment of a word, 'plop#2' its second time, 0 and -1 the first and last
// a film in another language says which of its words stands for each of ours, in the line's own cues
export const cues=P=>{const L=Object.fromEntries(P.lines.map(l=>[l.id,l])),flat=s=>s.replace(/[^\p{L}\p{N}_']/gu,'').toLowerCase();return{at:id=>L[id].at,end:id=>L[id].words.at(-1)[2],w:(id,k)=>{const a=L[id].words;k=L[id].cues?.[k]??k;if(typeof k=='number')return a.at(k)[1];const[n,q]=k.split('#'),h=a.filter(x=>flat(x[0])==flat(n))[(q||1)-1];if(!h)throw Error(`'${k}' is not said in ${id}`);return h[1]}}};
