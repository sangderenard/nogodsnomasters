source_filename = "turing.ssa-llvm.room_edit_row"

target triple = "x86_64-windows-gnu"

declare double @acos(double)
declare double @acosh(double)
declare double @asin(double)
declare double @asinh(double)
declare double @atan(double)
declare double @atan2(double, double)
declare double @atanh(double)
declare double @cos(double)
declare double @cosh(double)
declare double @exp(double)
declare double @llvm.ceil.f64(double)
declare double @llvm.copysign.f64(double, double)
declare double @llvm.fabs.f64(double)
declare double @llvm.floor.f64(double)
declare double @llvm.rint.f64(double)
declare double @llvm.sqrt.f64(double)
declare double @llvm.trunc.f64(double)
declare double @log(double)
declare double @pow(double, double)
declare double @sin(double)
declare double @sinh(double)
declare double @tan(double)
declare double @tanh(double)

define internal void @binary_double(ptr %a, ptr %b, ptr %out, i32 %n, i32 %op) {
entry:
  br label %loop.header

loop.header:
  %i = phi i32 [ 0, %entry ], [ %i.next, %loop.body ]
  %continue = icmp slt i32 %i, %n
  br i1 %continue, label %loop.body, label %exit

loop.body:
  %i64 = sext i32 %i to i64
  %a.ptr = getelementptr inbounds double, ptr %a, i64 %i64
  %b.ptr = getelementptr inbounds double, ptr %b, i64 %i64
  %out.ptr = getelementptr inbounds double, ptr %out, i64 %i64
  %a.value = load double, ptr %a.ptr, align 8
  %b.value = load double, ptr %b.ptr, align 8
  %result = call double @binary_value(double %a.value, double %b.value, i32 %op)
  store double %result, ptr %out.ptr, align 8
  %i.next = add nsw i32 %i, 1
  br label %loop.header

exit:
  ret void
}

define internal void @binary_scalar_double(
    ptr %a, double %b, ptr %out, i32 %n, i32 %op, i32 %reverse) {
entry:
  %is.reverse = icmp ne i32 %reverse, 0
  br label %loop.header

loop.header:
  %i = phi i32 [ 0, %entry ], [ %i.next, %loop.body ]
  %continue = icmp slt i32 %i, %n
  br i1 %continue, label %loop.body, label %exit

loop.body:
  %i64 = sext i32 %i to i64
  %a.ptr = getelementptr inbounds double, ptr %a, i64 %i64
  %out.ptr = getelementptr inbounds double, ptr %out, i64 %i64
  %a.value = load double, ptr %a.ptr, align 8
  %left = select i1 %is.reverse, double %b, double %a.value
  %right = select i1 %is.reverse, double %a.value, double %b
  %result = call double @binary_value(double %left, double %right, i32 %op)
  store double %result, ptr %out.ptr, align 8
  %i.next = add nsw i32 %i, 1
  br label %loop.header

exit:
  ret void
}

define internal double @binary_value(double %a, double %b, i32 %op) {
entry:
  switch i32 %op, label %invalid [
    i32 0, label %add
    i32 1, label %sub
    i32 2, label %mul
    i32 3, label %div
    i32 4, label %pow
    i32 5, label %mod
    i32 6, label %floordiv
    i32 20, label %lt
    i32 21, label %le
    i32 22, label %gt
    i32 23, label %ge
    i32 24, label %eq
    i32 25, label %ne
    i32 26, label %maximum
    i32 27, label %minimum
    i32 42, label %bitand
    i32 43, label %bitor
    i32 44, label %bitxor
    i32 45, label %shl
    i32 46, label %shr
    i32 47, label %logical_and
    i32 48, label %logical_or
    i32 50, label %atan2
    i32 51, label %copysign
  ]

add:
  %add.value = fadd reassoc nsz arcp contract afn double %a, %b
  ret double %add.value
sub:
  %sub.value = fsub reassoc nsz arcp contract afn double %a, %b
  ret double %sub.value
mul:
  %mul.value = fmul reassoc nsz arcp contract afn double %a, %b
  ret double %mul.value
div:
  %div.value = fdiv reassoc nsz arcp contract afn double %a, %b
  ret double %div.value
pow:
  %pow.value = call double @pow(double %a, double %b)
  ret double %pow.value
mod:
  %mod.quotient = fdiv reassoc nsz arcp contract afn double %a, %b
  %mod.floor = call double @llvm.floor.f64(double %mod.quotient)
  %mod.product = fmul reassoc nsz arcp contract afn double %mod.floor, %b
  %mod.value = fsub reassoc nsz arcp contract afn double %a, %mod.product
  ret double %mod.value
floordiv:
  %floordiv.quotient = fdiv reassoc nsz arcp contract afn double %a, %b
  %floordiv.value = call double @llvm.floor.f64(double %floordiv.quotient)
  ret double %floordiv.value
lt:
  %lt.bit = fcmp olt double %a, %b
  %lt.value = uitofp i1 %lt.bit to double
  ret double %lt.value
le:
  %le.bit = fcmp ole double %a, %b
  %le.value = uitofp i1 %le.bit to double
  ret double %le.value
gt:
  %gt.bit = fcmp ogt double %a, %b
  %gt.value = uitofp i1 %gt.bit to double
  ret double %gt.value
ge:
  %ge.bit = fcmp oge double %a, %b
  %ge.value = uitofp i1 %ge.bit to double
  ret double %ge.value
eq:
  %eq.bit = fcmp oeq double %a, %b
  %eq.value = uitofp i1 %eq.bit to double
  ret double %eq.value
ne:
  %ne.bit = fcmp une double %a, %b
  %ne.value = uitofp i1 %ne.bit to double
  ret double %ne.value
maximum:
  %maximum.bit = fcmp ogt double %a, %b
  %maximum.value = select i1 %maximum.bit, double %a, double %b
  ret double %maximum.value
minimum:
  %minimum.bit = fcmp olt double %a, %b
  %minimum.value = select i1 %minimum.bit, double %a, double %b
  ret double %minimum.value
bitand:
  %bitand.a = fptosi double %a to i64
  %bitand.b = fptosi double %b to i64
  %bitand.int = and i64 %bitand.a, %bitand.b
  %bitand.value = sitofp i64 %bitand.int to double
  ret double %bitand.value
bitor:
  %bitor.a = fptosi double %a to i64
  %bitor.b = fptosi double %b to i64
  %bitor.int = or i64 %bitor.a, %bitor.b
  %bitor.value = sitofp i64 %bitor.int to double
  ret double %bitor.value
bitxor:
  %bitxor.a = fptosi double %a to i64
  %bitxor.b = fptosi double %b to i64
  %bitxor.int = xor i64 %bitxor.a, %bitxor.b
  %bitxor.value = sitofp i64 %bitxor.int to double
  ret double %bitxor.value
shl:
  %shl.a = fptosi double %a to i64
  %shl.b.raw = fptosi double %b to i64
  %shl.b = and i64 %shl.b.raw, 63
  %shl.int = shl i64 %shl.a, %shl.b
  %shl.value = sitofp i64 %shl.int to double
  ret double %shl.value
shr:
  %shr.a = fptosi double %a to i64
  %shr.b.raw = fptosi double %b to i64
  %shr.b = and i64 %shr.b.raw, 63
  %shr.int = ashr i64 %shr.a, %shr.b
  %shr.value = sitofp i64 %shr.int to double
  ret double %shr.value
logical_and:
  %logical.and.a = fcmp une double %a, 0.000000e+00
  %logical.and.b = fcmp une double %b, 0.000000e+00
  %logical.and.bit = and i1 %logical.and.a, %logical.and.b
  %logical.and.value = uitofp i1 %logical.and.bit to double
  ret double %logical.and.value
logical_or:
  %logical.or.a = fcmp une double %a, 0.000000e+00
  %logical.or.b = fcmp une double %b, 0.000000e+00
  %logical.or.bit = or i1 %logical.or.a, %logical.or.b
  %logical.or.value = uitofp i1 %logical.or.bit to double
  ret double %logical.or.value
atan2:
  %atan2.value = call double @atan2(double %a, double %b)
  ret double %atan2.value
copysign:
  %copysign.value = call double @llvm.copysign.f64(double %a, double %b)
  ret double %copysign.value
invalid:
  ret double 0x7FF8000000000000
}

