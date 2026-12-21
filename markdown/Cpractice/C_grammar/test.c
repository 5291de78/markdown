#include <stdio.h>
#define N 16

void max(int len , int num){
    int arr[N] = {0};
    int ans;
    int index;
    for(int i = 0;i < len; ++i) {
        scanf("%d",&arr[i]);
        ans = arr[0];
    }
    for (int i = 1;i < len; ++i) {
        if (arr[i] > ans) {
            ans = arr[i];
            index = i;
        }
    }
    printf("%d %d %d" , ans , index );
    }

int main() {
    int times;
    int nums;
    scanf("%d %d",&times , &nums);
    while(times--) {
        printf("%d\n",max(nums));
    }
    return 0;
}