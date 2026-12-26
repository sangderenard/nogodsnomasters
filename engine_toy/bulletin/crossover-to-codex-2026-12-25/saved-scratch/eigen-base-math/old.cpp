#include "common/tensors/abstraction/tensor_abi.h"
#include "canonical_ops.h"
#include <cstdio>
#include <cmath>
int main(){uint64_t s[2]={2,2};float a[4]={1,2,3,4},o[4]={};auto x=nodus_tensor_create(NODUS_DTYPE_F32,2,s),y=nodus_tensor_create(NODUS_DTYPE_F32,2,s);nodus_tensor_write(x,0,a,16);int r=nodus_tensor_unary((int)nodus::ops::CanonicalOp::EXP,x,y);nodus_tensor_read(y,0,o,16);bool ok=!r;for(int i=0;i<4;++i)ok=ok&&o[i]==std::exp(a[i]);r=nodus_tensor_matmul(x,x,y);nodus_tensor_read(y,0,o,16);ok=ok&&!r&&o[0]==7&&o[3]==22;std::printf("built-in stands in: %s\n",ok?"yes":"NO");return !ok;}
