import fs from 'fs';
export function funcTypes(buf){ // returns {exportName: "(i32,i32)->i32"}
 let p=8;const u=()=>{let r=0,s=0,b;do{b=buf[p++];r|=(b&127)<<s;s+=7}while(b&128);return r>>>0};
 const str=()=>{const n=u();const s=Buffer.from(buf.subarray(p,p+n)).toString();p+=n;return s};
 const types=[],funcs=[],exps={};let nimp=0;const nm={0x7f:'i',0x7e:'l',0x7d:'f',0x7c:'d'};
 while(p<buf.length){const id=buf[p++];const sz=u();const end=p+sz;
  if(id===1){const n=u();for(let i=0;i<n;i++){p++;const np=u();const ps=[];for(let j=0;j<np;j++)ps.push(nm[buf[p++]]);const nr=u();const rs=[];for(let j=0;j<nr;j++)rs.push(nm[buf[p++]]);types.push(ps.join('')+'>'+rs.join(''))}}
  else if(id===2){const n=u();for(let i=0;i<n;i++){str();str();const k=buf[p++];if(k===0){funcs.push(types[u()]);nimp++}else if(k===1){p++;const f=u();u();if(f&1)u()}else if(k===2){const f=u();u();if(f&1)u()}else if(k===3){p+=2}}}
  else if(id===3){const n=u();for(let i=0;i<n;i++)funcs.push(types[u()])}
  else if(id===7){const n=u();for(let i=0;i<n;i++){const name=str();const k=buf[p++];const idx=u();if(k===0)exps[name]=funcs[idx]}}
  p=end}
 return exps}
