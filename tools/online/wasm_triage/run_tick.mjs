import fs from 'fs';
const W="/tmp/wasm-triage/";
const syms=JSON.parse(fs.readFileSync(W+'ref/syms.json'));
const mapTxt=fs.readFileSync(W+'b.map','utf8').split('\n');
const ramBuf=fs.readFileSync(process.argv[2]);
const startLine=+process.argv[3]; // reference line (1-based) matching the dump
const nticks=+(process.argv[4]||10);
const ref=fs.readFileSync(W+'ref/ref.log','utf8').trim().split('\n');
// ---- wasm map: name -> [{addr,size}]
const wmap={};
for(const l of mapTxt){const m=l.match(/^([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)\s+\S+:\(\.\w+\.([^)]+)\)/);
 if(m)(wmap[m[4]]||=[]).push({addr:parseInt(m[1],16),size:parseInt(m[3],16)});}
// ---- instance
const mod=new WebAssembly.Module(fs.readFileSync(W+'b2.wasm'));
let heap=0x81800000;const missing=new Set();
const imp={};
let trace=[];const noop=new Set();
const mem0=()=>new Uint8Array(mem.buffer);
function cstr(p){const u=mem0();let s='';while(u[p])s+=String.fromCharCode(u[p++]);return s}
let curTick=0;
const impl={
 hw_cd_read:(dest,lba,n)=>{if(process.env.CDLOG)console.log('cd',(dest>>>0).toString(16),lba,n);const fd=fs.openSync(W+'ref/gate.bin','r');const b=Buffer.alloc(2048);for(let i=0;i<n;i++){fs.readSync(fd,b,0,2048,(lba+i)*2352+24);u8.set(b,dest+i*2048)}fs.closeSync(fd)},
 hw_log2:(a,b,c)=>{if(process.env.LOG2)console.log('   log2 tick',curTick,a,b,c)},
 hw_trace_rand:()=>{if(process.env.TRACE){const st=new Error().stack.split('\n').slice(2,7).map(x=>(x.match(/b2\.wasm\.(\w+)/)||[,'?'])[1]).join('<');console.log('   rand@tick',curTick,st)}},
 malloc3:(n)=>{const p=heap;heap+=(n+15)&~15;return p},
 free3:()=>0,
 bzero:(p,n)=>{mem0().fill(0,p,p+n)},
 sprintf:(d,f)=>{const s=cstr(f);const u=mem0();for(let i=0;i<=s.length;i++)u[d+i]=s.charCodeAt(i)||0;return s.length},
};
const impObj={};
for(const i of WebAssembly.Module.imports(mod)){
 (impObj[i.module]||={})[i.name]= i.kind==='function'?(impl[i.name]||(/^(Gs|Set|Load|Move|Store|Clear|draw|clear|measure|fit|Open|Read|setText|Flush|printf|modNotice|resetFlatten|modSmooth|modTamerRelook|modLook|tickColdAnimation|loadColdAnimation|setEntity|setupEntity|initializeNaming)/.test(i.name)?((...a)=>{noop.add(i.name);return 0}):((...a)=>{missing.add(i.name);trace.push(i.name);if(process.env.NOSTUB){noop.add(i.name);return 0}throw new Error('STUB '+i.name)}))):undefined;
}
let mem;
const inst=await WebAssembly.instantiate(mod,impObj);
const ex=inst.exports;mem=ex.memory;
if(!mem){console.log('no memory export');process.exit(1)}
const u8=new Uint8Array(mem.buffer),dv=new DataView(mem.buffer);
import {funcTypes} from './wtypes.mjs';
const FT=funcTypes(fs.readFileSync(W+'b2.wasm'));
// ---- table: every exported function gets an index
const tbl=ex.__indirect_function_table;const fidx={},fidxRaw={};
const ADAPT=new WebAssembly.Module(Uint8Array.from([0,0x61,0x73,0x6d,1,0,0,0,1,8,2,0x60,0,0,0x60,1,0x7f,0,2,7,1,1,0x65,1,0x66,0,0,3,2,1,1,7,5,1,1,0x67,0,1,10,6,1,4,0,0x10,0,0x0b]));
const adapted=new Set();const slots=[];const L0=tbl.length;
for(const [n,f] of Object.entries(ex)){if(typeof f==='function'){const i=tbl.length;tbl.grow(1);
 let g=f; if(FT[n]==='>'&&!process.env.NOADAPT){g=new WebAssembly.Instance(ADAPT,{e:{f}}).exports.g;adapted.add(n)}
 tbl.set(i,g);fidx[n]=i;slots.push([i,n,g!==f?'a':'f']);
 if(g!==f){const j=tbl.length;tbl.grow(1);tbl.set(j,f);fidxRaw[n]=j;slots.push([j,n,'f'])}}}
