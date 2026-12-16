# **C语言**

## 占位符

---

### 📌 一、核心占位符（按数据类型分类）
| 占位符 | 说明                  | 示例                      | 输出示例                |
| ------ | --------------------- | ------------------------- | ----------------------- |
| `%d`   | 十进制整数（有符号）  | `printf("%d", 10);`       | `10`                    |
| `%u`   | 无符号十进制整数      | `printf("%u", -1);`       | `4294967295` (32位系统) |
| `%x`   | 小写十六进制整数      | `printf("%x", 255);`      | `ff`                    |
| `%X`   | 大写十六进制整数      | `printf("%X", 255);`      | `FF`                    |
| `%o`   | 八进制整数            | `printf("%o", 10);`       | `12`                    |
| `%c`   | 单个字符              | `printf("%c", 'A');`      | `A`                     |
| `%s`   | 字符串（C风格）       | `printf("%s", "Hello");`  | `Hello`                 |
| `%f`   | 浮点数（小数形式）    | `printf("%f", 3.14);`     | `3.140000`              |
| `%e`   | 科学计数法（小写`e`） | `printf("%e", 123456);`   | `1.234560e+05`          |
| `%g`   | 自动选择`%f`或`%e`    | `printf("%g", 0.000123);` | `0.000123`              |
| `%p`   | 指针地址（十六进制）  | `printf("%p", &var);`     | `0x7ffeeb2a1a20`        |
| `%%`   | 输出百分号`%`本身     | `printf("%%");`           | `%`                     |

---

### 📌 二、修饰符（控制格式）
在占位符中插入修饰符，可控制**宽度**、**精度**、**对齐**等：

| 修饰符       | 说明                                           | 示例                      | 输出示例 |
| ------------ | ---------------------------------------------- | ------------------------- | -------- |
| `width`      | 最小字段宽度（不足补空格）                     | `printf("%5d", 10);`      | `   10`  |
| `-`          | 左对齐（默认右对齐）                           | `printf("%-5d", 10);`     | `10   `  |
| `0`          | 用`0`填充（代替空格）                          | `printf("%05d", 10);`     | `00010`  |
| `.precision` | 小数点后保留位数（浮点数）或截断长度（字符串） | `printf("%.2f", 3.1415);` | `3.14`   |
| `*`          | 动态宽度/精度（需额外参数指定）                | `printf("%*s", 5, "Hi");` | `   Hi`  |

---

### 📌 三、常见用法示例

#### 1. 整数格式化
```c
int num = 42;
printf("十进制: %d, 十六进制: %x, 八进制: %o\n", num, num, num);
// 输出: 十进制: 42, 十六进制: 2a, 八进制: 52
```

#### 2. 浮点数精度控制
```c
double pi = 3.1415926535;
printf("默认: %f, 保留2位: %.2f, 科学计数法: %e\n", pi, pi, pi);
// 输出: 默认: 3.141593, 保留2位: 3.14, 科学计数法: 3.141593e+00
```

#### 3. 字符串和字符
```c
char ch = 'X';
char str[] = "C Programming";
printf("字符: %c, 字符串: %s\n", ch, str);
// 输出: 字符: X, 字符串: C Programming
```

#### 4. 指针地址
```c
int a = 10;
printf("地址: %p\n", (void*)&a); // 必须强制转换为void*
// 输出: 地址: 0x7ffeea3b1a3c
```

#### 5. 修饰符组合（宽度+精度）
```c
printf("|%5d|%-5d|%05d|%.2f|\n", 123, 123, 123, 3.1415);
// 输出: |  123|123  |00123|3.14|
```

---

### ⚠️ 重要注意事项
1. **类型匹配**
   
   - `printf`中必须确保占位符与变量类型一致（如`%d`对应`int`，`%f`对应`double`）。
   - ❌ 错误：`printf("%d", 3.14);` → 未定义行为
- ✅ 正确：`printf("%f", 3.14);`
  
