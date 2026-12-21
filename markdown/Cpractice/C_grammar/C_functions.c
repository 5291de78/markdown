#include <stdbool.h>
#include <stdlib.h>
#include <stdio.h>
#include <time.h>
#include <windows.h>

void placeholder();
void alogorithm();

int main() {
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);
    srand((unsigned)time(NULL));
    placeholder();
}

void placeholder() {
    bool breakk = false;
    int q = 0;
    int q_len = 12;
    char ans ;
    char ans_lis[12] = {'d' , 'u' , 'x' , 'X' ,'o' , 'c' , 'f' , 's' ,'e' , 'g' , 'p' , '%'};
    const char* questions[12] = {"十进制整数（有符号）" ,"无符号十进制整数>","小写十六进制整数>","大写十六进制整数>" ,  "八进制整数>" ,
        "单个字符>" , "字符串（C风格）>" , "浮点数（小数形式）>","科学计数法（小写`e`）>" , "自动选择`%f`或`%e`>", "指针地址（十六进制）>" , "指针地址（十六进制）>"};
    printf("%s","printf占位符有哪些？");
    printf("\n%s" ,"接下来进行随机抽查,请输入对应的占位符" );
    printf("\n%s" , "input 'm' to exit the test mode!");
    while (breakk == false){
        q = rand() % q_len;
        printf("\n%s>", questions[q]);
        scanf(" %c", &ans);
        if ( ans == ans_lis[q]) {
            printf("\n%s","correct!" );
        }else if (ans == 'm') {
            breakk = true;
        }else {
            printf("\nNo , it's %% %c"  , ans_lis[q]);
        }
    }

}

