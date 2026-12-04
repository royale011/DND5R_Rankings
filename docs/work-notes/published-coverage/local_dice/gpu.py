"""Persistent OpenCL context for the fixed-draw, integer-only D&D physical kernel."""
import ctypes as C
from pathlib import Path
import struct

from .opencl import Runtime,check,ptr,size,integer

HERE=Path(__file__).resolve().parent


class Session:
    def __init__(self,device_name,limit_bytes=64*1024**2):
        self.cl=Runtime();self.context=None;self.queue=None;self.program=None;self.kernels=[];self.buffers=[];self.limit=limit_bytes
        match=next(((d,p) for d,p in self.cl.devices() if p[0]==device_name),None)
        if match is None:raise RuntimeError('Validated GPU unavailable')
        device,self.properties=match;h=self.cl;err=integer()
        try:
            self.context=h.clCreateContext(None,1,C.byref(device),None,None,C.byref(err));check(err.value,'context')
            self.queue=h.clCreateCommandQueue(self.context,device,0,C.byref(err));check(err.value,'queue')
            source=((HERE/'roll_shared.h').read_text('utf8')+'\n'+(HERE/'roll.cl').read_text('utf8')).encode()
            texts=(C.c_char_p*1)(source);self.program=h.clCreateProgramWithSource(self.context,1,texts,None,C.byref(err));check(err.value,'program')
            status=h.clBuildProgram(self.program,1,C.byref(device),b'-cl-std=CL1.2',None,None)
            if status:
                log=C.create_string_buffer(8192);h.clGetProgramBuildInfo(self.program,device,0x1183,len(log),log,None)
                raise RuntimeError(('OpenCL build',status,log.value.decode(errors='replace')))
            for name in ('block_kernel','reduce_jobs'):
                kernel=h.clCreateKernel(self.program,name.encode(),C.byref(err));check(err.value,name);self.kernels.append(kernel)
        except Exception:self.close();raise

    def _allocate(self,lengths):
        if sum(lengths)>self.limit:raise MemoryError('Native batch exceeds its buffer allowance')
        h=self.cl;err=integer()
        # Reallocate as one family when retaining previous larger buffers would
        # exceed the total allowance, even though the current batch fits it.
        max_final=sum(max(n,self.buffers[i][0] if i<len(self.buffers) else 0) for i,n in enumerate(lengths))
        growing=[self.buffers[i][0] for i,n in enumerate(lengths) if i<len(self.buffers) and self.buffers[i][0]<n]
        if max_final+max(growing,default=0)>self.limit:
            for _,m in self.buffers:h.clReleaseMemObject(m)
            self.buffers=[]
        for i,n in enumerate(lengths):
            if i<len(self.buffers) and self.buffers[i][0]>=n:continue
            new=ptr(h.clCreateBuffer(self.context,4 if i<4 else 1,n,None,C.byref(err)));check(err.value,'buffer')
            if i==len(self.buffers):self.buffers.append((n,new))
            else:
                h.clReleaseMemObject(self.buffers[i][1]);self.buffers[i]=(n,new)

    def execute(self,raw):
        h=self.cl;magic,nj,ne,np,nb=struct.unpack_from('<5I',raw)
        if magic!=0x31505244 or nj%16 or ne%20 or np%3 or nb%4 or len(raw)!=20+4*(nj+ne+np+nb):raise ValueError('Malformed native frame')
        jobs=nj//16;blocks=nb//4;out=C.create_string_buffer(jobs*15*8)
        widths=[4*n for n in (nj,ne,np,nb)];self._allocate([*widths,blocks*15*8,len(out)])
        stable=C.c_char_p(raw);address=C.cast(stable,ptr).value;offset=20
        try:
            for i,n in enumerate(widths):
                check(h.clEnqueueWriteBuffer(self.queue,self.buffers[i][1],0,0,n,ptr(address+offset),0,None,None),'write');offset+=n
            for kernel,indices,global_size in ((self.kernels[0],(0,1,2,3,4),blocks),(self.kernels[1],(0,4,5),15*jobs)):
                for position,i in enumerate(indices):check(h.clSetKernelArg(kernel,position,C.sizeof(ptr),C.byref(self.buffers[i][1])),'arg')
                count=size(global_size);check(h.clEnqueueNDRangeKernel(self.queue,kernel,1,None,C.byref(count),None,0,None,None),'dispatch')
            check(h.clEnqueueReadBuffer(self.queue,self.buffers[5][1],1,0,len(out),out,0,None,None),'read')
        except Exception:
            # Keep the Python input bytes alive until all queued nonblocking
            # copies have finished, including a partial-write failure.
            h.clFinish(self.queue);raise
        return out.raw

    def close(self):
        h=self.cl
        if self.queue:h.clFinish(self.queue)
        for _,m in self.buffers:h.clReleaseMemObject(m)
        self.buffers=[]
        for k in self.kernels:h.clReleaseKernel(k)
        self.kernels=[]
        if self.program:h.clReleaseProgram(self.program);self.program=None
        if self.queue:h.clReleaseCommandQueue(self.queue);self.queue=None
        if self.context:h.clReleaseContext(self.context);self.context=None
