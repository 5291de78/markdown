#include <stdio.h>
#include <string.h>
#include <math.h>

void zhan_wei_fu() {
    printf(" %-d\n", (4/3) + 1001 );
    printf(" %d\n", (4/3) + 1001 );
    printf("%*d", 1,(4/3));
}

void md_arr(){
    int arr_[2][3] = {1,2,3,4,5,6};
    printf("%d\n" , arr_[1][2]); //访问下标减一
    printf("%d\n" , (*(arr_+1))[2]);//注意结合顺序 [] 运算优先级高于*
    printf("%d\n" , *(arr_+1)[2]); // 成为野指针指向脏值
    printf("%d\n" , *(*(arr_+1)+2));
}

void type_check() {
    float a = 3.14159;
    a = (int) a;
    printf("%s" , str(typeof(a));


}


int main() {
    type_check();

    return 0;
}

