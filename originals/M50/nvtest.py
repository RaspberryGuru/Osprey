from engine import kernel
import sys
import ctypes as c, ctypes.util
lib=c.CDLL(ctypes.util.find_library('nvrtc') or 'libnvrtc.so.12')
for arch in ['sm_89','sm_90','sm_120']:
    program=c.c_void_p()
    assert lib.nvrtcCreateProgram(c.byref(program),kernel(sys.argv[1]).encode(),b'lbm.cu',0,None,None)==0
    options=(c.c_char_p*2)(('--gpu-architecture='+arch).encode(),b'--std=c++14')
    result=lib.nvrtcCompileProgram(program,2,options)
    n=c.c_size_t();lib.nvrtcGetProgramLogSize(program,c.byref(n));log=c.create_string_buffer(n.value)
    lib.nvrtcGetProgramLog(program,log)
    assert not result,log.value
    assert lib.nvrtcGetCUBINSize(program,c.byref(n))==0 and n.value>0
    print(arch,'NVRTC compilation passed',n.value,'bytes')
    lib.nvrtcDestroyProgram(c.byref(program))
