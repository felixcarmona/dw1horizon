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
const adapted=new Set();
for(const [n,f] of Object.entries(ex)){if(typeof f==='function'){const i=tbl.length;tbl.grow(1);
 let g=f; if(FT[n]==='>'&&!process.env.NOADAPT){g=new WebAssembly.Instance(ADAPT,{e:{f}}).exports.g;adapted.add(n)}
 tbl.set(i,g);fidx[n]=i;
 if(g!==f){const j=tbl.length;tbl.grow(1);tbl.set(j,f);fidxRaw[n]=j}}}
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
u8.set(ram,R);
let copied=0,unmapped=0;
for(const [o,w] of mapped){ if(w===o.addr)continue; u8.set(ram.subarray(o.addr-R,o.addr-R+o.size),w);copied++}
unmapped=objs.length-mapped.size;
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
ex.hw_pad&&0;
try{ g('hw_gte_init')();
 for(let k=1;k<=nticks;k++){
  curTick=k;g('hw_post')();g('hw_tick')();
  const a=scal(),b=refScal(startLine+k);
  const eq=a===b; if(eq)ok++;
  if(k<=2&&fs.existsSync(W+'ref/tick'+(20+k)+'.ram')){const rr=fs.readFileSync(W+'ref/tick'+(20+k)+'.ram');const base=objs.find(o=>o.name==='COMBAT_DATA').addr-R;const d=[];for(let i=0;i<0x684;i++)if(rr[base+i]!==u8[CB+i])d.push(i.toString(16)+':'+rr[base+i]+'>'+u8[CB+i]);console.log('  combat diffs',d.length,d.slice(0,24).join(' '))}
  console.log(k,eq?'OK ':'DIFF',a,'| ref',b);
 }
}catch(e){console.log(String(e.stack).split('\n').slice(0,8).join('\n'));try{const P=w32(sym('EFE_SCRIPT_PTR')),V=w32(sym('EFE_SCRIPT_CURRENT_VALUE'));console.log('EFE ptr',P.toString(16),'cur',V.toString(16),'words',[-4,0,4,8,12].map(d=>w32(P+d).toString(16)).join(' '))}catch(x){console.log('dbgerr',x.message)}
try{const J=sym('BTL_jtbl_80073604');console.log('jtbl',[...Array(18)].map((_,i)=>w32(J+4*i)).join(','),'tbl',tbl.length)}catch(x){}
console.log('TRAP',e.message,'last stubs:',[...new Set(trace)].join(','))}
{const m=new Uint8Array(mem.buffer);let pg=0;for(let o=0;o<m.length;o+=4096){let nz=false;for(let i=o;i<o+4096;i++)if(m[i]){nz=true;break}if(nz)pg++}console.log('non-zero 4K pages',pg,'=',(pg*4/1024).toFixed(1),'MB of',(m.length/1048576|0),'MB')}
console.log('noop stubs hit:',[...noop].join(','));console.log('matched ticks',ok,'stubs hit:',[...missing].join(','));
