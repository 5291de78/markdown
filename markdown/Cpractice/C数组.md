# C数组

> `char arr[]` , `int arri[]`

# C语言中的数组基本使用方法

数组是C语言中一种重要的数据结构，用于存储相同类型元素的集合。下面我将详细讲解C语言数组的基本使用方法。

## 1. 数组的定义

```c
// 定义一个包含5个整数的数组
int arr[5];

// 定义一个包含10个字符的数组
char str[10];
```

**注意**：数组的大小在定义时必须是常量表达式，不能使用变量。

## 2. 数组的初始化

### 2.1 完全初始化

```c
int arr1[3] = {1, 2, 3};  // 显式初始化所有元素
int arr2[] = {4, 5, 6};   // 编译器自动计算大小
```

### 2.2 部分初始化

```c
int arr[5] = {1, 2};  // 前两个元素初始化为1,2，后面三个元素初始化为0
```

### 2.3 初始化为0

```c
int arr[10] = {0};  // 所有元素初始化为0
```

## 3. 数组元素的访问

C语言数组下标从0开始，使用`数组名[下标]`访问元素：

```c
int arr[5] = {10, 20, 30, 40, 50};

printf("%d\n", arr[0]);  // 输出10
printf("%d\n", arr[2]);  // 输出30
arr[4] = 100;            // 修改第5个元素的值
```

**重要提示**：不要访问超出数组边界（如`arr[5]`），这会导致未定义行为（可能程序崩溃）。

## 4. 数组的遍历

通常使用`for`循环遍历数组：

```c
int arr[5] = {1, 2, 3, 4, 5};

// 方法1：使用下标
for (int i = 0; i < 5; i++) {
    printf("%d ", arr[i]);
}
// 输出：1 2 3 4 5

// 方法2：使用指针（更高效）
for (int *p = arr; p < arr + 5; p++) {
    printf("%d ", *p);
}
// 输出：1 2 3 4 5
```

## 5. 多维数组

### 5.1 二维数组

```c
// 定义一个3×4的二维数组
int matrix[3][4] = {
    {1, 2, 3, 4},
    {5, 6, 7, 8},
    {9, 10, 11, 12}
};

// 访问元素
printf("%d\n", matrix[1][2]);  // 输出6 (第2行第3列)
```

### 5.2 二维数组遍历

```c
for (int i = 0; i < 3; i++) {
    for (int j = 0; j < 4; j++) {
        printf("%d ", matrix[i][j]);
    }
    printf("\n");
}
```

## 6. 数组与指针的关系

在C语言中，数组名实际上是一个指向数组首元素的指针：

```c
int arr[5] = {1, 2, 3, 4, 5};

// 数组名arr等价于&arr[0]
printf("%p\n", (void*)arr);       // 输出数组首地址
printf("%p\n", (void*)&arr[0]);   // 输出相同地址

// 通过指针访问元素
printf("%d\n", *arr);      // 输出1
printf("%d\n", *(arr + 2)); // 输出3
```

## 7. 常见数组操作

### 7.1 计算数组长度

```c
int arr[10];
int length = sizeof(arr) / sizeof(arr[0]);  // 计算数组元素个数
printf("数组长度: %d\n", length);  // 输出10
```

### 7.2 数组作为函数参数

```c
// 函数接受数组参数（数组名退化为指针）
void printArray(int arr[], int size) {
    for (int i = 0; i < size; i++) {
        printf("%d ", arr[i]);
    }
}

int main() {
    int arr[3] = {1, 2, 3};
    printArray(arr, 3);  // 输出：1 2 3
    return 0;
}
```

## 8. 注意事项

1. **数组大小固定**：定义后不能改变大小
2. **边界检查**：C语言不进行边界检查，必须由程序员确保不越界
3. **数组名作为指针**：数组名在表达式中会退化为指针
4. **内存布局**：数组元素在内存中是连续存储的
5. **字符串是特殊数组**：C语言中字符串是字符数组，以`\0`结尾

## 9. 实例：数组常用操作

```c
#include <stdio.h>

int main() {
    // 定义并初始化数组
    int numbers[5] = {10, 20, 30, 40, 50};

    // 计算数组元素和
    int sum = 0;
    for (int i = 0; i < 5; i++) {
        sum += numbers[i];
    }
    printf("数组元素和: %d\n", sum);

    // 查找最大值
    int max = numbers[0];
    for (int i = 1; i < 5; i++) {
        if (numbers[i] > max) {
            max = numbers[i];
        }
    }
    printf("最大值: %d\n", max);

    // 反转数组
    for (int i = 0; i < 5/2; i++) {
        int temp = numbers[i];
        numbers[i] = numbers[4-i];
        numbers[4-i] = temp;
    }

    // 输出反转后的数组
    printf("反转后的数组: ");
    for (int i = 0; i < 5; i++) {
        printf("%d ", numbers[i]);
    }

    return 0;
}
```