// ---- rewrite pointers in RAM image
const ram=Buffer.from(ramBuf);const R=0x80000000;
const objs=syms.objs.filter(o=>o[2]>0).map(o=>({name:o[0],addr:o[1],size:o[2]})).sort((a,b)=>a.addr-b.addr);
const fbyaddr={};for(const [n,[a,s]] of Object.entries(syms.funcs))fbyaddr[a]=n;
let nf=0,ng=0,nfmiss=0;
function findObj(v){let lo=0,hi=objs.length-1,r=-1;while(lo<=hi){const m=(lo+hi)>>1;if(objs[m].addr<=v){r=m;lo=m+1}else hi=m-1}
 for(let i=r;i>=0&&i>r-4;i--){if(v<objs[i].addr+objs[i].size)return objs[i]}return null}
// choose wasm addr per obj
function waddr(o){const l=wmap[o.name];if(!l)return null;const c=l.find(x=>x.size===o.size)||l[0];return c.addr}
const mapped=new Map();for(const o of objs){const w=waddr(o);if(w!=null)mapped.set(o,w)}
for(let off=0x10000;off<ram.length;off+=4){
 const a=R+off; if(a>=syms.textLo&&a<syms.textHi&&!findObj(a))continue; /* jump tables sit inside the text range */
 const v=ram.readUInt32LE(off); if(v<0x80010000||v>=0x80200000)continue;
 if(fbyaddr[v]!==undefined){const ho=findObj(a);const i=(ho&&/jtbl|SUB_OPCODE|OPCODE_HANDLERS/.test(ho.name)&&fidxRaw[fbyaddr[v]]!==undefined)?fidxRaw[fbyaddr[v]]:fidx[fbyaddr[v]];if(i!==undefined){ram.writeUInt32LE(i,off);nf++;(globalThis.used||=new Map()).set(fbyaddr[v],FT[fbyaddr[v]])}else nfmiss++;continue}
 const o=findObj(v);if(o&&mapped.has(o)){ram.writeUInt32LE((mapped.get(o)+(v-o.addr))>>>0,off);ng++}
}
if(process.env.SIGS){const c={};for(const [n,t] of used)(c[t]||=[]).push(n);for(const t in c)console.log(t,c[t].length,c[t].slice(0,40).join(' '))}
console.log('rewrote fn',nf,'(no wasm fn',nfmiss,') globals',ng);
// ---- load RAM at 0x80000000 (low 8 KB too), then copy globals by symbol
const P0=new Set();for(let o=0;o<u8.length;o+=4096){for(let i=o;i<o+4096;i++)if(u8[i]){P0.add(o);break}}
u8.set(ram,R);
let copied=0,unmapped=0;
for(const [o,w] of mapped){ if(w===o.addr)continue; u8.set(ram.subarray(o.addr-R,o.addr-R+o.size),w);copied++}
unmapped=objs.length-mapped.size;
if(process.env.PATCH){const {patch}=await import('./patch.mjs');patch(fs.readFileSync(W+'b2.wasm'),slots,L0,tbl.length,ex,u8,P0,process.env.PATCH)}
console.log('globals copied',copied,'unmapped',unmapped);
// ---- compare
const sym=n=>mapped.get(objs.find(o=>o.name===n));
const s16=a=>dv.getInt16(a,true),w32=a=>dv.getUint32(a,true);
const PE=sym('PARTNER_ENTITY'),CB=sym('COMBAT_DATA'),BF=sym('BATTLE_FRAME_COUNT');
function chash(){let hc=5;for(let i=0;i<0x684;i++){const o=i-0x5a0;if(o<0||o>=0xa0||(o%0x28)<4||(o%0x28)>7)hc=(hc*33+u8[CB+i])%2147483647}return 'c'+hc.toString(16)}
function scal(){
 return [w32(0x80008464).toString(16).padStart(8,'0'), s16(PE+0x4c)+'/'+s16(PE+0x4e), s16(BF), s16(CB+0x1a)+'/'+s16(CB+0x18), chash()].join(' ');
}
function refScal(l){const c=ref[l-1].split(' ');return [c[2],c[3].split(',')[0],c[5],c[6], c[7]].join(' ')}
console.log('start wasm',scal(),'| ref L'+startLine,refScal(startLine));
let ok=0;
const g=n=>ex[n];
const PADB={NONE:0,SELECT:1,START:8,UP:0x1000,RIGHT:0x2000,DOWN:0x4000,LEFT:0x8000,TRIANGLE:0x10,CIRCLE:0x20,CROSS:0x40,SQUARE:0x80,L2:0x100,R2:0x200,L1:0x400,R1:0x800};
// PAD="NONE:100 CROSS:3 ..." by tick as ticks_input.py (the pad of tick k is set before tick k runs); PADOFF shifts the schedule
const padSegs=process.env.PAD?process.env.PAD.split(' ').map(t=>{const [b,n]=t.split(':');return [b.split('+').reduce((m,x)=>m|PADB[x],0),+n]}):null;
function padAt(t){if(!padSegs)return 0;let k=t-(+process.env.PADOFF||0);for(const [m,n] of padSegs){if(k<n)return k<0?0:m;k-=n}return 0}
try{ g('hw_gte_init')();
 for(let k=1;k<=nticks;k++){
  curTick=k;g('hw_post')();if(g('hw_finished')()){console.log(k,'FINISHED: BTL_isBattleFinished set, BTL_battleMain leaves its loop (the ref log stops advancing here)');break}dv.setUint32(ex.hw_pad.value>>>0,padAt(startLine+k),true);g('hw_tick')();
  const a=scal(),b=refScal(startLine+k);
  const eq=a===b; if(eq)ok++;
  if(k<=2&&fs.existsSync(W+'ref/tick'+(20+k)+'.ram')){const rr=fs.readFileSync(W+'ref/tick'+(20+k)+'.ram');const base=objs.find(o=>o.name==='COMBAT_DATA').addr-R;const d=[];for(let i=0;i<0x684;i++)if(rr[base+i]!==u8[CB+i])d.push(i.toString(16)+':'+rr[base+i]+'>'+u8[CB+i]);console.log('  combat diffs',d.length,d.slice(0,24).join(' '))}
  console.log(k,eq?'OK ':'DIFF',a,'| ref',b);
  if(process.env.POKE){for(const p of process.env.POKE.split(' ')){const [n,so,v]=p.split(':');if(+n===startLine+k){const [sy,of]=so.split('+');dv.setInt16(sym(sy)+(+of||0),+v,true)}}}
 }
}catch(e){console.log(String(e.stack).split('\n').slice(0,8).join('\n'));try{const P=w32(sym('EFE_SCRIPT_PTR')),V=w32(sym('EFE_SCRIPT_CURRENT_VALUE'));console.log('EFE ptr',P.toString(16),'cur',V.toString(16),'words',[-4,0,4,8,12].map(d=>w32(P+d).toString(16)).join(' '))}catch(x){console.log('dbgerr',x.message)}
try{const J=sym('BTL_jtbl_80073604');console.log('jtbl',[...Array(18)].map((_,i)=>w32(J+4*i)).join(','),'tbl',tbl.length)}catch(x){}
console.log('TRAP',e.message,'last stubs:',[...new Set(trace)].join(','))}
if(process.env.EMIT){const b=dv.getUint32(0x8012ce10,true);const w=[];for(let i=0;i<10;i++)w.push(dv.getUint32(b+4*i,true).toString(16));const o=dv.getUint32(b,true);const ow=[];for(let i=0;i<8;i++)ow.push(dv.getInt32(o+4*i,true).toString(16));console.log('EMIT',b.toString(16),w.join(' '),'OWNER',ow.join(' '))}
if(process.env.HEAPDIFF){const [lo,hi]=process.env.HEAPDIFF.split(',').map(x=>parseInt(x,16));const rr=fs.readFileSync(process.env.STATEDIFF);const L=[];for(let a=lo;a<hi;a+=4){const r=rr.readUInt32LE(a-R);if(r>=0x80000000&&r<0x82000000)continue;if(r!==dv.getUint32(a,true))L.push(a)}console.log('HEAPDIFF words',L.length,L.slice(0,60).map(x=>x.toString(16)).join(' '))}
if(process.env.STATEDIFF){const rr=fs.readFileSync(process.env.STATEDIFF);const out=[];for(const [o,w] of mapped){let d=0,first=-1;for(let i=0;i+4<=o.size;i+=4){const a=rr.readUInt32LE(o.addr-R+i);if(a>=0x80000000&&a<0x82000000)continue;if(a!==dv.getUint32(w+i,true)){d++;if(first<0)first=i}}if(d)out.push([d,o.name,o.size,first])}out.sort((a,b)=>b[0]-a[0]);console.log('STATEDIFF objects differing',out.length);if(process.env.OBJ){const o=[...mapped.keys()].find(x=>x.name===process.env.OBJ),w=mapped.get(o);const r=[];let st=-1;for(let i=0;i<=o.size;i+=4){const a0=i<o.size?rr.readUInt32LE(o.addr-R+i):0;const df=i<o.size&&!(a0>=0x80000000&&a0<0x82000000)&&a0!==dv.getUint32(w+i,true);if(df&&st<0)st=i;if(!df&&st>=0){r.push(st+'-'+(i-1));st=-1}}if(process.env.OFF){const f=+process.env.OFF;const R2=[],W2=[];for(let i=0;i<32;i+=4){R2.push(rr.readUInt32LE(o.addr-R+f+i).toString(16));W2.push(dv.getUint32(w+f+i,true).toString(16))}console.log('REF ',R2.join(' '));console.log('WASM',W2.join(' '))}console.log('OBJ',o.name,r.slice(0,80).join(' '))}for(const x of out.slice(0,+process.env.TOP||25))console.log('  ',x.join(' '))}
{const m=new Uint8Array(mem.buffer);let pg=0;for(let o=0;o<m.length;o+=4096){let nz=false;for(let i=o;i<o+4096;i++)if(m[i]){nz=true;break}if(nz)pg++}console.log('non-zero 4K pages',pg,'=',(pg*4/1024).toFixed(1),'MB of',(m.length/1048576|0),'MB')}
console.log('noop stubs hit:',[...noop].join(','));console.log('matched ticks',ok,'stubs hit:',[...missing].join(','));