2. **`scanf`的特殊规则**
   
   - `scanf`中浮点数用`%f`（`float`）或`%lf`（`double`）：
     ```c
     float f;
     double d;
     scanf("%f", &f); // 正确
     scanf("%lf", &d); // 正确
     ```
  ```
   
3. **字符串输入安全**
   - 避免用`scanf("%s", str)`，防止缓冲区溢出！
     ✅ **推荐**：`scanf("%10s", str);`（限制最多读10个字符）

4. **指针输出**
   - `printf("%p", ptr)` 需强制转换为`void*`：
     ```c
     printf("%p", (void*)ptr); // 正确
  ```

---

### 📌 四、常见错误总结
| 错误写法              | 问题                        | 正确写法                     |
| --------------------- | --------------------------- | ---------------------------- |
| `printf("%d", 3.14);` | 浮点数用整数占位符          | `printf("%f", 3.14);`        |
| `scanf("%s", str);`   | 未限制长度，可能溢出        | `scanf("%19s", str);`        |
| `printf("%p", &var);` | 未转为void*，编译器可能报错 | `printf("%p", (void*)&var);` |

---

### 💡 总结
- **核心占位符**：`%d`, `%u`, `%x`, `%f`, `%c`, `%s`, `%p`。
- **修饰符**：`%5d`, `%.2f`, `%-5s` 等。
- **关键原则**：**占位符类型必须与变量类型严格匹配**，否则程序会崩溃或输出错误。

> ✨ **提示**：在`printf`/`scanf`中，占位符的数量必须和参数数量一致，且顺序对应，否则会导致未定义行为（如程序崩溃、
> 输出乱码）。

### **操作符**
| 操作符 | 作用                     | 频繁用途               |
|--------|--------------------------|------------------------|
| `&=`   | 保留指定位（清除其他位） | 清除标志位、掩码操作   |
| `\|=`  | 设置指定位               | 设置标志位、组合标志   |
| `^=`   | 翻转指定位               | 切换状态、加密/解密    |
| `<<=`  | 左移（乘以2的幂）        | 乘法优化、位域操作     |
| `>>=`  | 右移（除以2的幂）        | 除法优化、提取位域     |

# 常见库函数

C语言的标准库（Standard Library）提供了大量预定义的函数，用于处理输入输出、字符串操
作、数学计算、内存管理等常见任务。以下是**最常用且核心的库函数分类整理**，附带使用
示例和关键说明：

---

### 📌 **一、核心头文件与函数分类**
#### 1. **输入输出（`<stdio.h>`）**
| 函数            | 作用                          | 示例
|
|----------------|-----------------------------|-----------------------------|
| `printf()`     | 格式化输出到控制台              | `printf("Value: %d", x);`
 |
| `scanf()`      | 从键盘读取格式化输入             | `scanf("%d", &x);`
 |
| `fopen()`      | 打开文件（返回文件指针）         | `FILE *fp =
fopen("data.txt", "r");` |
| `fclose()`     | 关闭文件                       | `fclose(fp);`
|
| `fgets()`      | 安全读取一行字符串（避免缓冲区溢出） | `fgets(buffer, 100,
stdin);` |
| `sprintf()`    | 将格式化数据写入字符串           | `sprintf(str, "Num: %d",
10);` |

> 💡 **关键点**：
> - 所有I/O函数都需包含 `<stdio.h>`
> - 用 `fgets()` 代替 `gets()`（避免溢出漏洞）

---

#### 2. **字符串操作（`<string.h>`）**
以下是适配 Typora 格式的完整 Markdown 表格，完整还原了 CSV 中的所有数据：

| 函数名与参数类型                                | 传入参数实例                    | 执行结果                                                     |
| :---------------------------------------------- | :------------------------------ | :----------------------------------------------------------- |
| strcpy(char *, const char *)                    | strcpy(buf, "abc")              | 返回 buf，buf 内容变为 "abc"                                 |
| strncpy(char *, const char *, size_t)           | strncpy(buf, "abcdef", 3)       | 返回 buf，前 3 字节为 'a','b','c'；第 4 字节不由该函数写入，不保证 \0 结尾 |
| strlcpy(char *, const char *, size_t)           | strlcpy(buf, "abc", sizeof buf) | 返回 3，buf 内容为 "abc"                                     |
| stpcpy(char *, const char *)                    | stpcpy(buf, "abc")              | 返回 buf+3，即指向 buf 末尾 \0 的指针                        |
| strdup(const char *)                            | strdup("abc")                   | 返回新分配指针，内容为 "abc"，使用后需 free                  |
| strcat(char *, const char *)                    | strcat(buf, "abc")              | 返回 buf，buf 内容变为 "abc"                                 |
| strncat(char *, const char *, size_t)           | strncat(buf, "abcdef", 3)       | 返回 buf，buf 内容变为 "abc"                                 |
| strlcat(char *, const char *, size_t)           | strlcat(buf, "abc", sizeof buf) | 返回 3，buf 内容变为 "abc"                                   |
| strcmp(const char *, const char *)              | strcmp("a", "b")                | 返回负值（<0）                                               |
| strncmp(const char *, const char *, size_t)     | strncmp("abc", "abd", 2)        | 返回 0                                                       |
| strcasecmp(const char *, const char *)          | strcasecmp("Abc", "abc")        | 返回 0                                                       |
| strncasecmp(const char *, const char *, size_t) | strncasecmp("Abc", "abd", 2)    | 返回 0                                                       |
| strcoll(const char *, const char *)             | strcoll("a", "b")               | 返回负值（<0，受 locale 影响）                               |
| strchr(const char *, int)                       | strchr("abc", 'b')              | 返回指向 'b' 的指针                                          |
| strrchr(const char *, int)                      | strrchr("abcb", 'b')            | 返回指向最后一个 'b' 的指针                                  |
| strstr(const char *, const char *)              | strstr("abcabc", "bc")          | 返回指向第一个 "bc" 的指针                                   |
| strpbrk(const char *, const char *)             | strpbrk("abc", "cb")            | 返回指向 'b' 的指针                                          |
| strspn(const char *, const char *)              | strspn("abc", "ab")             | 返回 2                                                       |
| strcspn(const char *, const char *)             | strcspn("abc", "c")             | 返回 2                                                       |
| strlen(const char *)                            | strlen("abc")                   | 返回 3                                                       |
| memset(void *, int, size_t)                     | memset(buf, 0, 10)              | 返回 buf，前 10 字节均为 0                                   |
| memcpy(void *, const void *, size_t)            | memcpy(dst, src, 10)            | 返回 dst，复制 src 的 10 字节                                |
| memmove(void *, const void *, size_t)           | memmove(dst, src, 10)           | 返回 dst，复制 10 字节，可处理内存重叠                       |

> 💡 **关键点**：
> - **避免使用 `strcpy`/`strcat`**（无长度检查），优先用 `strncpy`/`strncat`
> - `strncmp()` 用于比较前N个字符

---

#### 3. **数学计算（`<math.h>`）**
| 函数             | 作用         | 示例                      |
| ---------------- | ------------ | ------------------------- |
| `sqrt()`         | 平方根       | `double d = sqrt(9.0);`   |
| `pow()`          | 指数运算     | `double d = pow(2, 3);`   |
| `sin()`, `cos()` | 三角函数     | `double d = sin(0.5);`    |
| `abs()`          | 整数绝对值   | `int a = abs(-10);`       |
| `fabs()`         | 浮点数绝对值 | `double d = fabs(-3.14);` |

> 💡 **关键点**：
> - 使用 `math.h` 需链接数学库：`gcc -lm file.c`
> - `ceil()`（向上取整）、`floor()`（向下取整）

---

#### 4. **内存管理（`<stdlib.h>`）**
| 函数         | 作用                | 示例                          |
|-------------|-------------------|-----------------------------|
| `malloc()`   | 动态分配内存          | `int *arr =
(int*)malloc(10*sizeof(int));` |
| `calloc()`   | 动态分配内存并初始化为0 | `int *arr = (int*)calloc(10,
sizeof(int));` |
| `realloc()`  | 重新分配内存          | `arr = (int*)realloc(arr,
20*sizeof(int));` |
| `free()`     | 释放内存             | `free(arr);`                |

> 💡 **关键点**：
> - **必须检查 `malloc` 返回值**：`if (arr == NULL) ...`
> - 释放内存后**务必置为 `NULL`**，避免野指针

---

#### 5. **其他高频函数**
| 头文件       | 函数        | 作用                               |
| ------------ | ----------- | ---------------------------------- |
| `<stdlib.h>` | `atoi()`    | 字符串转整数（`"123" → 123`）      |
| `<stdlib.h>` | `atof()`    | 字符串转浮点数（`"3.14" → 3.14`）  |
| `<ctype.h>`  | `isdigit()` | 判断字符是否为数字（`'5' → true`） |
| `<ctype.h>`  | `tolower()` | 字符转小写（`'A' → 'a'`）          |
| `<time.h>`   | `time()`    | 获取当前时间戳（秒）               |

---

# 指针

在 C 语言中，**数组名本质上就是一个指针**，但它的行为与普通指针有微妙区别。下面我将
从**数组名的指针特性**和**数组操作**两方面详细解释：

---

### 🔑 一、数组名如何体现指针的作用（核心原理）
#### 1. 数组名 = 首元素地址（即 `&arr[0]`）
```c
int arr[3] = {10, 20, 30};
// arr 本质 = &arr[0] (数组首地址)
```
- **关键点**：数组名在表达式中**自动转换为指向首元素的指针**（但数组名本身是**常量
指针**，不能修改）。

#### 2. 数组名 vs 普通指针（重要区别）

| 特性 | 数组名 `arr` | 普通指针 `int *p` |
|:---|:---|:---|
| **是否可修改** | ❌ 不能修改（`arr = &arr[1]` 错误） | ✅ 可修改（`p = p + 1` 有效） |
| **类型** | `int[3]`（数组类型）；表达式中多数情况下退化为 `int *` | `int *`（指向 int 的指针） |
| **`sizeof(arr)`** | 数组总大小+ | 指针大小（如 8 字节） |
| **`&arr`** | 整个数组的地址（类型 `int (*)[3]`） | 首元素地址（`int *`） |


#### 3. 用代码验证（关键演示）
```c
#include <stdio.h>

