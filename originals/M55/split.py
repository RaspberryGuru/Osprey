from metrics import *
def distribution(case):
 p=Path(case)
 v=check(case)
 a=np.load(p/'wall.npz')
 f=a['F'][:,1];g=a['p']
 L=loads(case)[-1,2]
 D=loads(case)[-1,1]
 cols={}
 for key,mask in [('suction',g<0),('positive',g>=0)]:
    cols[key+'_N']=f[mask].sum()
    cols[key+'_up_N']=f[mask&(f>0)].sum()
    cols[key+'_down_N']=f[mask&(f<0)].sum()
 cols['net_positive_fraction']=cols['positive_N']/f.sum()
 cols['shear_L_N']=L-f.sum()
 log=(p/'forces.log').read_text()
 pres=qS*np.array([tail(r'\bC'+i+r' +: [^\n]+?pressure: (\S+)',log) for i in 'dl'])
 cols['force_error_N']=max(abs(pres-a['F'].sum(0)))
 assert cols['force_error_N']<1e-5
 v.update(cols)
 v['aero_power_W']=14*v['drag_N']
 v['speed_if_CL_fixed']=14*np.sqrt(37.33/v['lift_N'])
 v['power_if_coeffs_fixed']=v['aero_power_W']*(37.33/v['lift_N'])**1.5
 return v
if __name__=='__main__':
 data=[distribution(c) for c in sys.argv[1:]];save(data,'split.csv')
 for r in data:print(r['case'],r['steady'],*[round(r[k],4) for k in ('lift_N','drag_N','Cm','suction_N','positive_N','net_positive_fraction','speed_if_CL_fixed','power_if_coeffs_fixed')])
