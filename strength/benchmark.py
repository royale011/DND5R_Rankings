"""Time complete, real policy projections, optionally against the resident FP64 OpenCL matrix."""
from __future__ import annotations

from array import array
from contextlib import closing
import ctypes as C
import hashlib
import itertools
import struct
import sys
from statistics import median
from time import perf_counter

from .policy import Policy
from .scoring import Scores
from .storage import NOTES


KERNEL='''
#pragma OPENCL EXTENSION cl_khr_fp64 : enable
#pragma OPENCL FP_CONTRACT OFF
__kernel void reweight(__global const double *values, __global const uchar *tiers,
                       __global const double *ratios, __global double *out) {
    size_t i=get_global_id(0);
    out[i]=values[i]*ratios[4*(size_t)tiers[i/4]+(i%4)];
}
'''


class Resident:
    def __init__(self, scores, device_name=None):
        sys.path.insert(0,str(NOTES))
        from local_dice.opencl import Runtime,check,ptr,size,integer
        self.api=Runtime();self.check=check;self.ptr=ptr;self.size=size
        devices=self.api.devices()
        if not devices:raise RuntimeError('No OpenCL device')
        candidates=[d for d in devices if device_name is None or device_name==d[1][0]]
        if not candidates:raise RuntimeError(('OpenCL device unavailable',device_name))
        device,info=next((v for v in candidates if 'NVIDIA' in v[1][0]),candidates[0]);self.name=info[0]
        self.context=self.queue=self.program=self.kernel=None;self.buffers=[]
        self.keys=tuple(scores.base_points);self.n=len(self.keys)*4
        a=self.api;err=integer();string=C.c_char_p(KERNEL.encode());code=(C.c_char_p*1)(string)
        try:
            self.context=a.clCreateContext(None,1,C.byref(device),None,None,C.byref(err));check(err.value,'context')
            self.queue=a.clCreateCommandQueue(self.context,device,0,C.byref(err));check(err.value,'queue')
            self.program=a.clCreateProgramWithSource(self.context,1,code,None,C.byref(err));check(err.value,'source')
            check(a.clBuildProgram(self.program,1,C.byref(device),b'-cl-std=CL1.2',None,None),'build FP64 weights')
            self.kernel=a.clCreateKernel(self.program,b'reweight',C.byref(err));check(err.value,'kernel')
            for length in (self.n*8,len(self.keys),16*8,self.n*8):
                b=a.clCreateBuffer(self.context,1,length,None,C.byref(err));check(err.value,'buffer');self.buffers.append(b)
            vals=array('d',itertools.chain.from_iterable(scores.base_points[k] for k in self.keys)).tobytes()
            stages=bytes(k[1]-1 for k in self.keys)
            for i,v in enumerate((vals,stages)):
                check(a.clEnqueueWriteBuffer(self.queue,self.buffers[i],1,0,len(v),C.c_char_p(v),0,None,None),'upload matrix')
            for i,b in enumerate(self.buffers):check(a.clSetKernelArg(self.kernel,i,C.sizeof(ptr),C.byref(ptr(b))),'arg')
        except BaseException:
            self.close();raise

    def __call__(self,ratios):
        a=self.api;size=self.size;w=struct.pack('<16d',*(x for t in range(1,5) for x in ratios[t]));output=array('d',[0.])*self.n
        block=(C.c_double*self.n).from_buffer(output)
        self.check(a.clEnqueueWriteBuffer(self.queue,self.buffers[2],1,0,len(w),C.c_char_p(w),0,None,None),'weights')
        n=size(self.n);self.check(a.clEnqueueNDRangeKernel(self.queue,self.kernel,1,None,C.byref(n),None,0,None,None),'multiply')
        self.check(a.clEnqueueReadBuffer(self.queue,self.buffers[3],1,0,self.n*8,block,0,None,None),'read back')
        it=iter(output)
        return {k:[next(it),next(it),next(it),next(it)] for k in self.keys}

    def close(self):
        if self.queue:self.api.clFinish(self.queue)
        for b in self.buffers:self.api.clReleaseMemObject(b)
        self.buffers=[]
        if self.kernel:self.api.clReleaseKernel(self.kernel);self.kernel=None
        if self.program:self.api.clReleaseProgram(self.program);self.program=None
        if self.queue:self.api.clReleaseCommandQueue(self.queue);self.queue=None
        if self.context:self.api.clReleaseContext(self.context);self.context=None


def fingerprint(result):
    h=hashlib.sha256()
    for key,r in sorted(result.items()):
        h.update(str(key).encode());h.update(r.primary.environment.encode())
        for e in (r.primary,r.alternate):
            vals=(*e.party_pp,e.net_pp,e.straight,e.continuous,e.displayed_score,*e.contributions.values())
            h.update(struct.pack('<'+str(len(vals))+'d',*vals))
    return h.hexdigest()


def measure(folder,*,gpu=False):
    start=perf_counter();matrix=Scores(folder);load=perf_counter()-start
    policies=[Policy.from_dict({'groups':{'days':.60-v,'damage':v}}) for v in (0.,.05,.10,.15,.20)]
    backend=None;info={'load_s':load,'tier_party_environments':len(matrix.base_points),'cases':[]}
    if gpu:
        start=perf_counter()
        try:backend=Resident(matrix);info.update(device=backend.name,device_initialization_s=perf_counter()-start)
        except (OSError,RuntimeError) as ex:info['device_error']=str(ex)
    times={'cpu':[],'gpu':[]}
    try:
        for i,p in enumerate(policies):
            signatures=set();samples={'cpu':[],'gpu':[]};base=None
            for run in range(4):
                order=(('gpu','cpu') if run%2 else ('cpu','gpu')) if backend else ('cpu',)
                for kind in order:
                    start=perf_counter();v=matrix.evaluate(p,group_kernel=backend if kind=='gpu' else None)
                    elapsed=perf_counter()-start;samples[kind].append(elapsed);times[kind].append(elapsed)
                    f=fingerprint(v);signatures.add(f)
                    if base is None:base=v
            if len(signatures)!=1:raise ValueError(('numeric backend changes a complete score or its evidence',i))
            info['cases'].append({'policy':p.groups,'stages':len(base),'score_sha256':signatures.pop(),
                                  'seconds':{k:v for k,v in samples.items() if v}})
    finally:
        if backend:backend.close()
    info['median_s']={k:median(v) for k,v in times.items() if v}
    return info
