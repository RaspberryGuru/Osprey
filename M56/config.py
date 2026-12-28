#@title 1 · Select campaign and enter the runtime's displayed CU rate
MODE = "flight" #@param ["flight","box"]
HOURS = 10.0 #@param {type:"number"}
CU_LIMIT = 100.0 #@param {type:"number"}
CU_HOUR = 0.0 #@param {type:"number"}
GPU = True #@param {type:"boolean"}
TRANSIENT = True #@param {type:"boolean"}
SAVE_TO_DRIVE = True #@param {type:"boolean"}
import sys, os, subprocess, shutil
if 'google.colab' in sys.modules and SAVE_TO_DRIVE:
    from google.colab import drive
    drive.mount('/content/drive')
    ROOT='/content/drive/MyDrive/Osprey/M56-v1'
else:
    ROOT=os.getenv('M56_ROOT','Osprey-M56-local')
if shutil.which('nvidia-smi') and subprocess.run(['nvidia-smi','-L'],capture_output=True).stdout.strip() and CU_HOUR<=0:
    raise ValueError('Enter the CU/h displayed in Colab in CU_HOUR, then Run all. CPU is recommended.')