define internal void @broadcast_double(
    ptr %input, ptr %output, ptr %input_shape, i32 %input_ndim,
    ptr %output_shape, i32 %output_ndim) {
entry:
  br label %total.header

total.header:
  %total.axis = phi i32 [ 0, %entry ], [ %total.axis.next, %total.body ]
  %total = phi i32 [ 1, %entry ], [ %total.next, %total.body ]
  %total.continue = icmp slt i32 %total.axis, %output_ndim
  br i1 %total.continue, label %total.body, label %flat.header

total.body:
  %total.axis64 = sext i32 %total.axis to i64
  %total.extent.ptr = getelementptr inbounds i32, ptr %output_shape, i64 %total.axis64
  %total.extent = load i32, ptr %total.extent.ptr, align 4
  %total.next = mul nsw i32 %total, %total.extent
  %total.axis.next = add nsw i32 %total.axis, 1
  br label %total.header

flat.header:
  %flat = phi i32 [ 0, %total.header ], [ %flat.next, %flat.latch ]
  %flat.continue = icmp slt i32 %flat, %total
  br i1 %flat.continue, label %axis.header, label %exit

axis.header:
  %axis = phi i32 [ 0, %flat.header ], [ %axis.next, %axis.latch ]
  %remaining = phi i32 [ %flat, %flat.header ], [ %remaining.next, %axis.latch ]
  %input.flat = phi i32 [ 0, %flat.header ], [ %input.flat.next, %axis.latch ]
  %axis.continue = icmp slt i32 %axis, %output_ndim
  br i1 %axis.continue, label %output.stride.entry, label %store

output.stride.entry:
  %output.later.start = add nsw i32 %axis, 1
  br label %output.stride.header

output.stride.header:
  %output.later = phi i32 [ %output.later.start, %output.stride.entry ], [ %output.later.next, %output.stride.body ]
  %output.stride = phi i32 [ 1, %output.stride.entry ], [ %output.stride.next, %output.stride.body ]
  %output.later.continue = icmp slt i32 %output.later, %output_ndim
  br i1 %output.later.continue, label %output.stride.body, label %coordinate

output.stride.body:
  %output.later64 = sext i32 %output.later to i64
  %output.extent.ptr = getelementptr inbounds i32, ptr %output_shape, i64 %output.later64
  %output.extent = load i32, ptr %output.extent.ptr, align 4
  %output.stride.next = mul nsw i32 %output.stride, %output.extent
  %output.later.next = add nsw i32 %output.later, 1
  br label %output.stride.header

coordinate:
  %coordinate.value = sdiv i32 %remaining, %output.stride
  %remaining.next = srem i32 %remaining, %output.stride
  %offset = sub nsw i32 %output_ndim, %input_ndim
  %input.axis = sub nsw i32 %axis, %offset
  %input.axis.valid = icmp sge i32 %input.axis, 0
  br i1 %input.axis.valid, label %input.extent.block, label %axis.noinput

input.extent.block:
  %input.axis64 = sext i32 %input.axis to i64
  %input.extent.ptr = getelementptr inbounds i32, ptr %input_shape, i64 %input.axis64
  %input.extent = load i32, ptr %input.extent.ptr, align 4
  %input.broadcast = icmp eq i32 %input.extent, 1
  br i1 %input.broadcast, label %axis.noinput, label %input.stride.entry

input.stride.entry:
  %input.later.start = add nsw i32 %input.axis, 1
  br label %input.stride.header

input.stride.header:
  %input.later = phi i32 [ %input.later.start, %input.stride.entry ], [ %input.later.next, %input.stride.body ]
  %input.stride = phi i32 [ 1, %input.stride.entry ], [ %input.stride.next, %input.stride.body ]
  %input.later.continue = icmp slt i32 %input.later, %input_ndim
  br i1 %input.later.continue, label %input.stride.body, label %axis.input

input.stride.body:
  %input.later64 = sext i32 %input.later to i64
  %input.later.extent.ptr = getelementptr inbounds i32, ptr %input_shape, i64 %input.later64
  %input.later.extent = load i32, ptr %input.later.extent.ptr, align 4
  %input.stride.next = mul nsw i32 %input.stride, %input.later.extent
  %input.later.next = add nsw i32 %input.later, 1
  br label %input.stride.header

axis.input:
  %input.contribution = mul nsw i32 %coordinate.value, %input.stride
  %input.flat.with = add nsw i32 %input.flat, %input.contribution
  br label %axis.latch

axis.noinput:
  br label %axis.latch

axis.latch:
  %input.flat.next = phi i32 [ %input.flat, %axis.noinput ], [ %input.flat.with, %axis.input ]
  %axis.next = add nsw i32 %axis, 1
  br label %axis.header

store:
  %input.flat64 = sext i32 %input.flat to i64
  %flat64 = sext i32 %flat to i64
  %input.ptr = getelementptr inbounds double, ptr %input, i64 %input.flat64
  %output.ptr = getelementptr inbounds double, ptr %output, i64 %flat64
  %value = load double, ptr %input.ptr, align 8
  store double %value, ptr %output.ptr, align 8
  br label %flat.latch

flat.latch:
  %flat.next = add nsw i32 %flat, 1
  br label %flat.header

exit:
  ret void
}