int main() {
    int arr[3] = {10, 20, 30};

    // 1. 数组名 = 首地址
    printf("arr = %p\n", (void*)arr);        // 输出: &arr[0]
    printf("&arr[0] = %p\n", (void*)&arr[0]); // 输出: 与上行相同

    // 2. arr + 1 指向 arr[1] (指针运算自动考虑元素大小)
    printf("arr + 1 = %p\n", (void*)(arr + 1)); // 输出: &arr[1]
    printf("&arr[1] = %p\n", (void*)&arr[1]);  // 输出: 与上行相同

    // 3. 通过指针访问元素
    printf("arr[0] = %d\n", arr[0]);          // 10
    printf("*(arr) = %d\n", *(arr));          // 10 (等价于 arr[0])
    printf("arr[1] = %d\n", arr[1]);          // 20
    printf("*(arr + 1) = %d\n", *(arr + 1));  // 20 (等价于 arr[1])

    // 4. 指针与数组名的类型区别
    printf("sizeof(arr) = %zu\n", sizeof(arr)); // 12 (3 * 4)
    int *p = arr;
    printf("sizeof(p) = %zu\n", sizeof(p));     // 8 (指针大小)

    return 0;
}
```
**输出示例**（地址可能不同）：
```
arr = 0x7ffeeb5b3a20
&arr[0] = 0x7ffeeb5b3a20
arr + 1 = 0x7ffeeb5b3a24
&arr[1] = 0x7ffeeb5b3a24
arr[0] = 10
*(arr) = 10
arr[1] = 20
*(arr + 1) = 20
sizeof(arr) = 12
sizeof(p) = 8
```

> 💡 **核心结论**：
> `arr[i]` 等价于 `*(arr + i)`，**数组名就是首地址指针**，但**不能被重新赋值**。

---

### 🛠 二、数组操作（基于指针特性）
#### 1. 遍历数组（两种等价方式）
```c
int arr[3] = {10, 20, 30};

