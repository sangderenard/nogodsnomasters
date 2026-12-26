#include "common/tensors/abstraction/tensor_abi.h"
#include "canonical_ops.h"
#include <cstdio>
#include <cstdint>
#include <cmath>
#include <vector>
#include <random>
#include <string>
uint64_t fnv(const void*p,size_t n){uint64_t h=1469598103934665603ull;for(size_t i=0;i<n;++i)h=(h^((const uint8_t*)p)[i])*1099511628211ull;return h;}
template<class S> uint64_t make(int dt,std::vector<uint64_t> s,int seed){size_t n=1;for(auto d:s)n*=d;std::vector<S> v(n);std::mt19937 r(seed);for(size_t i=0;i<n;++i){double x=std::ldexp(double(int(r()%2001)-1000),int(r()%30)-15);v[i]=std::is_integral_v<S>?S(int(r()%200)-100):S(x);}
 if(!std::is_integral_v<S>&&n>9){v[3]=S(INFINITY);v[5]=S(NAN);v[7]=S(-0.);v[8]=S(0);}auto t=nodus_tensor_create(dt,uint32_t(s.size()),s.data());nodus_tensor_write(t,0,v.data(),n*sizeof(S));return t;}
template<class S> void all(int dt,const char*name){
 std::vector<std::vector<uint64_t>> A={{3,257},{1,257},{5},{17,9},{2,3,31},{3,257},{4,1}},B={{3,257},{1,257},{5},{17,1},{1,3,31},{1,1},{4,1}};
 for(auto&op:nodus::ops::kOps){if(op.ct_value<0||(op.arity!=1&&op.arity!=2))continue;uint64_t h=0;for(size_t k=0;k<A.size();++k){auto a=make<S>(dt,A[k],int(k)+1),b=make<S>(dt,B[k],int(k)+50),o=make<S>(dt,A[k],99);
   int ok=op.arity==1?nodus_tensor_unary(op.canonical_id,a,o):nodus_tensor_binary(op.canonical_id,a,b,o);size_t n=1;for(auto d:A[k])n*=d;std::vector<S> v(n);nodus_tensor_read(o,0,v.data(),n*sizeof(S));for(auto&x:v)if(x!=x)x=S(12345);
   h=h*31+fnv(v.data(),n*sizeof(S))+ok; if(op.arity==2)for(int l=0;l<2;++l){ok=nodus_tensor_scalar(op.canonical_id,a,3.0,l,o);nodus_tensor_read(o,0,v.data(),n*sizeof(S));for(auto&x:v)if(x!=x)x=S(12345);h=h*31+fnv(v.data(),n*sizeof(S))+ok;}
   nodus_tensor_destroy(a);nodus_tensor_destroy(b);nodus_tensor_destroy(o);}
  std::printf("%s %s %016llx\n",name,std::string(op.name).c_str(),(unsigned long long)h);}}
template<class S> void mm(int dt,const char*name){for(auto s:std::vector<std::vector<uint64_t>>{{1,1,1},{3,512,257},{1,3,257},{7,5,1},{64,64,64},{200,150,90}}){std::vector<uint64_t> sa{s[0],s[1]},sb{s[1],s[2]},so{s[0],s[2]};
  auto gen=[&](std::vector<uint64_t> d,int seed){size_t n=d[0]*d[1];std::vector<S> v(n);std::mt19937 r(seed);for(auto&x:v)x=S(double(r())/4e9-.5);auto t=nodus_tensor_create(dt,2,d.data());nodus_tensor_write(t,0,v.data(),n*sizeof(S));return t;};
  auto a=gen(sa,1),b=gen(sb,2),o=nodus_tensor_create(dt,2,so.data());int ok=nodus_tensor_matmul(a,b,o);std::vector<S> v(s[0]*s[2]);nodus_tensor_read(o,0,v.data(),v.size()*sizeof(S));std::printf("%s matmul %d %016llx\n",name,ok,(unsigned long long)fnv(v.data(),v.size()*sizeof(S)));}}
int main(){NodusTensorDesc d{};all<float>(NODUS_DTYPE_F32,"f32");all<double>(NODUS_DTYPE_F64,"f64");all<int32_t>(NODUS_DTYPE_I32,"i32");all<int64_t>(NODUS_DTYPE_I64,"i64");mm<float>(NODUS_DTYPE_F32,"f32");mm<double>(NODUS_DTYPE_F64,"f64");}
