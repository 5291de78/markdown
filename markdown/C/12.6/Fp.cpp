/*
第 1 层：有限域运算 Fp

mod_add(a, b, p)、mod_sub(a, b, p)、mod_mul(a, b, p)

mod_pow(base, e, p)（快速幂）

mod_inv(a, p)（模逆元；a=0 时如何报错由你设计）

可选：mod_sqrt(a, p)（p≡3 mod 4 时很简单，先不做也能完成项目）
*/

#include <iostream>
#include <cstdint>
#include "Fp.h"

using namespace std;
typedef uint64_t u64;

extern u64 p;

u64 add_p(const u64 &a , const u64 &b){
    return (a>=p-b ? a - (p - b):a + b) % p;
}

u64 add_p(const u64 &a , const u64 &b){
    return (a>b ? a - b :p - (b - a));
}

u64 mul_p(const u64 &a , const u64 &b){
    return((a%p)*(b%p))%p
}
u64 pow(u64 b , u64 e){
    while(a/2 != 0){
        ans *=
        e = (e*e)%p;
    }
}