**输出结果**：
```
数组元素和: 150
最大值: 50
反转后的数组: 50 40 30 20 10
```

## 总结

C语言数组是基础但非常重要的数据结构，掌握数组的使用是学习C语言的关键。记住：
- 数组元素连续存储
- 下标从0开始
- 数组名可以当作指针使用
- 必须自己处理边界检查
- 多维数组是数组的数组





## c风格字符串常见操作

| 函数名（参数类型，位置）                                     | 传入例子参数                                           | 输出结果                                            | 一句话总结效果                                 |
| :----------------------------------------------------------- | :----------------------------------------------------- | :-------------------------------------------------- | :--------------------------------------------- |
| `strlen(const char *s)` `(s)`                                | `strlen("abc")`                                        | `3`                                                 | 返回**字符串长度**（不含终止符 `\0`）。        |
| `strcpy(char *dest, const char *src)` `(dest, src)`          | `char d[10]; strcpy(d, "abc");`                        | `d` 变为 `"abc"`（含 `\0`）；返回指向 `dest` 的指针 | 复制源字符串到目标，包含终止符。               |
| `strncpy(char *dest, const char *src, size_t n)` `(dest, src, n)` | `char d[5]; strncpy(d, "abcdef", 4);`                  | `d` 变为 `"abcd"`，后面未写入的字符不一定为 `\0`    | 复制前 `n` 个字符到目标，必要时填充 `\0`。     |
| `strcat(char *dest, const char *src)` `(dest, src)`          | `char d[10] = "ab"; strcat(d, "cd");`                  | `d` 变为 `"abcd"`                                   | 将源字符串追加到目标末尾。                     |
| `strncat(char *dest, const char *src, size_t n)` `(dest, src, n)` | `char d[10] = "ab"; strncat(d, "cd", 1);`              | `d` 变为 `"abc"`                                    | 将源前 `n` 个字符追加到目标。                  |
| `strcmp(const char *s1, const char *s2)` `(s1, s2)`          | `strcmp("abc", "abc")`                                 | `0`                                                 | 比较两字符串，返回差值（`0` 表示相等）。       |
| `strncmp(const char *s1, const char *s2, size_t n)` `(s1, s2, n)` | `strncmp("abcdef", "abcxyz", 3)`                       | `0`                                                 | 比较前 `n` 个字符。                            |
| `strchr(const char *s, int c)` `(s, c)`                      | `strchr("abcde", 'c')`                                 | 指向字符串 `"cde"` 的指针                           | 返回首个出现 `c` 的位置。                      |
| `strrchr(const char *s, int c)` `(s, c)`                     | `strrchr("abcac", 'a')`                                | 指向字符串 `"ac"` 的指针                            | 返回最后一次出现 `c` 的位置。                  |
| `strstr(const char *haystack, const char *needle)` `(haystack, needle)` | `strstr("hello world", "world")`                       | 指向 `"world"` 的指针                               | 返回子串第一次出现的位置。                     |
| `strtok(char *str, const char *delim)` `(str, delim)`        | `char s[]="a,b,c"; strtok(s, ",");`                    | 第一次返回 `"a"`，后续再调用返回 `"b"`、`"c"`       | 根据分隔符拆分字符串。                         |
| `strtok_r(char *str, const char *delim, char **saveptr)` `(str, delim, saveptr)` | `char s[]="a b c"; char *ptr; strtok_r(s, " ", &ptr);` | —                                                   | 同 `strtok`，但线程安全；线程安全的 `strtok`。 |
| `strcspn(const char *s, const char *reject)` `(s, reject)`   | `strcspn("abcdef", "ce")`                              | `3`                                                 | 返回前缀长度，直到出现 `c` 或 `e` 为止。       |
| `strspn(const char *s, const char *accept)` `(s, accept)`    | `strspn("aaaabbbb", "a")`                              | `4`                                                 | 返回前缀中仅包含 `a` 的长度。                  |
| `strtol(const char *nptr, char **endptr, int base)` `(nptr, endptr, base)` | `char *e; long val = strtol("123abc", &e, 10);`        | `val=123`，`*e` 指向 `'a'`                          | 将字符串转换为长整型，记录未解析的位置。       |
| `strtoul(const char *nptr, char **endptr, int base)` `(nptr, endptr, base)` | `char *e; unsigned long val = strtoul("FF", &e, 16);`  | `val=255`，`*e` 指向 `'\0'`                         | 同 `strtol`，返回无符号长整型。                |
| `strncpy_s(char *dest, rsize_t destsz, const char *src, rsize_t count)` `(dest, destsz, src, count)` | `char d[5]; strncpy_s(d, 5, "abcd", 4);`               | `d` 变为 `"abcd"`                                   | 安全复制，检查目标大小。                       |

数组