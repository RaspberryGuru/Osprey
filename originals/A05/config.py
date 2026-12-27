import os
location=os.getenv('CAMERA','Belly')
belly=location=='Belly'
X,Z=(74,-223) if belly else (-436,-158)
