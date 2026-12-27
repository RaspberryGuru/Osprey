from assess import *
def transient():
 rows=[]
 for k in [1,2,4]:
  d=Path('T'+str(k))
  a=np.loadtxt(d/'postProcessing/loads/0/coefficient.dat')
  log=(d/'forces.log').read_text()
  seconds=float(re.findall('ExecutionTime = (\\S+)',log)[-1])
  co=max(float(x) for x in re.findall('Courant Number mean: .*?max: (\\S+)',log))
  assert abs(a[-1,0]-.0004)<1e-9 and len(a)==40//k
  rows.append(dict(step_us=10*k,steps=len(a),peak_Courant=co,cpu_s=seconds,airframe_pass_cpu_h=seconds/.0004*1.35/14/3600,
    endpoint_drag_N=Q*a[-1,1],endpoint_lift_N=Q*a[-1,3],endpoint_Cm=a[-1,5]))
 save('startup',rows)
def revision():
 f=list(csv.DictReader(open('results.csv')))
 old=list(csv.DictReader(open('previous.csv')))
 rows=[]
 for r in f:
  a=next(i for i in old if i['case']==r['shape']+'Nine'+r['grid'])
  rows.append(dict(case=r['case'],old_cells=a['cells'],new_cells=r['cells'],drag_delta_N=float(r['drag'])-float(a['drag']),
     lift_delta_N=float(r['lift'])-float(a['lift']),Cm_delta=float(r['Cm'])-float(a['Cm'])))
 save('paired',rows)
if __name__=='__main__':transient();revision()
