// One deep tensor call against many shallow ones: 3 x 257 a frame, depth 1..16 stacked down the rows.
#include "common/tensors/abstraction/tensor_abi.h"
#include "canonical_ops.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <string>
#include <thread>
#include <vector>
#include <atomic>
using C=std::chrono::steady_clock;
uint64_t make(uint64_t r,uint64_t c){uint64_t s[]{r,c};auto t=nodus_tensor_create(NODUS_DTYPE_F32,2,s);std::vector<float> v(r*c,1.25f);nodus_tensor_write(t,0,v.data(),v.size()*4);return t;}
int op(const char*n){for(auto&o:nodus::ops::kOps)if(std::string(o.name)==n)return int(o.canonical_id);return -1;}
template<class F> double us(F&&f,int threads){ // the best of 7, microseconds a call, while `threads` do the same
 std::atomic<bool> stop{false};std::vector<std::thread> others;for(int k=1;k<threads;++k)others.emplace_back([&]{while(!stop)f();});
 double best=1e9;for(int t=0;t<7;++t){const int n=400;auto a=C::now();for(int k=0;k<n;++k)f();best=std::min(best,std::chrono::duration<double,std::micro>(C::now()-a).count()/n);}
 stop=true;for(auto&o:others)o.join();return best;}
int main(){const int mul=op("mul");std::printf("mul is %d\n",mul);
 for(int threads:{1,8})for(int d:{1,2,4,8,16}){
  uint64_t r=3*d;auto a=make(r,257),b=make(r,257),x=make(r,512),w=make(512,257);
  // a row's whole call: a result made, worked out, and freed
  const auto m=us([&]{uint64_t s[]{r,257};auto o=nodus_tensor_create(NODUS_DTYPE_F32,2,s);nodus_tensor_binary(mul,a,b,o);nodus_tensor_destroy(o);},threads);
  const auto p=us([&]{uint64_t s[]{r,257};auto o=nodus_tensor_create(NODUS_DTYPE_F32,2,s);nodus_tensor_matmul(x,w,o);nodus_tensor_destroy(o);},threads);
  std::printf("%d threads, depth %2d | mul %7.2f us a call, %6.2f a frame | transform %7.2f us a call, %6.2f a frame\n",threads,d,m,m/d,p,p/d);
  for(auto t:{a,b,x,w})nodus_tensor_destroy(t);}
}