// 方式1：下标访问（最常用）
for (int i = 0; i < 3; i++) {
    printf("%d ", arr[i]); // 10 20 30
}

// 方式2：指针访问（体现指针本质）
for (int *p = arr; p < arr + 3; p++) {
    printf("%d ", *p); // 10 20 30
}
```

#### 2. 二维数组（本质是数组的数组）
```c
int matrix[2][3] = {
    {1, 2, 3},
    {4, 5, 6}
};

// matrix = &matrix[0] (指向第一行的指针)
// matrix[0] = &matrix[0][0] (指向第一行首元素)
// matrix[1] = &matrix[1][0] (指向第二行首元素)

// 通过指针访问 matrix[1][2]
printf("%d\n", *(matrix[1] + 2)); // 6
printf("%d\n", *(*(matrix + 1) + 2)); // 6
```

#### 3. 字符串（特殊字符数组，以 '\0' 结尾）
```c
char str[] = "abc"; // 实际存储: {'a','b','c','\0'}
printf("%c\n", str[0]);   // 'a'
printf("%c\n", *(str + 1)); // 'b'
printf("%p\n", (void*)str); // 字符串首地址
```

---

### ⚠️ 三、常见错误与陷阱
#### 错误1：试图修改数组名
```c
int arr[3];
arr = arr + 1; // ❌ 错误！数组名是常量，不能赋值
```

#### 错误2：混淆 `arr` 和 `&arr`
```c
int arr[3];
printf("%p\n", arr);       // 首元素地址
printf("%p\n", &arr);      // 整个数组的地址（类型不同）
printf("%p\n", &arr[0]);   // 首元素地址（与 arr 相同）
```

#### 错误3：函数参数传递数组
```c
// 正确：传递首地址（自动转为指针）
void func(int *arr, int size) { ... }

