// Each lane represents one already requested sum of dice. No cross-lane
// state and no work on subsequent attacks, saves or choices.
__kernel void resolve(__global const uint *input,__global uint *output) {
  uint i=(uint)get_global_id(0);
  uint x=input[3*i],n=input[3*i+1],s=input[3*i+2],total=0;
  for(uint j=0;j<n;j++){
    x ^= x<<13; x ^= x>>17; x ^= x<<5;
    total+=1u+mul_hi(x,s);
  }
  output[2*i]=total;output[2*i+1]=x;
}
