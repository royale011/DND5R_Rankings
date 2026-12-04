__kernel void block_kernel(__global const uint *jobs,__global const uint *events,__global const uint *tables,
                           __global const uint *blocks,__global ulong *results){
    block_roll(jobs,events,tables,blocks,results,(uint)get_global_id(0));
}
__kernel void reduce_jobs(__global const uint *jobs,__global const ulong *blocks,__global ulong *rows){
    uint cell=(uint)get_global_id(0),job=cell/15u,col=cell%15u;
    uint start=jobs[16*job+12],count=jobs[16*job+13];ulong total=0;
    for(uint b=start;b<start+count;++b)total+=blocks[b*15+col];
    rows[cell]=total;
}
