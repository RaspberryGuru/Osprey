"""Test a local mass correction applied to the rest population at each cut node."""
from pathlib import Path
import subprocess
s=Path('cv.cpp').read_text().replace('double d=0,u=0,v=0,w=0,A=0','double leak=0,d=0,u=0,v=0,w=0,A=0').replace('F[3]+=h-out;','leak+=h-out;').replace('if(code>0){\n   add','if(code>0){\n   d-=leak;\n   add')
assert s.count('d-=leak')==1
Path('balance.cpp').write_text(s)
subprocess.run(['g++','-march=native','-mprefer-vector-width=512','-std=c++17','-fopenmp-simd','-O3','-ffast-math','-fPIC','-shared','balance.cpp','-o','balance.so'],check=True)
s=Path('field.py').read_text().replace('cv.so','balance.so').replace("name+='_'","name+='_rest_'")
Path('rest.py').write_text(s)
