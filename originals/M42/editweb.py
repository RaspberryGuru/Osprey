from pathlib import Path
p=Path('web')
s=Path('../CFD/web').read_text().replace('M4 &nbsp;', 'M4.2 &nbsp;').replace('Surface pressure','H-tail study').replace('1.15,.94','1.14,.86').replace('-.72,b=.63','-.68,b=.39')
s=s.replace('<button onclick="wire=', '''<button onclick="field=!field;load()">Shape / Cp</button><button onclick="wire=''')
s=s.replace('let a=', 'let field=false;let a=').replace(' let key=select.value,[positions,indices,cp]=data[key],rgb=[]',""" let key=select.value,active=field&&data[key][1],[positions,indices,cp=[]]=data[key][active?1:0],rgb=[]
 document.querySelector('section').style.display=active?'block':'none'
 document.querySelector('h1').textContent=active?'Pressure coefficient':'Shape comparison'
 """)
s=s.replace("geo.setAttribute('color',new T.Float32BufferAttribute(rgb,3))","if(active)geo.setAttribute('color',new T.Float32BufferAttribute(rgb,3));else geo.computeVertexNormals()")
s=s.replace('sc.children.forEach(o=>o.geometry.dispose());sc.clear()',"""sc.children.forEach(o=>o.geometry?.dispose());sc.clear()
 const sky=new T.HemisphereLight(0xc6e7ff,0xa7c5d5,.83),sun=new T.DirectionalLight(0xfff7e0,.83);sun.position.set(-1,-1,2);sc.add(sky,sun)
 const skin=new T.MeshStandardMaterial({color:0xcee5f2,side:T.DoubleSide,roughness:.65})""")
s=s.replace('new T.Mesh(geo,mat)','new T.Mesh(geo,active?mat:skin)').replace('mat.wireframe=wire','sc.children.forEach(o=>{if(o.material)o.material.wireframe=wire})')
s=s[:s.index(" document.getElementById('caseinfo')")]+""" document.getElementById('caseinfo').textContent=key+'  /  '+(active?'14 m/s · 6° incidence':'CFD surface · 1.80 m span')
"""+s[s.index(' draw()\n}'):]
s=s.replace('Interpolated wall values · Mesh shows triangulated faces','Shape uses input geometry · Cp uses the solver mesh')
p.write_text(s)