// 错误：试图传递数组本身（语法错误）
void func(int arr[3]) { ... } // 实际等价于 int *arr
```

---

### 💎 总结：数组名的指针本质
| **表达式**    | **含义**                            | **等价写法** |
| ------------- | ----------------------------------- | ------------ |
| `arr`         | 首元素地址（`&arr[0]`）             | `&arr[0]`    |
| `arr + i`     | 第 `i` 个元素的地址（`&arr[i]`）    | `&arr[i]`    |
| `*(arr + i)`  | 第 `i` 个元素的值（`arr[i]`）       | `arr[i]`     |
| `sizeof(arr)` | 数组总字节数（`3 * sizeof(int)`）   | ——           |
| `&arr`        | 整个数组的地址（类型 `int (*)[3]`） | ——           |

> ✅ **记住**：
> **数组名 = 首地址指针**，但**不能被修改**。
> 所有数组操作（下标、遍历）都基于这个指针特性实现。

---

### 🌰 实战案例：用指针实现字符串反转
```c
#include <stdio.h>
#include <string.h>

void reverse(char *s) {
    int len = strlen(s);
    char *start = s;
    char *end = s + len - 1;

    while (start < end) {
        char tmp = *start;
        *start = *end;
        *end = tmp;
        start++;
        end--;
    }
}

int main() {
    char str[] = "hello";
    reverse(str);
    printf("%s\n", str); // 输出: olleh
    return 0;
}
```
**关键点**：
- `str` 是字符数组的首地址（指针）
- `str + len - 1` 指向最后一个字符
- 通过指针交换字符，无需下标

---



1. 从 `<stdio.h>` 和 `<string.h>` 开始（I/O 和字符串操作）
2. 掌握 `<stdlib.h>`（内存管理）
3. 补充 `<math.h>` 和 `<ctype.h>`（数学/字符处理）
4. 理解 `<time.h>`（时间相关，进阶用）

> 💡 **提示**：在 Linux 系统中，通过 `man 3 函数名` 查看官方手册（如 `man 3
> strlen`）。
> 例如：`man 3 printf` 会显示详细用法和错误码。

---

**掌握这些函数，你已能处理 95% 的日常 C 任务！** ⚡️
（注：避免自己实现字符串/内存操作，标准库已优化到极致）