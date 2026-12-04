"""Small persistent-context OpenCL 1.2 benchmark, with no dependency on PyOpenCL or an SDK."""
import ctypes as C
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parent
ptr=C.c_void_p;uint=C.c_uint;integer=C.c_int;size=C.c_size_t;ulong=C.c_uint64
pp=C.POINTER(ptr);pu=C.POINTER(uint);pi=C.POINTER(integer);ps=C.POINTER(size)


class Runtime:
    def __init__(self):
        self.lib=C.WinDLL('OpenCL.dll') if os.name=='nt' else C.CDLL('libOpenCL.so.1')
        def declare(n,result,*args):
            f=getattr(self.lib,n);f.restype=result;f.argtypes=list(args);setattr(self,n,f)
        declare('clGetPlatformIDs',integer,uint,pp,pu);declare('clGetDeviceIDs',integer,ptr,ulong,uint,pp,pu)
        declare('clGetDeviceInfo',integer,ptr,uint,size,ptr,ps)
        declare('clCreateContext',ptr,ptr,uint,pp,ptr,ptr,pi);declare('clCreateCommandQueue',ptr,ptr,ptr,ulong,pi)
        declare('clCreateProgramWithSource',ptr,ptr,uint,C.POINTER(C.c_char_p),ps,pi)
        declare('clBuildProgram',integer,ptr,uint,pp,C.c_char_p,ptr,ptr);declare('clGetProgramBuildInfo',integer,ptr,ptr,uint,size,ptr,ps)
        declare('clCreateKernel',ptr,ptr,C.c_char_p,pi);declare('clCreateBuffer',ptr,ptr,ulong,size,ptr,pi)
        declare('clSetKernelArg',integer,ptr,uint,size,ptr)
        declare('clEnqueueWriteBuffer',integer,ptr,ptr,uint,size,size,ptr,uint,pp,pp);declare('clEnqueueReadBuffer',integer,ptr,ptr,uint,size,size,ptr,uint,pp,pp)
        declare('clEnqueueNDRangeKernel',integer,ptr,ptr,uint,ps,ps,ps,uint,pp,pp)
        declare('clFinish',integer,ptr);declare('clGetEventProfilingInfo',integer,ptr,uint,size,ptr,ps)
        for n in ('MemObject','Kernel','CommandQueue','Program','Context','Event'):declare('clRelease'+n,integer,ptr)
    def devices(self):
        n=uint();check(self.clGetPlatformIDs(0,None,C.byref(n)),'platform count');plats=(ptr*n.value)();check(self.clGetPlatformIDs(n,plats,None),'platforms');out=[]
        for p in plats:
            count=uint();status=self.clGetDeviceIDs(p,4,0,None,C.byref(count))
            if status==-1:continue
            check(status,'device count');ds=(ptr*count.value)();check(self.clGetDeviceIDs(p,4,count,ds,None),'devices')
            for d in ds:
                props=[]
                for tag in (0x102b,0x102c,0x102d,0x102f):
                    length=size();check(self.clGetDeviceInfo(d,tag,0,None,C.byref(length)),'device info');s=C.create_string_buffer(length.value)
                    check(self.clGetDeviceInfo(d,tag,length,s,None),'device info');props.append(s.value.decode(errors='replace'))
                out.append((ptr(d),props))
        return out


def check(status,action):
    if status:raise RuntimeError((action,status))

