// Exchange one deterministic geometry per process. No temporary model files.
const fs=require('fs');
const {p,id}=JSON.parse(fs.readFileSync(0,'utf8'));
const {aircraft}=require('./engine.js');
const model=aircraft(p,id);
const mass=require('./mass.js')(model);
process.stdout.write(JSON.stringify({model,mass}));
