'use strict';
// PT01 is an in-process, little-endian control plane. WebGPU sees typed data only.
const PT = (() => {
 const magic=0x31305450, ack=0x31304150;
 function check(ok,message){if(!ok) throw Error('PT01 · '+message)}
 check(new Uint8Array(new Uint32Array([1]).buffer)[0]===1,'little endian required');
 function packed(ids,src,dst){
   check(src instanceof Float32Array && ids instanceof Uint32Array && dst instanceof Uint32Array &&
     dst.length===2*ids.length && ids.length>0,'patch size');
   const bits=new Uint32Array(src.buffer,src.byteOffset,src.length);
   let last=-1;
   for(let j=0;j<ids.length;j++){
     const i=ids[j];
     check(i>last && i<src.length,'indices must increase within bounds');
     dst[2*j]=i; dst[2*j+1]=bits[i]; last=i;
   }
   return dst;
 }
 class Channel{
   constructor(epoch,id,n,plans){
     for(const v of [epoch,id,n])check(v>0 && v===(v>>>0),'invalid resource');
     this.epoch=epoch;this.id=id;this.n=n;this.plans=plans;
     this.seq=1;this.rev=0;this.active=false;this.dead=false;
   }
   frame(op){return new Uint32Array([magic,op,this.seq,this.epoch,this.id,this.rev,this.n,this.plans[op]?.size])}
   validate(h,payload){
     check(!this.active && !this.dead,'inactive or busy');
     check(h instanceof Uint32Array && h.length===8 && h[0]===magic,'bad frame');
     const p=this.plans[h[1]];
     check(p && h[2]===this.seq && h[3]===this.epoch && h[4]===this.id &&
       h[5]===this.rev && h[6]===this.n && h[7]===p.size,'stale or invalid command');
     check(payload.length===p.writes.length,'bad payload count');
     for(let j=0;j<payload.length;j++){
       const v=payload[j], b=p.writes[j];
       check(v instanceof b.type && v.byteLength===b.size,'payload type or size');
       if(b.fixed)check(v===b.fixed,'immutable buffer mismatch');
       if(b.patch){
         let prev=-1;
         for(let i=0;i<v.length;i+=2){
           check(v[i]>prev && v[i]<this.n,'invalid patch index');prev=v[i];
         }
       }
     }
     return p;
   }
   async send(h,payload,consume){
     const p=this.validate(h,payload),seq=this.seq,op=h[1];
     this.active=true;
     try{
       const value=await p.invoke(payload,consume);
       check(!this.dead,'retired before completion');
       const reply=new Uint32Array([ack,op,seq,this.epoch,this.id,++this.rev,p.bytes,p.read]);
       if(++this.seq>0xffffffff)this.dead=true;
       return {reply,value};
     }catch(e){this.dead=true;throw e}
     finally{this.active=false}
   }
   retire(){this.dead=true}
 }
 async function test(){
   const spec={1:{size:8,bytes:8,read:4,writes:[{size:8,type:Uint32Array,patch:true}],invoke:async()=>3}};
   let rejects=0;
   async function reject(fn){try{await fn()}catch(e){if(e.message.startsWith('PT01')){rejects++;return}throw e}throw Error('Unsafe frame accepted')}
   const a=new Channel(1,1,5,spec),h=a.frame(1),data=[new Uint32Array([0,4])];
   for(let i=0;i<8;i++){const bad=h.slice();bad[i]++;await reject(()=>a.send(bad,data))}
   await reject(()=>a.send(h,[new Uint32Array(1)]));
   await reject(()=>a.send(h,[new Uint32Array([5,0])]));
   await reject(()=>packed(new Uint32Array([1,1]),new Float32Array(2),new Uint32Array(4)));
   const pending=a.send(h,data);await reject(()=>a.send(h,data));
   const {reply}=await pending;
   check(reply[0]===ack && reply[2]===1 && reply[5]===1,'bad acknowledgment');
   await reject(()=>a.send(h,data));
   const next=new Channel(2,1,5,spec);await reject(()=>next.send(h,data));
   a.retire();await reject(()=>a.send(a.frame(1),data));
   return rejects;
 }
 return {Channel,packed,test,check};
})();

class Adapter{
 constructor(device,api){this.dev=device;this.api=api;this.q=device.queue;this.pipes={};this.pool=[];this.groups=new Map();this.id=0;this.pass=null}
 async init(shaders){
   for(const [key,code] of Object.entries(shaders)){
     const module=this.dev.createShaderModule({code,label:key});
     this.pipes[key]=await this.dev.createComputePipelineAsync({layout:'auto',compute:{module,entryPoint:'main'}});
   }
 }
 buf(v,upload=true){
   const size=typeof v==='number'?v*4:v.byteLength;
   const b=this.dev.createBuffer({size,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC|GPUBufferUsage.COPY_DST});
   this.pool.push(b);
   if(typeof v!=='number' && upload)this.q.writeBuffer(b,0,v);
   return b;
 }
 clear(){for(const b of this.pool)b.destroy();this.pool=[]}
 kernel(key,n,...buffers){
   const pipe=this.pipes[key],group=this.dev.createBindGroup({layout:pipe.getBindGroupLayout(0),
     entries:buffers.map((buffer,binding)=>({binding,resource:{buffer}}))});
   return {pipe,group,n};
 }
 encode(enc,ops){
   if(!ops.length)return;
   const pass=enc.beginComputePass();this.pass=pass;
   for(const {pipe,group,n} of ops){
     pass.setPipeline(pipe);pass.setBindGroup(0,group);
     if(this.api.osprey_dispatch(1n,n)!==Math.ceil(n/128))throw Error('Blood rejected dispatch');
   }
   this.pass=null;pass.end();
 }
 // A plan fixes all bindings and readback lengths before a timed request.
 plan(ch,op,writes,batches,output,bytes=output?.size||0){
   const stage=bytes?this.dev.createBuffer({size:bytes,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ}):null;
   if(stage)this.pool.push(stage);
   const layout=writes.map(([buffer,type=Float32Array,fixed=null,patch=false])=>({buffer,type,fixed,patch,size:buffer.size}));
   const size=layout.reduce((v,b)=>v+b.size,0);
   PT.check(!ch.plans[op] && (!bytes||bytes<=output.size),'bad plan');
   ch.plans[op]={writes:layout,bytes:size,size,read:bytes,invoke:async(payload,consume)=>{
     for(let j=0;j<layout.length;j++)this.q.writeBuffer(layout[j].buffer,0,payload[j]);
     for(let i=0;i<batches.length;i++){
       const enc=this.dev.createCommandEncoder();
       this.encode(enc,batches[i]);
       const last=i===batches.length-1;
       if(last && stage)enc.copyBufferToBuffer(output,0,stage,0,bytes);
       this.q.submit([enc.finish()]);
       if(!last||!stage)await this.q.onSubmittedWorkDone();
     }
     if(!stage)return;
     await stage.mapAsync(GPUMapMode.READ);
     try{
       const view=new Float32Array(stage.getMappedRange());
       return consume?consume(view):view.slice();
     }finally{stage.unmap()}
   }};
   return (payload=[],consume)=>ch.send(ch.frame(op),payload,consume);
 }
 channel(n){return new PT.Channel(1,++this.id,n,{})}
}
