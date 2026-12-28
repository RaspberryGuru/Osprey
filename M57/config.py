#@title 1 · GPU, Drive and spending limits
DISPLAY_MODE = "live" #@param ["live", "text"]
TEST_SIZE = "validation" #@param ["validation", "four cases"]
INPUT_MODE = "auto" #@param ["auto", "require Drive results", "logged references only"]
M56_PATH = "/content/drive/MyDrive/Osprey/M56-v1/flight" #@param {type:"string"}
SAVE_TO_DRIVE = True #@param {type:"boolean"}
CU_PER_HOUR = 0.0 #@param {type:"number"}
SESSION_CU_LIMIT = 30.0 #@param {type:"number"}
BENCHMARK_MINUTES = 60 #@param {type:"number"}
BUILD_MINUTES = 150 #@param {type:"number"}
BUILD_MODE = "auto" #@param ["auto","source","release only"]
import json, time, subprocess, sys, shutil, hashlib, tempfile, os, re, math, csv, platform, signal, zipfile, tarfile, io
from pathlib import Path
from functools import lru_cache
import numpy as np
start=time.monotonic()
def check(condition,message):
    if not condition: raise RuntimeError(message)
check(CU_PER_HOUR>=0 and min(SESSION_CU_LIMIT,BENCHMARK_MINUTES,BUILD_MINUTES)>0,"Check budget settings")
check(platform.system()=='Linux' and platform.machine()=='x86_64','Choose hosted Colab Linux x86-64.')
check(shutil.which('nvidia-smi'),'Select a Colab GPU runtime. CPU fallback is disabled.')
def smi(queries):
    return subprocess.check_output(['nvidia-smi','--query-gpu='+queries,'--format=csv,noheader,nounits','-i','0'],text=True,timeout=12).strip()
name,cc,driver,total,free=map(str.strip,smi('name,compute_cap,driver_version,memory.total,memory.free').split(','))
arch=int(cc.replace('.',''))
check(arch>=75,'A CUDA GPU with compute capability 7.5 or newer is required.')
print(name,'· sm_'+str(arch),'· driver',driver,'· free',free,'of',total,'MiB')
if arch<80 or BUILD_MODE=='source': print('Source build requested or required. It may take more than an hour on a small VM.')
if not CU_PER_HOUR: print('CU rate unset. Only wall time limits apply. No automatic disconnect.')
if SAVE_TO_DRIVE:
    from google.colab import drive
    drive.mount('/content/drive')
ROOT=Path('/content/drive/MyDrive/Osprey/M57-Vela-v1' if SAVE_TO_DRIVE else '/content/M57-Vela-v1')
ROOT.mkdir(parents=True,exist_ok=True)
CACHE=Path('/content/osprey-vela-cache')
CACHE.mkdir(exist_ok=True)
WORK=Path(tempfile.mkdtemp(prefix='bench-',dir=CACHE))
print('Output',ROOT)
