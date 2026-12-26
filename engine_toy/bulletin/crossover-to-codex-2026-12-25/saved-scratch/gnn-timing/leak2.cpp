#include "common/tensors/abstraction/tensor_abi.h"
#include "canonical_ops.h"
#include <chrono>
#include <cstdio>
#include <vector>
#include <thread>
#include <atomic>
#include <windows.h>
#include <psapi.h>
#pragma comment(lib,"psapi")
double mb(){PROCESS_MEMORY_COUNTERS_EX c{};GetProcessMemoryInfo(GetCurrentProcess(),(PROCESS_MEMORY_COUNTERS*)&c,sizeof c);return c.PrivateUsage/1048576.;}
template<class F> void run(const char*n,F f){for(int part=0;part<4;++part){auto a=std::chrono::steady_clock::now();for(int k=0;k<3000;++k)f();std::printf("%-22s %d: %.2f us each, %.0f MB\n",n,part,std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-a).count()/3000,mb());}}
int main(){
 uint64_t s[2]{3,257},r[2]{1,257},o[2]{1,3},w[2]{512,257},x[2]{3,512};std::vector<float> v(512*257,1.f);
 run("create write destroy",[&]{auto t=nodus_tensor_create(1,2,s);nodus_tensor_write(t,0,v.data(),3*257*4);nodus_tensor_destroy(t);});
 auto a=nodus_tensor_create(1,2,s),b=nodus_tensor_create(1,2,r),c=nodus_tensor_create(1,2,o),d=nodus_tensor_create(1,2,x),e=nodus_tensor_create(1,2,w);
 nodus_tensor_write(a,0,v.data(),3*257*4);nodus_tensor_write(b,0,v.data(),257*4);nodus_tensor_write(c,0,v.data(),12);nodus_tensor_write(d,0,v.data(),3*512*4);nodus_tensor_write(e,0,v.data(),512*257*4);
 int add=-1,sq=-1;for(auto&op:nodus::ops::kOps){if(op.name=="add")add=op.canonical_id;if(op.name=="sqrt")sq=op.canonical_id;}
 run("add",[&]{auto t=nodus_tensor_create(1,2,s);nodus_tensor_binary(add,a,b,t);nodus_tensor_destroy(t);});
 run("sqrt",[&]{auto t=nodus_tensor_create(1,2,s);nodus_tensor_unary(sq,a,t);nodus_tensor_destroy(t);});
 run("matmul small",[&]{auto t=nodus_tensor_create(1,2,r);nodus_tensor_matmul(c,a,t);nodus_tensor_destroy(t);});
 int n=0;run("matmul large",[&]{if(++n%10)return;auto t=nodus_tensor_create(1,2,s);nodus_tensor_matmul(d,e,t);nodus_tensor_destroy(t);});
 for(int n:{1,4,8,16,23}){std::vector<std::thread> all;std::atomic<bool> go{false};std::vector<double> us(n),ua(n),um(n);
  for(int k=0;k<n;++k)all.emplace_back([&,k]{auto A=nodus_tensor_create(1,2,s);nodus_tensor_write(A,0,v.data(),3*257*4);auto C=nodus_tensor_create(1,2,o);nodus_tensor_write(C,0,v.data(),12);while(!go);
   auto T=[]{return std::chrono::steady_clock::now();};auto U=[](auto x){return std::chrono::duration<double,std::micro>(x).count()/2000;};
   auto t0=T();for(int j=0;j<2000;++j){auto t=nodus_tensor_create(1,2,s);nodus_tensor_destroy(t);}auto t1=T();auto t=nodus_tensor_create(1,2,s);auto q=nodus_tensor_create(1,2,r);auto t2=T();for(int j=0;j<2000;++j)nodus_tensor_binary(add,A,A,t);auto t3=T();for(int j=0;j<2000;++j)nodus_tensor_matmul(C,A,q);auto t4=T();us[k]=U(t1-t0);ua[k]=U(t3-t2);um[k]=U(t4-t3);});
  go=true;for(auto&t:all)t.join();double x=0,y=0,z=0;for(int k=0;k<n;++k){x+=us[k]/n;y+=ua[k]/n;z+=um[k]/n;}std::printf("%2d threads: create+destroy %.1f us, add %.1f us, matmul %.1f us\n",n,x,y,z);}
}
