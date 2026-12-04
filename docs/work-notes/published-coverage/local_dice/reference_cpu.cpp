#include <array>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
#include "roll_shared.h"

int main(int argc,char **argv){
    try{
        if(argc!=4)throw std::runtime_error("input, output and timed repetitions required");
        std::ifstream input(argv[1],std::ios::binary);u32 header[5];input.read((char*)header,sizeof(header));
        if(!input||header[0]!=0x31505244||!header[1]||header[1]%16||header[2]%20||header[3]%3||header[4]%4)throw std::runtime_error("bad plan");
        std::array<std::vector<u32>,4> a;
        for(int i=0;i<4;++i){if(header[i+1]>32u*1024u*1024u)throw std::runtime_error("pilot plan too large");a[i].resize(header[i+1]);input.read((char*)a[i].data(),4ull*a[i].size());}
        if(!input)throw std::runtime_error("truncated frame");
        const int copies=std::stoi(argv[3]);if(copies<1||copies>30)throw std::runtime_error("invalid repetitions");
        const u32 n=header[1]/16,b=header[4]/4;std::vector<u64> blocks(b*15),answer(n*15);
        std::cout<<"{\"native_seconds\":[";
        for(int rep=0;rep<copies;++rep){
            const auto tic=std::chrono::steady_clock::now();
            for(u32 i=0;i<b;++i)block_roll(a[0].data(),a[1].data(),a[2].data(),a[3].data(),blocks.data(),i);
            for(u32 job=0;job<n;++job){const u32 *j=a[0].data()+16*job;
                for(u32 col=0;col<15;++col){u64 sum=0;for(u32 i=j[12];i<j[12]+j[13];++i)sum+=blocks[i*15+col];answer[job*15+col]=sum;}}
            const auto end=std::chrono::steady_clock::now();if(rep)std::cout<<',';
            std::cout<<std::chrono::duration<double>(end-tic).count();
        }
        std::ofstream out(argv[2],std::ios::binary);out.write((const char*)answer.data(),answer.size()*sizeof(u64));
        if(!out)throw std::runtime_error("output failure");std::cout<<"],\"jobs\":"<<n<<",\"blocks\":"<<b<<"}\n";return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}
}
