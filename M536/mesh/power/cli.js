'use strict';
const fs=require('node:fs'),path=require('node:path');
const code=['bemt.js','power.js'].map(file=>fs.readFileSync(path.join(__dirname,file),'utf8')).join('\n');
const lib=new Function('"use strict";\n'+code+'\nreturn {BASE,REF,budget,evaluate,category,annuli,diskCase,bladeElement,mapAt,lookup,pairAt,syntheticProp,dragScreen,coefficients,validateCase}')();
const db=require('./catalogue.json').concat(require('./apc.json'));
module.exports={...lib,db};
if(require.main===module){
 const [key='apce_12x8',infile]=process.argv.slice(2);
 const c={...lib.BASE,...(infile?JSON.parse(fs.readFileSync(infile,'utf8')):{})};
 const ids=/^custom:([\d.]+)x([\d.]+)x([23])$/.exec(key);
 const props=key==='all'?db:[ids?lib.syntheticProp(+ids[1],+ids[2],+ids[3]):db.find(p=>p.id===key)];
 if(!props[0])throw Error('No such propeller. Use all, a catalogue ID or custom:9x5x3.');
 const results=props.map(p=>lib.evaluate(p,c));
 if(key==='all'){
  const list=results.map(({p,...r})=>({id:p.id,name:p.name,source:p.source,...r}));
  console.log(JSON.stringify({inputs:c,results:list},null,2));
 }else{
  const v=results[0];if(!v.ok)throw Error(v.reason);
  console.log(JSON.stringify(lib.diskCase(v,c,db),null,2));
 }
}
