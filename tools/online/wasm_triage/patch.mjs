import fs from 'fs';
export function patch(buf,slots,L0,L1,ex,u8,P0,out){
 let p=8;const u=()=>{let r=0,s=0,b;do{b=buf[p++];r|=(b&127)<<s;s+=7}while(b&128);return r>>>0};
 const enc=(n)=>{const a=[];do{let b=n&127;n>>>=7;if(n)b|=128;a.push(b)}while(n);return a};
 const sleb=(n)=>{const a=[];while(true){let b=n&127;n>>=7;if((n===0&&!(b&64))||(n===-1&&(b&64))){a.push(b);break}a.push(b|128)}return a};
 const str=()=>{const n=u();const s=Buffer.from(buf.subarray(p,p+n)).toString();p+=n;return s};
 const secs=[];const types=[];let nimp=0,ndef=0;const expIdx={};
 while(p<buf.length){const id=buf[p++];const sz=u();const st=p;const end=p+sz;
  if(id===1){const n=u();for(let i=0;i<n;i++){const a=p;p++;const np=u();p+=np;const nr=u();p+=nr;types.push(Buffer.from(buf.subarray(a,p)).toString('hex'))}}
  else if(id===2){const n=u();for(let i=0;i<n;i++){str();str();const k=buf[p++];if(k===0){u();nimp++}else if(k===1){p++;const f=u();u();if(f&1)u()}else if(k===2){const f=u();u();if(f&1)u()}else if(k===3){p+=2}}}
  else if(id===3){ndef=u()}
  else if(id===7){const n=u();for(let i=0;i<n;i++){const name=str();const k=buf[p++];const idx=u();if(k===0)expIdx[name]=idx}}
  secs.push({id,payload:buf.subarray(st,end)});p=end}
 const nf=nimp+ndef;
 // type (i32)->()
 const want=Buffer.from([0x60,1,0x7f,0]).toString('hex');
 let ti=types.indexOf(want);const addType=ti<0;if(addType)ti=types.length;
 const ads=slots.filter(s=>s[2]==='a');
 const adIdx={};ads.forEach((s,k)=>adIdx[s[1]]=nf+k);
 const get=id=>secs.findIndex(s=>s.id===id);
 const cat=(...a)=>Buffer.concat(a.map(x=>Buffer.isBuffer(x)?x:Buffer.from(x)));
 const rdn=(b)=>{let r=0,s=0,i=0,x;do{x=b[i++];r|=(x&127)<<s;s+=7}while(x&128);return [r>>>0,i]};
 const bump=(id,add,extra)=>{const k=get(id);const [n,l]=rdn(secs[k].payload);secs[k].payload=cat(enc(n+add),secs[k].payload.subarray(l),extra)};
 if(addType)bump(1,1,[0x60,1,0x7f,0]);
 bump(3,ads.length,ads.flatMap(()=>enc(ti)));
 bump(10,ads.length,ads.flatMap(s=>{const body=[0,0x10,...enc(expIdx[s[1]]),0x0b];return [...enc(body.length),...body]}));
 // table limits
 {const k=get(4);const pl=secs[k].payload;const [n,l]=rdn(pl);if(n!==1)throw 'tables '+n;let q=l;const et=pl[q++];const fl=pl[q++];const [mn,l2]=rdn(pl.subarray(q));const rest=pl.subarray(q+l2);let rest2=rest;if(fl&1){const [mx,l3]=rdn(rest);rest2=cat(enc(Math.max(mx,L1)),rest.subarray(l3))}
  secs[k].payload=cat(enc(1),[et,fl],enc(Math.max(mn,L1)),rest2)}
 // elem segment
 const fi=slots.map(s=>s[2]==='a'?adIdx[s[1]]:expIdx[s[1]]);
 // slots are consecutive from L0
 slots.forEach((s,i)=>{if(s[0]!==L0+i)throw 'slot order'});
 const seg=cat([0x00,0x41],sleb(L0),[0x0b],enc(fi.length),fi.flatMap(enc));
 let ek=get(9);if(ek>=0)bump(9,1,seg);else{const at=secs.findIndex(s=>s.id===12||s.id===10);secs.splice(at,0,{id:9,payload:cat(enc(1),seg)})}
 const outb=cat(buf.subarray(0,8),...secs.map(s=>cat([s.id],enc(s.payload.length),s.payload)));
 fs.writeFileSync(out+'.wasm',outb);
 // image
 const recs=[];let n=0;for(let o=0;o<u8.length;o+=4096){let nz=false;for(let i=o;i<o+4096;i++)if(u8[i]){nz=true;break}
  if(nz||P0.has(o)){const h=Buffer.alloc(4);h.writeUInt32LE(o);recs.push(h,Buffer.from(u8.subarray(o,o+4096)));n++}}
 fs.writeFileSync(out+'.img',Buffer.concat(recs));
 console.log('PATCHED wasm',outb.length,'adapters',ads.length,'table',L0,'->',L1,'pages',n);
}
