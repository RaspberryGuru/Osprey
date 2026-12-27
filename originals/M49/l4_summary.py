"""Reproduce estimates from the two rounded console rows. No force histories inferred."""
import csv,math,json
from pathlib import Path
from mesh import raster
import numpy as np
refs=json.loads(Path('controls.json').read_text())
with open('L4-calibration.csv','w',newline='') as f:
    out=csv.writer(f)
    out.writerow(['case','angle_deg','log_drag_N','log_lift_N','log_Cm_z0','log_original_stable',
        'OpenFOAM_drag_N','OpenFOAM_lift_N','OpenFOAM_Cm','drag_error_pct','lift_error_pct',
        'estimated_Cm_z_minus52mm','Cm_error','limit_drag_pct','limit_lift_pct','limit_Cm','outer_wing_max_cells_503_to_775mm'])
    for k,D,L,Cm in [('A07',18.893,14.488,-.1622),('C2',17.378,10.053,-.1285)]:
        r=refs[k];a=math.radians(r['angle']);fx=D*math.cos(a)-L*math.sin(a)
        corrected=Cm+.052*fx/(.5*1.204*14**2*.405*.226815)
        dx=.008
        m,x,z=raster(r['p'],dx)
        y=(np.arange(m.shape[1])+.5)*dx
        x=x+(np.arange(m.shape[2])+.5)*dx
        thick=m.sum(0)[(y>.503)&(y<.775)][:,(x>-.1)&(x<.34)].max(axis=1)
        assert np.all(thick==3)
        out.writerow([k,r['angle'],D,L,Cm,False,r['D'],r['L'],r['Cm'],round(100*(D/r['D']-1),2),
            round(100*(L/r['L']-1),2),round(corrected,5),round(corrected-r['Cm'],5),25,20,.06,thick.max()])