define internal void @unary_double(ptr %a, ptr %out, i32 %n, i32 %op) {
entry:
  br label %loop.header

loop.header:
  %i = phi i32 [ 0, %entry ], [ %i.next, %store ]
  %continue = icmp slt i32 %i, %n
  br i1 %continue, label %loop.body, label %exit

loop.body:
  %i64 = sext i32 %i to i64
  %a.ptr = getelementptr inbounds double, ptr %a, i64 %i64
  %out.ptr = getelementptr inbounds double, ptr %out, i64 %i64
  %value = load double, ptr %a.ptr, align 8
  switch i32 %op, label %identity [
    i32 7, label %sqrt
    i32 8, label %exp
    i32 9, label %log
    i32 10, label %neg
    i32 11, label %abs
    i32 12, label %round
    i32 13, label %trunc
    i32 14, label %floor
    i32 15, label %ceil
    i32 16, label %isfinite
    i32 17, label %isnan
    i32 18, label %isinf
    i32 19, label %logical_not
    i32 28, label %tanh
    i32 29, label %sin
    i32 30, label %cos
    i32 31, label %tan
    i32 32, label %asin
    i32 33, label %acos
    i32 34, label %atan
    i32 35, label %sinh
    i32 36, label %cosh
    i32 37, label %asinh
    i32 38, label %acosh
    i32 39, label %atanh
    i32 40, label %sign
    i32 41, label %invert
    i32 49, label %sigmoid
  ]

sqrt:
  %sqrt.value = call double @llvm.sqrt.f64(double %value)
  br label %store
exp:
  %exp.value = call double @exp(double %value)
  br label %store
log:
  %log.value = call double @log(double %value)
  br label %store
neg:
  %neg.value = fneg double %value
  br label %store
abs:
  %abs.value = call double @llvm.fabs.f64(double %value)
  br label %store
round:
  ; Tensor round is ties-to-even, as numpy, torch and Python round (and
  ; the fused elementwise lane's llvm.roundeven spelling).  Spelled
  ; llvm.rint (default round-to-nearest-even mode): llvm.roundeven lowers
  ; to a roundeven libcall the Windows CRT lacks, and an unresolved symbol
  ; left MCJIT's other relocations (fold2d's memset) broken.
  %round.value = call double @llvm.rint.f64(double %value)
  br label %store
trunc:
  %trunc.value = call double @llvm.trunc.f64(double %value)
  br label %store
floor:
  %floor.value = call double @llvm.floor.f64(double %value)
  br label %store
ceil:
  %ceil.value = call double @llvm.ceil.f64(double %value)
  br label %store
isfinite:
  %finite.ordered = fcmp ord double %value, %value
  %finite.abs = call double @llvm.fabs.f64(double %value)
  %finite.not.inf = fcmp one double %finite.abs, 0x7FF0000000000000
  %finite.bit = and i1 %finite.ordered, %finite.not.inf
  %finite.value = uitofp i1 %finite.bit to double
  br label %store
isnan:
  %nan.bit = fcmp uno double %value, %value
  %nan.value = uitofp i1 %nan.bit to double
  br label %store
isinf:
  %inf.abs = call double @llvm.fabs.f64(double %value)
  %inf.bit = fcmp oeq double %inf.abs, 0x7FF0000000000000
  %inf.value = uitofp i1 %inf.bit to double
  br label %store
logical_not:
  %not.bit = fcmp oeq double %value, 0.000000e+00
  %not.value = uitofp i1 %not.bit to double
  br label %store
tanh:
  %tanh.value = call double @tanh(double %value)
  br label %store
sin:
  %sin.value = call double @sin(double %value)
  br label %store
cos:
  %cos.value = call double @cos(double %value)
  br label %store
tan:
  %tan.value = call double @tan(double %value)
  br label %store
asin:
  %asin.value = call double @asin(double %value)
  br label %store
acos:
  %acos.value = call double @acos(double %value)
  br label %store
atan:
  %atan.value = call double @atan(double %value)
  br label %store
sinh:
  %sinh.value = call double @sinh(double %value)
  br label %store
cosh:
  %cosh.value = call double @cosh(double %value)
  br label %store
asinh:
  %asinh.value = call double @asinh(double %value)
  br label %store
acosh:
  %acosh.value = call double @acosh(double %value)
  br label %store
atanh:
  %atanh.value = call double @atanh(double %value)
  br label %store
sign:
  %sign.positive = fcmp ogt double %value, 0.000000e+00
  %sign.negative = fcmp olt double %value, 0.000000e+00
  %sign.positive.value = uitofp i1 %sign.positive to double
  %sign.negative.value = uitofp i1 %sign.negative to double
  %sign.value = fsub reassoc nsz arcp contract afn double %sign.positive.value, %sign.negative.value
  br label %store
invert:
  %invert.int = fptosi double %value to i64
  %invert.flipped = xor i64 %invert.int, -1
  %invert.value = sitofp i64 %invert.flipped to double
  br label %store
sigmoid:
  ; Same branch-free stable form as ctensor_ops.c: exp() of a large positive
  ; argument overflows, so exp is only ever given -|x| and the sign of the
  ; input picks the numerator. Both arms are the same function.
  %sigmoid.magnitude = call double @llvm.fabs.f64(double %value)
  %sigmoid.exponent = fneg double %sigmoid.magnitude
  %sigmoid.decay = call double @exp(double %sigmoid.exponent)
  %sigmoid.denominator = fadd reassoc nsz arcp contract afn double 1.000000e+00, %sigmoid.decay
  %sigmoid.negative = fcmp olt double %value, 0.000000e+00
  %sigmoid.numerator = select i1 %sigmoid.negative, double %sigmoid.decay, double 1.000000e+00
  %sigmoid.value = fdiv reassoc nsz arcp contract afn double %sigmoid.numerator, %sigmoid.denominator
  br label %store
identity:
  br label %store

store:
  %result = phi double
    [ %sqrt.value, %sqrt ],
    [ %exp.value, %exp ],
    [ %log.value, %log ],
    [ %neg.value, %neg ],
    [ %abs.value, %abs ],
    [ %round.value, %round ],
    [ %trunc.value, %trunc ],
    [ %floor.value, %floor ],
    [ %ceil.value, %ceil ],
    [ %finite.value, %isfinite ],
    [ %nan.value, %isnan ],
    [ %inf.value, %isinf ],
    [ %not.value, %logical_not ],
    [ %tanh.value, %tanh ],
    [ %sin.value, %sin ],
    [ %cos.value, %cos ],
    [ %tan.value, %tan ],
    [ %asin.value, %asin ],
    [ %acos.value, %acos ],
    [ %atan.value, %atan ],
    [ %sinh.value, %sinh ],
    [ %cosh.value, %cosh ],
    [ %asinh.value, %asinh ],
    [ %acosh.value, %acosh ],
    [ %atanh.value, %atanh ],
    [ %sign.value, %sign ],
    [ %invert.value, %invert ],
    [ %sigmoid.value, %sigmoid ],
    [ %value, %identity ]
  store double %result, ptr %out.ptr, align 8
  %i.next = add nsw i32 %i, 1
  br label %loop.header

exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_0(ptr noalias %arg.0, ptr noalias %arg.1, ptr noalias %arg.2, ptr noalias %arg.3, ptr noalias %arg.4, ptr noalias %arg.5, ptr noalias %arg.6, ptr noalias %arg.7, ptr noalias %arg.8, ptr noalias %arg.9, ptr noalias %arg.10, ptr %out.0, ptr %out.1, ptr %out.2, ptr %out.3, ptr %out.4, ptr %out.5, ptr %out.6, ptr noalias %out.7) {
entry:
  %value.23 = alloca double, i64 1, align 8
  %value.25 = alloca double, i64 1, align 8
  %value.30 = alloca double, i64 1, align 8
  %value.47 = alloca double, i64 1, align 8
  %value.49 = alloca double, i64 1, align 8
  %value.2305843010213694020 = alloca i32, i64 1, align 8
  %value.2305843010213694021 = alloca i32, i64 1, align 8
  %value.2305843010213694022 = alloca i32, i64 1, align 8
  %value.2305843010213694023 = alloca i32, i64 1, align 8
  %value.2305843010213694024 = alloca i32, i64 1, align 8
  %value.2305843010213694025 = alloca i32, i64 1, align 8
  %value.2305843010213694026 = alloca i32, i64 1, align 8
  %value.2305843010213694027 = alloca i32, i64 1, align 8
  %value.2305843010213694028 = alloca i32, i64 1, align 8
  %value.2305843010213694029 = alloca i32, i64 1, align 8
  %value.2305843010213694030 = alloca i32, i64 1, align 8
  %value.2305843010213694031 = alloca i32, i64 1, align 8
  %value.2305843010213694032 = alloca i32, i64 1, align 8
  %value.2305843010213694033 = alloca i32, i64 1, align 8
  %value.2305843010213694034 = alloca i32, i64 1, align 8
  %value.2305843010213694035 = alloca i32, i64 1, align 8
  %value.2305843010213694036 = alloca i32, i64 1, align 8
  %value.2305843010213694037 = alloca i32, i64 1, align 8
  %value.2305843010213694038 = alloca i32, i64 1, align 8
  %value.2305843010213694039 = alloca i32, i64 1, align 8
  %value.2305843010213694040 = alloca i32, i64 1, align 8
  %value.2305843010213694041 = alloca double, i64 1, align 8
  %value.2305843010213694042 = alloca i32, i64 1, align 8
  %value.2305843010213694043 = alloca i32, i64 1, align 8
  %value.2305843010213694044 = alloca i32, i64 1, align 8
  %value.2305843010213694045 = alloca i32, i64 1, align 8
  %value.2305843010213694046 = alloca i32, i64 1, align 8
  %value.2305843010213694047 = alloca double, i64 1, align 8
  %value.2305843010213694048 = alloca i32, i64 1, align 8
  %value.2305843010213694049 = alloca i32, i64 1, align 8
  %value.2305843010213694050 = alloca i32, i64 1, align 8
  %value.2305843010213694051 = alloca i32, i64 1, align 8
  %value.2305843010213694052 = alloca i32, i64 1, align 8
  %value.2305843010213694053 = alloca i32, i64 1, align 8
  %value.2305843010213694054 = alloca i32, i64 1, align 8
  %value.2305843010213694055 = alloca i32, i64 1, align 8
  %value.2305843010213694056 = alloca i32, i64 1, align 8
  %value.2305843010213694057 = alloca i32, i64 1, align 8
  %value.2305843010213694058 = alloca i32, i64 1, align 8
  %value.2305843010213694059 = alloca i32, i64 1, align 8
  %value.2305843010213694060 = alloca i32, i64 1, align 8
  %value.2305843010213694061 = alloca i32, i64 1, align 8
  %value.2305843010213694062 = alloca i32, i64 1, align 8
  %value.17 = alloca double, i64 1, align 8
  %value.28 = alloca double, i64 1, align 8
  %value.38 = alloca double, i64 1, align 8
  %value.40 = alloca double, i64 1, align 8
  store double 0x3E112E0BE826D695, ptr %value.23, align 8
  store double 0x41CDCD6500000000, ptr %value.25, align 8
  store double 0x412E848000000000, ptr %value.30, align 8
  store double 0x0000000000000000, ptr %value.47, align 8
  store double 0x3FF0000000000000, ptr %value.49, align 8
  store i32 1, ptr %value.2305843010213694020, align 4
  store i32 2, ptr %value.2305843010213694021, align 4
  store i32 1, ptr %value.2305843010213694022, align 4
  store i32 2, ptr %value.2305843010213694023, align 4
  store i32 1, ptr %value.2305843010213694024, align 4
  store i32 0, ptr %value.2305843010213694025, align 4
  store i32 1, ptr %value.2305843010213694026, align 4
  store i32 1, ptr %value.2305843010213694027, align 4
  store i32 1, ptr %value.2305843010213694028, align 4
  store i32 0, ptr %value.2305843010213694029, align 4
  store i32 0, ptr %value.2305843010213694030, align 4
  store i32 1, ptr %value.2305843010213694031, align 4
  store i32 2, ptr %value.2305843010213694032, align 4
  store i32 0, ptr %value.2305843010213694033, align 4
  store i32 1, ptr %value.2305843010213694034, align 4
  store i32 2, ptr %value.2305843010213694035, align 4
  store i32 1, ptr %value.2305843010213694036, align 4
  store i32 2, ptr %value.2305843010213694037, align 4
  store i32 0, ptr %value.2305843010213694038, align 4
  store i32 1, ptr %value.2305843010213694039, align 4
  store i32 1, ptr %value.2305843010213694040, align 4
  store double 0x3FF0000000000000, ptr %value.2305843010213694041, align 8
  store i32 1, ptr %value.2305843010213694042, align 4
  store i32 1, ptr %value.2305843010213694043, align 4
  store i32 2, ptr %value.2305843010213694044, align 4
  store i32 1, ptr %value.2305843010213694045, align 4
  store i32 0, ptr %value.2305843010213694046, align 4
  store double 0x3FF0000000000000, ptr %value.2305843010213694047, align 8
  store i32 1, ptr %value.2305843010213694048, align 4
  store i32 1, ptr %value.2305843010213694049, align 4
  store i32 2, ptr %value.2305843010213694050, align 4
  store i32 1, ptr %value.2305843010213694051, align 4
  store i32 1, ptr %value.2305843010213694052, align 4
  store i32 1, ptr %value.2305843010213694053, align 4
  store i32 1, ptr %value.2305843010213694054, align 4
  store i32 1, ptr %value.2305843010213694055, align 4
  store i32 1, ptr %value.2305843010213694056, align 4
  store i32 1, ptr %value.2305843010213694057, align 4
  store i32 2, ptr %value.2305843010213694058, align 4
  store i32 0, ptr %value.2305843010213694059, align 4
  store i32 1, ptr %value.2305843010213694060, align 4
  store i32 0, ptr %value.2305843010213694061, align 4
  store i32 0, ptr %value.2305843010213694062, align 4
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p2 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v2 = load double, ptr %fuse.1.p2, align 8
  %fuse.1.p16 = getelementptr double, ptr %arg.1, i64 %fuse.1.i
  %fuse.1.v16 = load double, ptr %fuse.1.p16, align 8
  %fuse.1.r17 = fmul double %fuse.1.v2, %fuse.1.v16
  %fuse.1.o17 = getelementptr double, ptr %value.17, i64 %fuse.1.i
  store double %fuse.1.r17, ptr %fuse.1.o17, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  %load.49.18.3 = load i32, ptr %value.2305843010213694022, align 4
  %load.49.18.4 = load i32, ptr %value.2305843010213694023, align 4
  call void @binary_double(ptr %value.17, ptr %arg.2, ptr %value.17, i32 %load.49.18.3, i32 %load.49.18.4)
  %load.fuse.2.s23 = load double, ptr %value.23, align 8
  %load.fuse.2.s25 = load double, ptr %value.25, align 8
  %load.fuse.2.s30 = load double, ptr %value.30, align 8
  %load.fuse.2.s2305843010213694041 = load double, ptr %value.2305843010213694041, align 8
  %load.fuse.2.s2305843010213694047 = load double, ptr %value.2305843010213694047, align 8
  br label %fuse.2.header
fuse.2.header:
  %fuse.2.i = phi i64 [ 0, %fuse.1.exit ], [ %fuse.2.next, %fuse.2.body ]
  %fuse.2.go = icmp ult i64 %fuse.2.i, 1
  br i1 %fuse.2.go, label %fuse.2.body, label %fuse.2.exit
fuse.2.body:
  %fuse.2.p7 = getelementptr double, ptr %arg.3, i64 %fuse.2.i
  %fuse.2.v7 = load double, ptr %fuse.2.p7, align 8
  %fuse.2.p17 = getelementptr double, ptr %value.17, i64 %fuse.2.i
  %fuse.2.v17 = load double, ptr %fuse.2.p17, align 8
  %fuse.2.r19 = fadd double %fuse.2.v7, %fuse.2.v17
  %fuse.2.o19 = getelementptr double, ptr %out.0, i64 %fuse.2.i
  store double %fuse.2.r19, ptr %fuse.2.o19, align 8
  %fuse.2.p4 = getelementptr double, ptr %arg.4, i64 %fuse.2.i
  %fuse.2.v4 = load double, ptr %fuse.2.p4, align 8
  %fuse.2.r20 = fsub double %fuse.2.r19, %fuse.2.v4
  %fuse.2.o20 = getelementptr double, ptr %out.1, i64 %fuse.2.i
  store double %fuse.2.r20, ptr %fuse.2.o20, align 8
  %fuse.2.p6 = getelementptr double, ptr %arg.5, i64 %fuse.2.i
  %fuse.2.v6 = load double, ptr %fuse.2.p6, align 8
  %fuse.2.r24 = fadd double %fuse.2.v6, %load.fuse.2.s23
  %fuse.2.r26 = fmul double %fuse.2.r24, %load.fuse.2.s25
  %fuse.2.o26 = getelementptr double, ptr %out.2, i64 %fuse.2.i
  store double %fuse.2.r26, ptr %fuse.2.o26, align 8
  %fuse.2.p11 = getelementptr double, ptr %arg.6, i64 %fuse.2.i
  %fuse.2.v11 = load double, ptr %fuse.2.p11, align 8
  %fuse.2.p10 = getelementptr double, ptr %arg.7, i64 %fuse.2.i
  %fuse.2.v10 = load double, ptr %fuse.2.p10, align 8
  %fuse.2.r28 = fmul double %fuse.2.v11, %fuse.2.v10
  %fuse.2.o28 = getelementptr double, ptr %value.28, i64 %fuse.2.i
  store double %fuse.2.r28, ptr %fuse.2.o28, align 8
  %fuse.2.r31 = fmul double %fuse.2.v11, %load.fuse.2.s30
  %fuse.2.r32 = fsub double %load.fuse.2.s2305843010213694041, %fuse.2.r31
  %fuse.2.o32 = getelementptr double, ptr %out.3, i64 %fuse.2.i
  store double %fuse.2.r32, ptr %fuse.2.o32, align 8
  %fuse.2.p9 = getelementptr double, ptr %arg.8, i64 %fuse.2.i
  %fuse.2.v9 = load double, ptr %fuse.2.p9, align 8
  %fuse.2.r38 = fmul double %fuse.2.r28, %fuse.2.v9
  %fuse.2.o38 = getelementptr double, ptr %value.38, i64 %fuse.2.i
  store double %fuse.2.r38, ptr %fuse.2.o38, align 8
  %fuse.2.p13 = getelementptr double, ptr %arg.9, i64 %fuse.2.i
  %fuse.2.v13 = load double, ptr %fuse.2.p13, align 8
  %fuse.2.r40 = fadd double %load.fuse.2.s2305843010213694047, %fuse.2.v13
  %fuse.2.o40 = getelementptr double, ptr %value.40, i64 %fuse.2.i
  store double %fuse.2.r40, ptr %fuse.2.o40, align 8
  %fuse.2.next = add i64 %fuse.2.i, 1
  br label %fuse.2.header
fuse.2.exit:
  %load.59.41.3 = load i32, ptr %value.2305843010213694049, align 4
  %load.59.41.4 = load i32, ptr %value.2305843010213694050, align 4
  call void @binary_double(ptr %value.38, ptr %value.40, ptr %value.38, i32 %load.59.41.3, i32 %load.59.41.4)
  %load.fuse.3.s47 = load double, ptr %value.47, align 8
  %load.fuse.3.s49 = load double, ptr %value.49, align 8
  br label %fuse.3.header
fuse.3.header:
  %fuse.3.i = phi i64 [ 0, %fuse.2.exit ], [ %fuse.3.next, %fuse.3.body ]
  %fuse.3.go = icmp ult i64 %fuse.3.i, 1
  br i1 %fuse.3.go, label %fuse.3.body, label %fuse.3.exit
fuse.3.body:
  %fuse.3.p38 = getelementptr double, ptr %value.38, i64 %fuse.3.i
  %fuse.3.v38 = load double, ptr %fuse.3.p38, align 8
  %fuse.3.p15 = getelementptr double, ptr %arg.10, i64 %fuse.3.i
  %fuse.3.v15 = load double, ptr %fuse.3.p15, align 8
  %fuse.3.r42 = fsub double %fuse.3.v38, %fuse.3.v15
  %fuse.3.o42 = getelementptr double, ptr %out.4, i64 %fuse.3.i
  store double %fuse.3.r42, ptr %fuse.3.o42, align 8
  %fuse.3.r44 = fsub double %fuse.3.v15, %fuse.3.v38
  %fuse.3.o44 = getelementptr double, ptr %out.5, i64 %fuse.3.i
  store double %fuse.3.r44, ptr %fuse.3.o44, align 8
  %fuse.3.p11 = getelementptr double, ptr %arg.6, i64 %fuse.3.i
  %fuse.3.v11 = load double, ptr %fuse.3.p11, align 8
  %fuse.3.p28 = getelementptr double, ptr %value.28, i64 %fuse.3.i
  %fuse.3.v28 = load double, ptr %fuse.3.p28, align 8
  %fuse.3.r46 = fsub double %fuse.3.v11, %fuse.3.v28
  %fuse.3.o46 = getelementptr double, ptr %out.6, i64 %fuse.3.i
  store double %fuse.3.r46, ptr %fuse.3.o46, align 8
  %fuse.3.p10 = getelementptr double, ptr %arg.7, i64 %fuse.3.i
  %fuse.3.v10 = load double, ptr %fuse.3.p10, align 8
  %fuse.3.r48 = fmul double %fuse.3.v10, %load.fuse.3.s47
  %fuse.3.r50 = fadd double %fuse.3.r48, %load.fuse.3.s49
  %fuse.3.o50 = getelementptr double, ptr %out.7, i64 %fuse.3.i
  store double %fuse.3.r50, ptr %fuse.3.o50, align 8
  %fuse.3.next = add i64 %fuse.3.i, 1
  br label %fuse.3.header
fuse.3.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_1(ptr %arg.0, ptr %arg.1, ptr %out.0) {
entry:
  %value.2305843010213694063 = alloca i32, i64 1, align 8
  %value.2305843010213694064 = alloca i32, i64 1, align 8
  %value.2305843010213694065 = alloca i32, i64 1, align 8
  %value.2305843010213694066 = alloca i32, i64 1, align 8
  %value.2305843010213694067 = alloca i32, i64 1, align 8
  %value.2305843010213694068 = alloca i32, i64 1, align 8
  %value.2305843010213694069 = alloca i32, i64 1, align 8
  %value.2305843010213694070 = alloca i32, i64 1, align 8
  %value.2305843010213694071 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694063, align 4
  store i32 26, ptr %value.2305843010213694064, align 4
  store i32 0, ptr %value.2305843010213694066, align 8
  store i32 1, ptr %value.2305843010213694067, align 8
  %extent.shape.slot.5.2305843010213694068.0 = getelementptr i32, ptr %value.2305843010213694068, i64 0
  store i32 1, ptr %extent.shape.slot.5.2305843010213694068.0, align 4
  store i32 1, ptr %value.2305843010213694069, align 8
  store i32 1, ptr %value.2305843010213694070, align 8
  %load.8.2305843010213694071.3 = load i32, ptr %value.2305843010213694066, align 4
  %load.8.2305843010213694071.5 = load i32, ptr %value.2305843010213694069, align 4
  call void @broadcast_double(ptr %arg.1, ptr %value.2305843010213694071, ptr %value.2305843010213694065, i32 %load.8.2305843010213694071.3, ptr %value.2305843010213694068, i32 %load.8.2305843010213694071.5)
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p20 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v20 = load double, ptr %fuse.1.p20, align 8
  %fuse.1.p2305843010213694071 = getelementptr double, ptr %value.2305843010213694071, i64 %fuse.1.i
  %fuse.1.v2305843010213694071 = load double, ptr %fuse.1.p2305843010213694071, align 8
  %fuse.1.r52.c = fcmp ogt double %fuse.1.v20, %fuse.1.v2305843010213694071
  %fuse.1.r52 = select i1 %fuse.1.r52.c, double %fuse.1.v20, double %fuse.1.v2305843010213694071
  %fuse.1.o52 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r52, ptr %fuse.1.o52, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_2(ptr noalias %arg.0, ptr %arg.1, ptr %arg.2, ptr %out.0, ptr %out.1) {
entry:
  %value.2305843010213694072 = alloca i32, i64 1, align 8
  %value.2305843010213694073 = alloca i32, i64 1, align 8
  %value.2305843010213694074 = alloca i32, i64 1, align 8
  %value.2305843010213694075 = alloca i32, i64 1, align 8
  %value.2305843010213694076 = alloca i32, i64 1, align 8
  %value.2305843010213694077 = alloca i32, i64 1, align 8
  store i32 1, ptr %value.2305843010213694072, align 4
  store i32 10, ptr %value.2305843010213694073, align 4
  store i32 1, ptr %value.2305843010213694074, align 4
  store i32 1, ptr %value.2305843010213694075, align 4
  store i32 1, ptr %value.2305843010213694076, align 4
  store i32 1, ptr %value.2305843010213694077, align 4
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p5 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v5 = load double, ptr %fuse.1.p5, align 8
  %fuse.1.r22 = fneg double %fuse.1.v5
  %fuse.1.p19 = getelementptr double, ptr %arg.1, i64 %fuse.1.i
  %fuse.1.v19 = load double, ptr %fuse.1.p19, align 8
  %fuse.1.p52 = getelementptr double, ptr %arg.2, i64 %fuse.1.i
  %fuse.1.v52 = load double, ptr %fuse.1.p52, align 8
  %fuse.1.r53 = fsub double %fuse.1.v19, %fuse.1.v52
  %fuse.1.o53 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r53, ptr %fuse.1.o53, align 8
  %fuse.1.r54 = fsub double %fuse.1.r22, %fuse.1.r53
  %fuse.1.o54 = getelementptr double, ptr %out.1, i64 %fuse.1.i
  store double %fuse.1.r54, ptr %fuse.1.o54, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_3(ptr %arg.0, ptr %arg.1, ptr %out.0) {
entry:
  %value.2305843010213694078 = alloca i32, i64 1, align 8
  %value.2305843010213694079 = alloca i32, i64 1, align 8
  %value.2305843010213694080 = alloca i32, i64 1, align 8
  %value.2305843010213694081 = alloca i32, i64 1, align 8
  %value.2305843010213694082 = alloca i32, i64 1, align 8
  %value.2305843010213694083 = alloca i32, i64 1, align 8
  %value.2305843010213694084 = alloca i32, i64 1, align 8
  %value.2305843010213694085 = alloca i32, i64 1, align 8
  %value.2305843010213694086 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694078, align 4
  store i32 26, ptr %value.2305843010213694079, align 4
  store i32 0, ptr %value.2305843010213694081, align 8
  store i32 1, ptr %value.2305843010213694082, align 8
  %extent.shape.slot.5.2305843010213694083.0 = getelementptr i32, ptr %value.2305843010213694083, i64 0
  store i32 1, ptr %extent.shape.slot.5.2305843010213694083.0, align 4
  store i32 1, ptr %value.2305843010213694084, align 8
  store i32 1, ptr %value.2305843010213694085, align 8
  %load.8.2305843010213694086.3 = load i32, ptr %value.2305843010213694081, align 4
  %load.8.2305843010213694086.5 = load i32, ptr %value.2305843010213694084, align 4
  call void @broadcast_double(ptr %arg.1, ptr %value.2305843010213694086, ptr %value.2305843010213694080, i32 %load.8.2305843010213694086.3, ptr %value.2305843010213694083, i32 %load.8.2305843010213694086.5)
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p54 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v54 = load double, ptr %fuse.1.p54, align 8
  %fuse.1.p2305843010213694086 = getelementptr double, ptr %value.2305843010213694086, i64 %fuse.1.i
  %fuse.1.v2305843010213694086 = load double, ptr %fuse.1.p2305843010213694086, align 8
  %fuse.1.r57.c = fcmp ogt double %fuse.1.v54, %fuse.1.v2305843010213694086
  %fuse.1.r57 = select i1 %fuse.1.r57.c, double %fuse.1.v54, double %fuse.1.v2305843010213694086
  %fuse.1.o57 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r57, ptr %fuse.1.o57, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_4(ptr %arg.0, ptr %arg.1, ptr noalias %arg.2, ptr noalias %out.0, ptr %out.1) {
entry:
  %value.2305843010213694087 = alloca i32, i64 1, align 8
  %value.2305843010213694088 = alloca i32, i64 1, align 8
  %value.2305843010213694089 = alloca i32, i64 1, align 8
  %value.2305843010213694090 = alloca i32, i64 1, align 8
  store i32 1, ptr %value.2305843010213694087, align 4
  store i32 0, ptr %value.2305843010213694088, align 4
  store i32 1, ptr %value.2305843010213694089, align 4
  store i32 1, ptr %value.2305843010213694090, align 4
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p53 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v53 = load double, ptr %fuse.1.p53, align 8
  %fuse.1.p57 = getelementptr double, ptr %arg.1, i64 %fuse.1.i
  %fuse.1.v57 = load double, ptr %fuse.1.p57, align 8
  %fuse.1.r58 = fadd double %fuse.1.v53, %fuse.1.v57
  %fuse.1.o58 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r58, ptr %fuse.1.o58, align 8
  %fuse.1.p14 = getelementptr double, ptr %arg.2, i64 %fuse.1.i
  %fuse.1.v14 = load double, ptr %fuse.1.p14, align 8
  %fuse.1.r59 = fsub double %fuse.1.r58, %fuse.1.v14
  %fuse.1.o59 = getelementptr double, ptr %out.1, i64 %fuse.1.i
  store double %fuse.1.r59, ptr %fuse.1.o59, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_5(ptr %arg.0, ptr %arg.1, ptr %out.0) {
entry:
  %value.2305843010213694091 = alloca i32, i64 1, align 8
  %value.2305843010213694092 = alloca i32, i64 1, align 8
  %value.2305843010213694093 = alloca i32, i64 1, align 8
  %value.2305843010213694094 = alloca i32, i64 1, align 8
  %value.2305843010213694095 = alloca i32, i64 1, align 8
  %value.2305843010213694096 = alloca i32, i64 1, align 8
  %value.2305843010213694097 = alloca i32, i64 1, align 8
  %value.2305843010213694098 = alloca i32, i64 1, align 8
  %value.2305843010213694099 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694091, align 4
  store i32 26, ptr %value.2305843010213694092, align 4
  store i32 0, ptr %value.2305843010213694094, align 8
  store i32 1, ptr %value.2305843010213694095, align 8
  %extent.shape.slot.5.2305843010213694096.0 = getelementptr i32, ptr %value.2305843010213694096, i64 0
  store i32 1, ptr %extent.shape.slot.5.2305843010213694096.0, align 4
  store i32 1, ptr %value.2305843010213694097, align 8
  store i32 1, ptr %value.2305843010213694098, align 8
  %load.8.2305843010213694099.3 = load i32, ptr %value.2305843010213694094, align 4
  %load.8.2305843010213694099.5 = load i32, ptr %value.2305843010213694097, align 4
  call void @broadcast_double(ptr %arg.1, ptr %value.2305843010213694099, ptr %value.2305843010213694093, i32 %load.8.2305843010213694099.3, ptr %value.2305843010213694096, i32 %load.8.2305843010213694099.5)
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p59 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v59 = load double, ptr %fuse.1.p59, align 8
  %fuse.1.p2305843010213694099 = getelementptr double, ptr %value.2305843010213694099, i64 %fuse.1.i
  %fuse.1.v2305843010213694099 = load double, ptr %fuse.1.p2305843010213694099, align 8
  %fuse.1.r62.c = fcmp ogt double %fuse.1.v59, %fuse.1.v2305843010213694099
  %fuse.1.r62 = select i1 %fuse.1.r62.c, double %fuse.1.v59, double %fuse.1.v2305843010213694099
  %fuse.1.o62 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r62, ptr %fuse.1.o62, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_6(ptr noalias %arg.0, ptr %arg.1, ptr noalias %arg.2, ptr noalias %arg.3, ptr noalias %out.0, ptr %out.1) {
entry:
  %value.2305843010213694100 = alloca i32, i64 1, align 8
  %value.2305843010213694101 = alloca i32, i64 1, align 8
  %value.2305843010213694102 = alloca i32, i64 1, align 8
  %value.2305843010213694103 = alloca i32, i64 1, align 8
  %value.2305843010213694104 = alloca i32, i64 1, align 8
  %value.2305843010213694105 = alloca i32, i64 1, align 8
  %value.2305843010213694106 = alloca i32, i64 1, align 8
  %value.2305843010213694107 = alloca i32, i64 1, align 8
  %value.64 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694100, align 4
  store i32 0, ptr %value.2305843010213694101, align 4
  store i32 1, ptr %value.2305843010213694102, align 4
  store i32 1, ptr %value.2305843010213694103, align 4
  store i32 1, ptr %value.2305843010213694104, align 4
  store i32 2, ptr %value.2305843010213694105, align 4
  store i32 1, ptr %value.2305843010213694106, align 4
  store i32 1, ptr %value.2305843010213694107, align 4
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p14 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v14 = load double, ptr %fuse.1.p14, align 8
  %fuse.1.p62 = getelementptr double, ptr %arg.1, i64 %fuse.1.i
  %fuse.1.v62 = load double, ptr %fuse.1.p62, align 8
  %fuse.1.r63 = fadd double %fuse.1.v14, %fuse.1.v62
  %fuse.1.o63 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r63, ptr %fuse.1.o63, align 8
  %fuse.1.r64 = fsub double %fuse.1.r63, %fuse.1.v14
  %fuse.1.o64 = getelementptr double, ptr %value.64, i64 %fuse.1.i
  store double %fuse.1.r64, ptr %fuse.1.o64, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  %load.10.65.3 = load i32, ptr %value.2305843010213694104, align 4
  %load.10.65.4 = load i32, ptr %value.2305843010213694105, align 4
  call void @binary_double(ptr %arg.2, ptr %value.64, ptr %value.64, i32 %load.10.65.3, i32 %load.10.65.4)
  br label %fuse.2.header
fuse.2.header:
  %fuse.2.i = phi i64 [ 0, %fuse.1.exit ], [ %fuse.2.next, %fuse.2.body ]
  %fuse.2.go = icmp ult i64 %fuse.2.i, 1
  br i1 %fuse.2.go, label %fuse.2.body, label %fuse.2.exit
fuse.2.body:
  %fuse.2.p64 = getelementptr double, ptr %value.64, i64 %fuse.2.i
  %fuse.2.v64 = load double, ptr %fuse.2.p64, align 8
  %fuse.2.p1 = getelementptr double, ptr %arg.3, i64 %fuse.2.i
  %fuse.2.v1 = load double, ptr %fuse.2.p1, align 8
  %fuse.2.r66 = fsub double %fuse.2.v64, %fuse.2.v1
  %fuse.2.o66 = getelementptr double, ptr %out.1, i64 %fuse.2.i
  store double %fuse.2.r66, ptr %fuse.2.o66, align 8
  %fuse.2.next = add i64 %fuse.2.i, 1
  br label %fuse.2.header
fuse.2.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_7(ptr %arg.0, ptr %arg.1, ptr %out.0) {
entry:
  %value.2305843010213694108 = alloca i32, i64 1, align 8
  %value.2305843010213694109 = alloca i32, i64 1, align 8
  %value.2305843010213694110 = alloca i32, i64 1, align 8
  %value.2305843010213694111 = alloca i32, i64 1, align 8
  %value.2305843010213694112 = alloca i32, i64 1, align 8
  %value.2305843010213694113 = alloca i32, i64 1, align 8
  %value.2305843010213694114 = alloca i32, i64 1, align 8
  %value.2305843010213694115 = alloca i32, i64 1, align 8
  %value.2305843010213694116 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694108, align 4
  store i32 26, ptr %value.2305843010213694109, align 4
  store i32 0, ptr %value.2305843010213694111, align 8
  store i32 1, ptr %value.2305843010213694112, align 8
  %extent.shape.slot.5.2305843010213694113.0 = getelementptr i32, ptr %value.2305843010213694113, i64 0
  store i32 1, ptr %extent.shape.slot.5.2305843010213694113.0, align 4
  store i32 1, ptr %value.2305843010213694114, align 8
  store i32 1, ptr %value.2305843010213694115, align 8
  %load.8.2305843010213694116.3 = load i32, ptr %value.2305843010213694111, align 4
  %load.8.2305843010213694116.5 = load i32, ptr %value.2305843010213694114, align 4
  call void @broadcast_double(ptr %arg.1, ptr %value.2305843010213694116, ptr %value.2305843010213694110, i32 %load.8.2305843010213694116.3, ptr %value.2305843010213694113, i32 %load.8.2305843010213694116.5)
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p66 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v66 = load double, ptr %fuse.1.p66, align 8
  %fuse.1.p2305843010213694116 = getelementptr double, ptr %value.2305843010213694116, i64 %fuse.1.i
  %fuse.1.v2305843010213694116 = load double, ptr %fuse.1.p2305843010213694116, align 8
  %fuse.1.r69.c = fcmp ogt double %fuse.1.v66, %fuse.1.v2305843010213694116
  %fuse.1.r69 = select i1 %fuse.1.r69.c, double %fuse.1.v66, double %fuse.1.v2305843010213694116
  %fuse.1.o69 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r69, ptr %fuse.1.o69, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_8(ptr noalias %arg.0, ptr %arg.1, ptr noalias %out.0) {
entry:
  %value.2305843010213694117 = alloca i32, i64 1, align 8
  %value.2305843010213694118 = alloca i32, i64 1, align 8
  store i32 1, ptr %value.2305843010213694117, align 4
  store i32 0, ptr %value.2305843010213694118, align 4
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p8 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v8 = load double, ptr %fuse.1.p8, align 8
  %fuse.1.p69 = getelementptr double, ptr %arg.1, i64 %fuse.1.i
  %fuse.1.v69 = load double, ptr %fuse.1.p69, align 8
  %fuse.1.r70 = fadd double %fuse.1.v8, %fuse.1.v69
  %fuse.1.o70 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r70, ptr %fuse.1.o70, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_9(ptr %arg.0, ptr %arg.1, ptr %arg.2, ptr noalias %out.0) {
entry:
  %value.2305843010213694119 = alloca i32, i64 1, align 8
  %value.2305843010213694120 = alloca i32, i64 1, align 8
  %value.2305843010213694128 = alloca i32, i64 1, align 8
  %value.2305843010213694129 = alloca i32, i64 1, align 8
  %value.2305843010213694121 = alloca i32, i64 1, align 8
  %value.2305843010213694122 = alloca i32, i64 1, align 8
  %value.2305843010213694123 = alloca i32, i64 1, align 8
  %value.2305843010213694124 = alloca i32, i64 1, align 8
  %value.2305843010213694125 = alloca i32, i64 1, align 8
  %value.2305843010213694126 = alloca i32, i64 1, align 8
  %value.2305843010213694127 = alloca double, i64 1, align 8
  %value.2305843010213693952 = alloca double, i64 1, align 8
  %value.2305843010213694130 = alloca i32, i64 1, align 8
  %value.2305843010213694131 = alloca i32, i64 1, align 8
  %value.2305843010213694132 = alloca i32, i64 1, align 8
  %value.2305843010213694133 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694119, align 4
  store i32 26, ptr %value.2305843010213694120, align 4
  store i32 1, ptr %value.2305843010213694128, align 4
  store i32 27, ptr %value.2305843010213694129, align 4
  store i32 0, ptr %value.2305843010213694122, align 8
  store i32 1, ptr %value.2305843010213694123, align 8
  %extent.shape.slot.7.2305843010213694124.0 = getelementptr i32, ptr %value.2305843010213694124, i64 0
  store i32 1, ptr %extent.shape.slot.7.2305843010213694124.0, align 4
  store i32 1, ptr %value.2305843010213694125, align 8
  store i32 1, ptr %value.2305843010213694126, align 8
  %load.10.2305843010213694127.3 = load i32, ptr %value.2305843010213694122, align 4
  %load.10.2305843010213694127.5 = load i32, ptr %value.2305843010213694125, align 4
  call void @broadcast_double(ptr %arg.1, ptr %value.2305843010213694127, ptr %value.2305843010213694121, i32 %load.10.2305843010213694127.3, ptr %value.2305843010213694124, i32 %load.10.2305843010213694127.5)
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p26 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v26 = load double, ptr %fuse.1.p26, align 8
  %fuse.1.p2305843010213694127 = getelementptr double, ptr %value.2305843010213694127, i64 %fuse.1.i
  %fuse.1.v2305843010213694127 = load double, ptr %fuse.1.p2305843010213694127, align 8
  %fuse.1.r2305843010213693952.c = fcmp ogt double %fuse.1.v26, %fuse.1.v2305843010213694127
  %fuse.1.r2305843010213693952 = select i1 %fuse.1.r2305843010213693952.c, double %fuse.1.v26, double %fuse.1.v2305843010213694127
  %fuse.1.o2305843010213693952 = getelementptr double, ptr %value.2305843010213693952, i64 %fuse.1.i
  store double %fuse.1.r2305843010213693952, ptr %fuse.1.o2305843010213693952, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  store i32 0, ptr %value.2305843010213694131, align 8
  store i32 1, ptr %value.2305843010213694132, align 8
  %load.15.2305843010213694133.3 = load i32, ptr %value.2305843010213694131, align 4
  %load.15.2305843010213694133.5 = load i32, ptr %value.2305843010213694125, align 4
  call void @broadcast_double(ptr %arg.2, ptr %value.2305843010213694133, ptr %value.2305843010213694130, i32 %load.15.2305843010213694133.3, ptr %value.2305843010213694124, i32 %load.15.2305843010213694133.5)
  br label %fuse.2.header
fuse.2.header:
  %fuse.2.i = phi i64 [ 0, %fuse.1.exit ], [ %fuse.2.next, %fuse.2.body ]
  %fuse.2.go = icmp ult i64 %fuse.2.i, 1
  br i1 %fuse.2.go, label %fuse.2.body, label %fuse.2.exit
fuse.2.body:
  %fuse.2.p2305843010213693952 = getelementptr double, ptr %value.2305843010213693952, i64 %fuse.2.i
  %fuse.2.v2305843010213693952 = load double, ptr %fuse.2.p2305843010213693952, align 8
  %fuse.2.p2305843010213694133 = getelementptr double, ptr %value.2305843010213694133, i64 %fuse.2.i
  %fuse.2.v2305843010213694133 = load double, ptr %fuse.2.p2305843010213694133, align 8
  %fuse.2.r78.c = fcmp olt double %fuse.2.v2305843010213693952, %fuse.2.v2305843010213694133
  %fuse.2.r78 = select i1 %fuse.2.r78.c, double %fuse.2.v2305843010213693952, double %fuse.2.v2305843010213694133
  %fuse.2.o78 = getelementptr double, ptr %out.0, i64 %fuse.2.i
  store double %fuse.2.r78, ptr %fuse.2.o78, align 8
  %fuse.2.next = add i64 %fuse.2.i, 1
  br label %fuse.2.header
fuse.2.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_10(ptr %arg.0, ptr %arg.1, ptr %arg.2, ptr %out.0) {
entry:
  %value.2305843010213694134 = alloca i32, i64 1, align 8
  %value.2305843010213694135 = alloca i32, i64 1, align 8
  %value.2305843010213694143 = alloca i32, i64 1, align 8
  %value.2305843010213694144 = alloca i32, i64 1, align 8
  %value.2305843010213694136 = alloca i32, i64 1, align 8
  %value.2305843010213694137 = alloca i32, i64 1, align 8
  %value.2305843010213694138 = alloca i32, i64 1, align 8
  %value.2305843010213694139 = alloca i32, i64 1, align 8
  %value.2305843010213694140 = alloca i32, i64 1, align 8
  %value.2305843010213694141 = alloca i32, i64 1, align 8
  %value.2305843010213694142 = alloca double, i64 1, align 8
  %value.2305843010213693953 = alloca double, i64 1, align 8
  %value.2305843010213694145 = alloca i32, i64 1, align 8
  %value.2305843010213694146 = alloca i32, i64 1, align 8
  %value.2305843010213694147 = alloca i32, i64 1, align 8
  %value.2305843010213694148 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694134, align 4
  store i32 26, ptr %value.2305843010213694135, align 4
  store i32 1, ptr %value.2305843010213694143, align 4
  store i32 27, ptr %value.2305843010213694144, align 4
  store i32 0, ptr %value.2305843010213694137, align 8
  store i32 1, ptr %value.2305843010213694138, align 8
  %extent.shape.slot.7.2305843010213694139.0 = getelementptr i32, ptr %value.2305843010213694139, i64 0
  store i32 1, ptr %extent.shape.slot.7.2305843010213694139.0, align 4
  store i32 1, ptr %value.2305843010213694140, align 8
  store i32 1, ptr %value.2305843010213694141, align 8
  %load.10.2305843010213694142.3 = load i32, ptr %value.2305843010213694137, align 4
  %load.10.2305843010213694142.5 = load i32, ptr %value.2305843010213694140, align 4
  call void @broadcast_double(ptr %arg.1, ptr %value.2305843010213694142, ptr %value.2305843010213694136, i32 %load.10.2305843010213694142.3, ptr %value.2305843010213694139, i32 %load.10.2305843010213694142.5)
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p32 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v32 = load double, ptr %fuse.1.p32, align 8
  %fuse.1.p2305843010213694142 = getelementptr double, ptr %value.2305843010213694142, i64 %fuse.1.i
  %fuse.1.v2305843010213694142 = load double, ptr %fuse.1.p2305843010213694142, align 8
  %fuse.1.r2305843010213693953.c = fcmp ogt double %fuse.1.v32, %fuse.1.v2305843010213694142
  %fuse.1.r2305843010213693953 = select i1 %fuse.1.r2305843010213693953.c, double %fuse.1.v32, double %fuse.1.v2305843010213694142
  %fuse.1.o2305843010213693953 = getelementptr double, ptr %value.2305843010213693953, i64 %fuse.1.i
  store double %fuse.1.r2305843010213693953, ptr %fuse.1.o2305843010213693953, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  store i32 0, ptr %value.2305843010213694146, align 8
  store i32 1, ptr %value.2305843010213694147, align 8
  %load.15.2305843010213694148.3 = load i32, ptr %value.2305843010213694146, align 4
  %load.15.2305843010213694148.5 = load i32, ptr %value.2305843010213694140, align 4
  call void @broadcast_double(ptr %arg.2, ptr %value.2305843010213694148, ptr %value.2305843010213694145, i32 %load.15.2305843010213694148.3, ptr %value.2305843010213694139, i32 %load.15.2305843010213694148.5)
  br label %fuse.2.header
fuse.2.header:
  %fuse.2.i = phi i64 [ 0, %fuse.1.exit ], [ %fuse.2.next, %fuse.2.body ]
  %fuse.2.go = icmp ult i64 %fuse.2.i, 1
  br i1 %fuse.2.go, label %fuse.2.body, label %fuse.2.exit
fuse.2.body:
  %fuse.2.p2305843010213693953 = getelementptr double, ptr %value.2305843010213693953, i64 %fuse.2.i
  %fuse.2.v2305843010213693953 = load double, ptr %fuse.2.p2305843010213693953, align 8
  %fuse.2.p2305843010213694148 = getelementptr double, ptr %value.2305843010213694148, i64 %fuse.2.i
  %fuse.2.v2305843010213694148 = load double, ptr %fuse.2.p2305843010213694148, align 8
  %fuse.2.r80.c = fcmp olt double %fuse.2.v2305843010213693953, %fuse.2.v2305843010213694148
  %fuse.2.r80 = select i1 %fuse.2.r80.c, double %fuse.2.v2305843010213693953, double %fuse.2.v2305843010213694148
  %fuse.2.o80 = getelementptr double, ptr %out.0, i64 %fuse.2.i
  store double %fuse.2.r80, ptr %fuse.2.o80, align 8
  %fuse.2.next = add i64 %fuse.2.i, 1
  br label %fuse.2.header
fuse.2.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_11(ptr noalias %arg.0, ptr noalias %arg.1, ptr noalias %arg.2, ptr %arg.3, ptr %arg.4, ptr noalias %out.0, ptr noalias %out.1, ptr noalias %out.2) {
entry:
  %value.2305843010213694149 = alloca i32, i64 1, align 8
  %value.2305843010213694150 = alloca i32, i64 1, align 8
  %value.2305843010213694151 = alloca double, i64 1, align 8
  %value.2305843010213694152 = alloca i32, i64 1, align 8
  %value.2305843010213694153 = alloca i32, i64 1, align 8
  %value.2305843010213694154 = alloca i32, i64 1, align 8
  %value.2305843010213694155 = alloca double, i64 1, align 8
  %value.2305843010213694156 = alloca i32, i64 1, align 8
  %value.2305843010213694157 = alloca i32, i64 1, align 8
  %value.2305843010213694158 = alloca i32, i64 1, align 8
  %value.2305843010213694159 = alloca i32, i64 1, align 8
  %value.2305843010213694160 = alloca i32, i64 1, align 8
  %value.2305843010213694161 = alloca i32, i64 1, align 8
  %value.2305843010213694162 = alloca i32, i64 1, align 8
  %value.2305843010213694163 = alloca i32, i64 1, align 8
  %value.2305843010213694164 = alloca i32, i64 1, align 8
  %value.2305843010213694165 = alloca i32, i64 1, align 8
  %value.2305843010213694166 = alloca i32, i64 1, align 8
  %value.35 = alloca double, i64 1, align 8
  %value.37 = alloca double, i64 1, align 8
  %value.81 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694149, align 4
  store i32 1, ptr %value.2305843010213694150, align 4
  store double 0x3FF0000000000000, ptr %value.2305843010213694151, align 8
  store i32 1, ptr %value.2305843010213694152, align 4
  store i32 1, ptr %value.2305843010213694153, align 4
  store i32 1, ptr %value.2305843010213694154, align 4
  store double 0x3FF0000000000000, ptr %value.2305843010213694155, align 8
  store i32 1, ptr %value.2305843010213694156, align 4
  store i32 1, ptr %value.2305843010213694157, align 4
  store i32 2, ptr %value.2305843010213694158, align 4
  store i32 1, ptr %value.2305843010213694159, align 4
  store i32 2, ptr %value.2305843010213694160, align 4
  store i32 1, ptr %value.2305843010213694161, align 4
  store i32 2, ptr %value.2305843010213694162, align 4
  store i32 1, ptr %value.2305843010213694163, align 4
  store i32 0, ptr %value.2305843010213694164, align 4
  store i32 1, ptr %value.2305843010213694165, align 4
  store i32 1, ptr %value.2305843010213694166, align 4
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p10 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v10 = load double, ptr %fuse.1.p10, align 8
  %fuse.1.r35 = fsub double 0x3FF0000000000000, %fuse.1.v10
  %fuse.1.o35 = getelementptr double, ptr %value.35, i64 %fuse.1.i
  store double %fuse.1.r35, ptr %fuse.1.o35, align 8
  %fuse.1.p13 = getelementptr double, ptr %arg.1, i64 %fuse.1.i
  %fuse.1.v13 = load double, ptr %fuse.1.p13, align 8
  %fuse.1.r37 = fsub double 0x3FF0000000000000, %fuse.1.v13
  %fuse.1.o37 = getelementptr double, ptr %value.37, i64 %fuse.1.i
  store double %fuse.1.r37, ptr %fuse.1.o37, align 8
  %fuse.1.p12 = getelementptr double, ptr %arg.2, i64 %fuse.1.i
  %fuse.1.v12 = load double, ptr %fuse.1.p12, align 8
  %fuse.1.p80 = getelementptr double, ptr %arg.3, i64 %fuse.1.i
  %fuse.1.v80 = load double, ptr %fuse.1.p80, align 8
  %fuse.1.r81 = fmul double %fuse.1.v12, %fuse.1.v80
  %fuse.1.o81 = getelementptr double, ptr %value.81, i64 %fuse.1.i
  store double %fuse.1.r81, ptr %fuse.1.o81, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  %load.21.82.3 = load i32, ptr %value.2305843010213694159, align 4
  %load.21.82.4 = load i32, ptr %value.2305843010213694160, align 4
  call void @binary_double(ptr %value.81, ptr %value.35, ptr %value.81, i32 %load.21.82.3, i32 %load.21.82.4)
  br label %fuse.2.header
fuse.2.header:
  %fuse.2.i = phi i64 [ 0, %fuse.1.exit ], [ %fuse.2.next, %fuse.2.body ]
  %fuse.2.go = icmp ult i64 %fuse.2.i, 1
  br i1 %fuse.2.go, label %fuse.2.body, label %fuse.2.exit
fuse.2.body:
  %fuse.2.p81 = getelementptr double, ptr %value.81, i64 %fuse.2.i
  %fuse.2.v81 = load double, ptr %fuse.2.p81, align 8
  %fuse.2.p37 = getelementptr double, ptr %value.37, i64 %fuse.2.i
  %fuse.2.v37 = load double, ptr %fuse.2.p37, align 8
  %fuse.2.r83 = fmul double %fuse.2.v81, %fuse.2.v37
  %fuse.2.o83 = getelementptr double, ptr %out.0, i64 %fuse.2.i
  store double %fuse.2.r83, ptr %fuse.2.o83, align 8
  %fuse.2.p46 = getelementptr double, ptr %arg.4, i64 %fuse.2.i
  %fuse.2.v46 = load double, ptr %fuse.2.p46, align 8
  %fuse.2.r84 = fadd double %fuse.2.v46, %fuse.2.v81
  %fuse.2.o84 = getelementptr double, ptr %out.1, i64 %fuse.2.i
  store double %fuse.2.r84, ptr %fuse.2.o84, align 8
  %fuse.2.p12 = getelementptr double, ptr %arg.2, i64 %fuse.2.i
  %fuse.2.v12 = load double, ptr %fuse.2.p12, align 8
  %fuse.2.r85 = fsub double %fuse.2.v12, %fuse.2.v81
  %fuse.2.o85 = getelementptr double, ptr %out.2, i64 %fuse.2.i
  store double %fuse.2.r85, ptr %fuse.2.o85, align 8
  %fuse.2.next = add i64 %fuse.2.i, 1
  br label %fuse.2.header
fuse.2.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_12(ptr %arg.0, ptr %arg.1, ptr noalias %out.0) {
entry:
  %value.2305843010213694167 = alloca i32, i64 1, align 8
  %value.2305843010213694168 = alloca i32, i64 1, align 8
  %value.2305843010213694169 = alloca i32, i64 1, align 8
  %value.2305843010213694170 = alloca i32, i64 1, align 8
  %value.2305843010213694171 = alloca i32, i64 1, align 8
  %value.2305843010213694172 = alloca i32, i64 1, align 8
  %value.2305843010213694173 = alloca i32, i64 1, align 8
  %value.2305843010213694174 = alloca i32, i64 1, align 8
  %value.2305843010213694175 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694167, align 4
  store i32 26, ptr %value.2305843010213694168, align 4
  store i32 0, ptr %value.2305843010213694170, align 8
  store i32 1, ptr %value.2305843010213694171, align 8
  %extent.shape.slot.5.2305843010213694172.0 = getelementptr i32, ptr %value.2305843010213694172, i64 0
  store i32 1, ptr %extent.shape.slot.5.2305843010213694172.0, align 4
  store i32 1, ptr %value.2305843010213694173, align 8
  store i32 1, ptr %value.2305843010213694174, align 8
  %load.8.2305843010213694175.3 = load i32, ptr %value.2305843010213694170, align 4
  %load.8.2305843010213694175.5 = load i32, ptr %value.2305843010213694173, align 4
  call void @broadcast_double(ptr %arg.1, ptr %value.2305843010213694175, ptr %value.2305843010213694169, i32 %load.8.2305843010213694175.3, ptr %value.2305843010213694172, i32 %load.8.2305843010213694175.5)
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p42 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v42 = load double, ptr %fuse.1.p42, align 8
  %fuse.1.p2305843010213694175 = getelementptr double, ptr %value.2305843010213694175, i64 %fuse.1.i
  %fuse.1.v2305843010213694175 = load double, ptr %fuse.1.p2305843010213694175, align 8
  %fuse.1.r74.c = fcmp ogt double %fuse.1.v42, %fuse.1.v2305843010213694175
  %fuse.1.r74 = select i1 %fuse.1.r74.c, double %fuse.1.v42, double %fuse.1.v2305843010213694175
  %fuse.1.o74 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r74, ptr %fuse.1.o74, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row__planned_region_13(ptr %arg.0, ptr %arg.1, ptr noalias %out.0) {
entry:
  %value.2305843010213694176 = alloca i32, i64 1, align 8
  %value.2305843010213694177 = alloca i32, i64 1, align 8
  %value.2305843010213694178 = alloca i32, i64 1, align 8
  %value.2305843010213694179 = alloca i32, i64 1, align 8
  %value.2305843010213694180 = alloca i32, i64 1, align 8
  %value.2305843010213694181 = alloca i32, i64 1, align 8
  %value.2305843010213694182 = alloca i32, i64 1, align 8
  %value.2305843010213694183 = alloca i32, i64 1, align 8
  %value.2305843010213694184 = alloca double, i64 1, align 8
  store i32 1, ptr %value.2305843010213694176, align 4
  store i32 26, ptr %value.2305843010213694177, align 4
  store i32 0, ptr %value.2305843010213694179, align 8
  store i32 1, ptr %value.2305843010213694180, align 8
  %extent.shape.slot.5.2305843010213694181.0 = getelementptr i32, ptr %value.2305843010213694181, i64 0
  store i32 1, ptr %extent.shape.slot.5.2305843010213694181.0, align 4
  store i32 1, ptr %value.2305843010213694182, align 8
  store i32 1, ptr %value.2305843010213694183, align 8
  %load.8.2305843010213694184.3 = load i32, ptr %value.2305843010213694179, align 4
  %load.8.2305843010213694184.5 = load i32, ptr %value.2305843010213694182, align 4
  call void @broadcast_double(ptr %arg.1, ptr %value.2305843010213694184, ptr %value.2305843010213694178, i32 %load.8.2305843010213694184.3, ptr %value.2305843010213694181, i32 %load.8.2305843010213694184.5)
  br label %fuse.1.header
fuse.1.header:
  %fuse.1.i = phi i64 [ 0, %entry ], [ %fuse.1.next, %fuse.1.body ]
  %fuse.1.go = icmp ult i64 %fuse.1.i, 1
  br i1 %fuse.1.go, label %fuse.1.body, label %fuse.1.exit
fuse.1.body:
  %fuse.1.p44 = getelementptr double, ptr %arg.0, i64 %fuse.1.i
  %fuse.1.v44 = load double, ptr %fuse.1.p44, align 8
  %fuse.1.p2305843010213694184 = getelementptr double, ptr %value.2305843010213694184, i64 %fuse.1.i
  %fuse.1.v2305843010213694184 = load double, ptr %fuse.1.p2305843010213694184, align 8
  %fuse.1.r76.c = fcmp ogt double %fuse.1.v44, %fuse.1.v2305843010213694184
  %fuse.1.r76 = select i1 %fuse.1.r76.c, double %fuse.1.v44, double %fuse.1.v2305843010213694184
  %fuse.1.o76 = getelementptr double, ptr %out.0, i64 %fuse.1.i
  store double %fuse.1.r76, ptr %fuse.1.o76, align 8
  %fuse.1.next = add i64 %fuse.1.i, 1
  br label %fuse.1.header
fuse.1.exit:
  ret void
}

define internal void @__ssa_room_edit_row__room_edit_row(ptr noalias %arg.0, ptr noalias %arg.1, ptr noalias %arg.2, ptr noalias %arg.3, ptr noalias %arg.4, ptr noalias %arg.5, ptr noalias %arg.6, ptr noalias %arg.7, ptr noalias %arg.8, ptr noalias %arg.9, ptr noalias %arg.10, ptr noalias %arg.11, ptr noalias %arg.12, ptr noalias %arg.13, ptr noalias %arg.14, ptr noalias %arg.15, ptr noalias %arg.16, ptr noalias %out.0, ptr noalias %out.1, ptr noalias %out.2, ptr noalias %out.3, ptr noalias %out.4, ptr noalias %out.5, ptr noalias %out.6, ptr noalias %out.7, ptr noalias %out.8, ptr noalias %out.9) {
entry:
  %value.51 = alloca double, i64 1, align 8
  %value.56 = alloca double, i64 1, align 8
  %value.61 = alloca double, i64 1, align 8
  %value.68 = alloca double, i64 1, align 8
  %value.71 = alloca double, i64 1, align 8
  %value.72 = alloca double, i64 1, align 8
  %value.73 = alloca double, i64 1, align 8
  %value.75 = alloca double, i64 1, align 8
  %value.77 = alloca double, i64 1, align 8
  %value.79 = alloca double, i64 1, align 8
  %value.2305843010213693955 = alloca i64, i64 1, align 8
  %value.2305843010213693957 = alloca i64, i64 1, align 8
  %value.2305843010213693959 = alloca i64, i64 1, align 8
  %value.2305843010213693961 = alloca i64, i64 1, align 8
  %value.2305843010213693963 = alloca i64, i64 1, align 8
  %value.2305843010213693965 = alloca i64, i64 1, align 8
  %value.2305843010213693967 = alloca i64, i64 1, align 8
  %value.2305843010213693969 = alloca i64, i64 1, align 8
  %value.2305843010213693972 = alloca i64, i64 1, align 8
  %value.2305843010213693975 = alloca i64, i64 1, align 8
  %value.2305843010213693977 = alloca i64, i64 1, align 8
  %value.2305843010213693980 = alloca i64, i64 1, align 8
  %value.2305843010213693983 = alloca i64, i64 1, align 8
  %value.2305843010213693985 = alloca i64, i64 1, align 8
  %value.2305843010213693988 = alloca i64, i64 1, align 8
  %value.2305843010213693991 = alloca i64, i64 1, align 8
  %value.2305843010213693993 = alloca i64, i64 1, align 8
  %value.2305843010213693996 = alloca i64, i64 1, align 8
  %value.2305843010213693999 = alloca i64, i64 1, align 8
  %value.2305843010213694002 = alloca i64, i64 1, align 8
  %value.2305843010213694005 = alloca i64, i64 1, align 8
  %value.2305843010213694008 = alloca i64, i64 1, align 8
  %value.2305843010213694011 = alloca i64, i64 1, align 8
  %value.2305843010213694014 = alloca i64, i64 1, align 8
  %value.2305843010213694016 = alloca i64, i64 1, align 8
  %value.2305843010213694018 = alloca i64, i64 1, align 8
  %value.19 = alloca double, i64 1, align 8
  %value.20 = alloca double, i64 1, align 8
  %value.26 = alloca double, i64 1, align 8
  %value.32 = alloca double, i64 1, align 8
  %value.42 = alloca double, i64 1, align 8
  %value.44 = alloca double, i64 1, align 8
  %value.46 = alloca double, i64 1, align 8
  %value.52 = alloca double, i64 1, align 8
  %value.53 = alloca double, i64 1, align 8
  %value.54 = alloca double, i64 1, align 8
  %value.57 = alloca double, i64 1, align 8
  %value.59 = alloca double, i64 1, align 8
  %value.62 = alloca double, i64 1, align 8
  %value.66 = alloca double, i64 1, align 8
  %value.69 = alloca double, i64 1, align 8
  %value.80 = alloca double, i64 1, align 8
  store double 0x0000000000000000, ptr %value.51, align 8
  store double 0x0000000000000000, ptr %value.56, align 8
  store double 0x0000000000000000, ptr %value.61, align 8
  store double 0x0000000000000000, ptr %value.68, align 8
  store double 0x0000000000000000, ptr %value.71, align 8
  store double 0x0000000000000000, ptr %value.72, align 8
  store double 0x0000000000000000, ptr %value.73, align 8
  store double 0x0000000000000000, ptr %value.75, align 8
  store double 0x3FF0000000000000, ptr %value.77, align 8
  store double 0x3FF0000000000000, ptr %value.79, align 8
  store i64 0, ptr %value.2305843010213693955, align 8
  store i64 1, ptr %value.2305843010213693957, align 8
  store i64 2, ptr %value.2305843010213693959, align 8
  store i64 3, ptr %value.2305843010213693961, align 8
  store i64 4, ptr %value.2305843010213693963, align 8
  store i64 5, ptr %value.2305843010213693965, align 8
  store i64 6, ptr %value.2305843010213693967, align 8
  store i64 7, ptr %value.2305843010213693969, align 8
  store i64 0, ptr %value.2305843010213693972, align 8
  store i64 0, ptr %value.2305843010213693975, align 8
  store i64 1, ptr %value.2305843010213693977, align 8
  store i64 0, ptr %value.2305843010213693980, align 8
  store i64 0, ptr %value.2305843010213693983, align 8
  store i64 1, ptr %value.2305843010213693985, align 8
  store i64 0, ptr %value.2305843010213693988, align 8
  store i64 0, ptr %value.2305843010213693991, align 8
  store i64 1, ptr %value.2305843010213693993, align 8
  store i64 0, ptr %value.2305843010213693996, align 8
  store i64 0, ptr %value.2305843010213693999, align 8
  store i64 0, ptr %value.2305843010213694002, align 8
  store i64 0, ptr %value.2305843010213694005, align 8
  store i64 0, ptr %value.2305843010213694008, align 8
  store i64 0, ptr %value.2305843010213694011, align 8
  store i64 0, ptr %value.2305843010213694014, align 8
  store i64 1, ptr %value.2305843010213694016, align 8
  store i64 2, ptr %value.2305843010213694018, align 8
  call void @__ssa_room_edit_row__room_edit_row__planned_region_0(ptr %arg.1, ptr %arg.2, ptr %arg.3, ptr %arg.0, ptr %arg.5, ptr %arg.10, ptr %arg.11, ptr %arg.13, ptr %arg.15, ptr %arg.14, ptr %arg.16, ptr %value.19, ptr %value.20, ptr %value.26, ptr %value.32, ptr %value.42, ptr %value.44, ptr %value.46, ptr %out.9)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_1(ptr %value.20, ptr %value.51, ptr %value.52)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_2(ptr %arg.4, ptr %value.19, ptr %value.52, ptr %value.53, ptr %value.54)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_3(ptr %value.54, ptr %value.56, ptr %value.57)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_4(ptr %value.53, ptr %value.57, ptr %arg.6, ptr %out.0, ptr %value.59)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_5(ptr %value.59, ptr %value.61, ptr %value.62)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_6(ptr %arg.6, ptr %value.62, ptr %arg.9, ptr %arg.7, ptr %out.1, ptr %value.66)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_7(ptr %value.66, ptr %value.68, ptr %value.69)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_8(ptr %arg.8, ptr %value.69, ptr %out.2)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_9(ptr %value.26, ptr %value.71, ptr %value.77, ptr %out.3)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_10(ptr %value.32, ptr %value.72, ptr %value.79, ptr %value.80)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_12(ptr %value.42, ptr %value.73, ptr %out.7)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_13(ptr %value.44, ptr %value.75, ptr %out.8)
  call void @__ssa_room_edit_row__room_edit_row__planned_region_11(ptr %arg.13, ptr %arg.14, ptr %arg.12, ptr %value.80, ptr %value.46, ptr %out.6, ptr %out.4, ptr %out.5)
  ret void
}

define void @room_edit_row(ptr %buffers, ptr %extents) {
entry:
  %public.addr.0 = getelementptr ptr, ptr %buffers, i64 0
  %public.0 = load ptr, ptr %public.addr.0, align 8
  %public.addr.1 = getelementptr ptr, ptr %buffers, i64 1
  %public.1 = load ptr, ptr %public.addr.1, align 8
  %public.addr.2 = getelementptr ptr, ptr %buffers, i64 2
  %public.2 = load ptr, ptr %public.addr.2, align 8
  %public.addr.3 = getelementptr ptr, ptr %buffers, i64 3
  %public.3 = load ptr, ptr %public.addr.3, align 8
  %public.addr.4 = getelementptr ptr, ptr %buffers, i64 4
  %public.4 = load ptr, ptr %public.addr.4, align 8
  %public.addr.5 = getelementptr ptr, ptr %buffers, i64 5
  %public.5 = load ptr, ptr %public.addr.5, align 8
  %public.addr.6 = getelementptr ptr, ptr %buffers, i64 6
  %public.6 = load ptr, ptr %public.addr.6, align 8
  %public.addr.7 = getelementptr ptr, ptr %buffers, i64 7
  %public.7 = load ptr, ptr %public.addr.7, align 8
  %public.addr.8 = getelementptr ptr, ptr %buffers, i64 8
  %public.8 = load ptr, ptr %public.addr.8, align 8
  %public.addr.9 = getelementptr ptr, ptr %buffers, i64 9
  %public.9 = load ptr, ptr %public.addr.9, align 8
  %public.addr.10 = getelementptr ptr, ptr %buffers, i64 10
  %public.10 = load ptr, ptr %public.addr.10, align 8
  %public.addr.11 = getelementptr ptr, ptr %buffers, i64 11
  %public.11 = load ptr, ptr %public.addr.11, align 8
  %public.addr.12 = getelementptr ptr, ptr %buffers, i64 12
  %public.12 = load ptr, ptr %public.addr.12, align 8
  %public.addr.13 = getelementptr ptr, ptr %buffers, i64 13
  %public.13 = load ptr, ptr %public.addr.13, align 8
  %public.addr.14 = getelementptr ptr, ptr %buffers, i64 14
  %public.14 = load ptr, ptr %public.addr.14, align 8
  %public.addr.15 = getelementptr ptr, ptr %buffers, i64 15
  %public.15 = load ptr, ptr %public.addr.15, align 8
  %public.addr.16 = getelementptr ptr, ptr %buffers, i64 16
  %public.16 = load ptr, ptr %public.addr.16, align 8
  %public.addr.17 = getelementptr ptr, ptr %buffers, i64 17
  %public.17 = load ptr, ptr %public.addr.17, align 8
  %public.addr.18 = getelementptr ptr, ptr %buffers, i64 18
  %public.18 = load ptr, ptr %public.addr.18, align 8
  %public.addr.19 = getelementptr ptr, ptr %buffers, i64 19
  %public.19 = load ptr, ptr %public.addr.19, align 8
  %public.addr.20 = getelementptr ptr, ptr %buffers, i64 20
  %public.20 = load ptr, ptr %public.addr.20, align 8
  %public.addr.21 = getelementptr ptr, ptr %buffers, i64 21
  %public.21 = load ptr, ptr %public.addr.21, align 8
  %public.addr.22 = getelementptr ptr, ptr %buffers, i64 22
  %public.22 = load ptr, ptr %public.addr.22, align 8
  %public.addr.23 = getelementptr ptr, ptr %buffers, i64 23
  %public.23 = load ptr, ptr %public.addr.23, align 8
  %public.addr.24 = getelementptr ptr, ptr %buffers, i64 24
  %public.24 = load ptr, ptr %public.addr.24, align 8
  %public.addr.25 = getelementptr ptr, ptr %buffers, i64 25
  %public.25 = load ptr, ptr %public.addr.25, align 8
  %public.addr.26 = getelementptr ptr, ptr %buffers, i64 26
  %public.26 = load ptr, ptr %public.addr.26, align 8
  call void @__ssa_room_edit_row__room_edit_row(ptr %public.0, ptr %public.1, ptr %public.2, ptr %public.3, ptr %public.4, ptr %public.5, ptr %public.6, ptr %public.7, ptr %public.8, ptr %public.9, ptr %public.10, ptr %public.11, ptr %public.12, ptr %public.13, ptr %public.14, ptr %public.15, ptr %public.16, ptr %public.17, ptr %public.18, ptr %public.19, ptr %public.20, ptr %public.21, ptr %public.22, ptr %public.23, ptr %public.24, ptr %public.25, ptr %public.26)
  ret void
}
