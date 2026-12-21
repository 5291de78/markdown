/* 简单进销存 - p08_warehouse 的 C 语言重写版
 * 功能：数字菜单选择；显示存货列表 / 入库 / 出库 / 修改 / 删除 / 退出
 *       启动时从 warehouse.txt 读取库存，退出时保存
 *
 * C++ -> C 对照：
 *   vector<string>  ->  定长数组 char items[MAX][NAMELEN] + 计数 count
 *   string          ->  char 数组（'\0' 结尾）
 *   getline(cin)    ->  fgets(buf, sizeof buf, stdin)
 *   ifstream/ofstream -> FILE* + fgets/fprintf
 *   cout/cin        ->  printf/scanf（本程序一律用 fgets 读入，避免 scanf 残留换行）
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <limits.h>
#include <windows.h>

#define MAX_ITEMS 1000
#define NAME_LEN   64
#define LINE_BUF  256
#define SAVE_FILE "warehouse.txt"

/* ---------- 数据 ---------- */
typedef struct {
    char items[MAX_ITEMS][NAME_LEN];   /* 货品名称 */
    unsigned int qty[MAX_ITEMS];       /* 对应数量 */
    int count;                         /* 当前条目数 */
} Warehouse;

static Warehouse g_wh;
static const int MAX_LEN = 56;         /* 屏幕分隔线宽度 */

/* ---------- 字符串小工具 ---------- */

/* 去掉首尾空白，返回 s 本身（原地修改） */
static char *trim(char *s) {
    char *end;
    while (isspace((unsigned char)*s)) s++;          /* 跳过首部空白 */
    if (*s == '\0') return s;
    end = s + strlen(s) - 1;
    while (end > s && isspace((unsigned char)*end)) *end-- = '\0';
    return s;
}

/* 大小写不敏感比较：相等返回 1，否则 0 */
static int match_func(const char *a, const char *b) {
    while (*a && *b) {
        if (tolower((unsigned char)*a) != tolower((unsigned char)*b)) return 0;
        a++; b++;
    }
    return *a == *b;
}

/* 按名称查找，找到返回下标，否则 -1 */
static int find_index(const Warehouse *w, const char *name) {
    int i;
    for (i = 0; i < w->count; i++)
        if (match_func(w->items[i], name)) return i;
    return -1;
}

/* 整串是否全是数字（至少 1 位） */
static int all_digits(const char *s) {
    if (*s == '\0') return 0;
    for (; *s; s++)
        if (!isdigit((unsigned char)*s)) return 0;
    return 1;
}

/* ---------- 存档 ---------- */

/* 返回 1 成功打开（或文件不存在），0 表示无需提示；坏行打印警告 */
static int load_(Warehouse *w) {
    FILE *fp = fopen(SAVE_FILE, "r");
    char line[LINE_BUF];
    int lineNo = 0, badLines = 0;
    if (!fp) return 0;                               /* 文件不存在（首次运行），不算损坏 */

    while (fgets(line, sizeof line, fp)) {
        char *name, *numStr, *pos;
        lineNo++;
        line[strcspn(line, "\r\n")] = '\0';          /* 去掉行尾换行 */
        if (lineNo == 1 && strncmp(line, "\xEF\xBB\xBF", 3) == 0)
            memmove(line, line + 3, strlen(line + 3) + 1);  /* 去 UTF-8 BOM */

        /* 行格式：型号 数量。型号允许含空格，数量是行尾最后一个字段 */
        pos = strrchr(line, ' ');
        if (!pos) { badLines++; goto bad; }
        *pos = '\0';
        name = trim(line);
        numStr = trim(pos + 1);
        if (*name == '\0' || !all_digits(numStr)) { badLines++; goto bad; }
        {
            unsigned long v = strtoul(numStr, NULL, 10);
            if (v > UINT_MAX || w->count >= MAX_ITEMS) { badLines++; goto bad; }
            strncpy(w->items[w->count], name, NAME_LEN - 1);
            w->items[w->count][NAME_LEN - 1] = '\0';
            w->qty[w->count] = (unsigned int)v;
            w->count++;
        }
        continue;
    bad:
        printf("  ! 存档损坏：第 %d 行无法解析，已跳过 -> \"%s\"\n", lineNo, line);
    }
    fclose(fp);
    if (badLines > 0)
        printf("  ! 共 %d 行损坏数据未载入，请检查 %s 是否被改坏\n", badLines, SAVE_FILE);
    return 1;
}

static int save_(const Warehouse *w) {
    FILE *fp = fopen(SAVE_FILE, "w");
    int i;
    if (!fp) return 0;
    for (i = 0; i < w->count; i++)
        fprintf(fp, "%s %u\n", w->items[i], w->qty[i]);
    return fclose(fp) == 0;
}

/* ---------- 业务操作 ---------- */

/* 入库：0 成功；1 数量溢出；2 仓库已满；3 保存失败 */
static int stock_in(Warehouse *w, const char *name, unsigned int num) {
    int idx = find_index(w, name);
    if (idx >= 0) {
        if (num > UINT_MAX - w->qty[idx]) return 1;
        w->qty[idx] += num;
    } else {
        if (w->count >= MAX_ITEMS) return 2;
        strncpy(w->items[w->count], name, NAME_LEN - 1);
        w->items[w->count][NAME_LEN - 1] = '\0';
        w->qty[w->count] = num;
        w->count++;
    }
    return save_(w) ? 0 : 3;
}

/* 出库：0 成功；1 无此货品；2 库存不足；3 保存失败 */
static int stock_out(Warehouse *w, const char *name, unsigned int num) {
    int idx = find_index(w, name);
    if (idx < 0) return 1;
    if (w->qty[idx] < num) return 2;
    w->qty[idx] -= num;
    return save_(w) ? 0 : 3;
}

/* 修改：成功 1，编号越界 0 */
static int revise(Warehouse *w, int i, const char *name, unsigned int num) {
    if (i < 0 || i >= w->count) return 0;
    strncpy(w->items[i], name, NAME_LEN - 1);
    w->items[i][NAME_LEN - 1] = '\0';
    w->qty[i] = num;
    return save_(w);
}

/* 删除：成功 1，编号越界 0。数组删除 = 后面元素整体前移 */
static int delete_(Warehouse *w, int i) {
    if (i < 0 || i >= w->count) return 0;
    memmove(w->items[i], w->items[i + 1], (size_t)(w->count - i - 1) * NAME_LEN);
    memmove(&w->qty[i], &w->qty[i + 1], (size_t)(w->count - i - 1) * sizeof(unsigned int));
    w->count--;
    return save_(w);
}

/* ---------- 界面 ---------- */

static void line_(void) {
    int i;
    for (i = 0; i < MAX_LEN; i++) putchar('=');
    putchar('\n');
}

static void center(const char *s) {
    int l = (int)(MAX_LEN - strlen(s)) / 2;
    if (l < 0) l = 0;
    printf("%*s%s\n", l, "", s);
}

static void greeting(void) {
    line_();
    center("WELCOME TO warehouse manager sys:)");
    line_();
}

static void menu(void) {
    putchar('\n');
    line_();
    center("MENU");
    printf("  1. 显示存货列表\n"
           "  2. 入库\n"
           "  3. 出库\n"
           "  4. 修改条目\n"
           "  5. 删除条目\n"
           "  0. 退出程序\n");
    line_();
}

static void show_items(const Warehouse *w) {
    int i;
    if (w->count == 0) {
        center("(仓库空空如也)");
        return;
    }
    printf("  编号   型号        数量\n");
    for (i = 0; i < w->count; i++)
        printf("  %-6d%-12s %u\n", i, w->items[i], w->qty[i]);
}

/* ---------- 输入 ---------- */

/* 读一行并 trim；EOF 返回 0 */
static int read_line(const char *prompt, char *out, int outSize) {
    char buf[LINE_BUF];
    char *s;
    printf("%s", prompt);
    if (!fgets(buf, sizeof buf, stdin)) return 0;
    s = trim(buf);
    strncpy(out, s, (size_t)outSize - 1);
    out[outSize - 1] = '\0';
    return 1;
}

/* 严格读入一个 [minV, maxV] 内的非负整数；EOF 返回 0 */
static int read_number(const char *prompt, long long minV, long long maxV, long long *out) {
    char buf[LINE_BUF];
    while (1) {
        char *s;
        printf("%s", prompt);
        if (!fgets(buf, sizeof buf, stdin)) return 0;
        s = trim(buf);
        if (*s == '\0')  { printf("  ! 输入不能为空\n"); continue; }
        if (*s == '-')   { printf("  ! 不能输入负数\n"); continue; }
        if (!all_digits(s)) { printf("  ! 请输入非负整数\n"); continue; }
        {
            long long v = strtoll(s, NULL, 10);
            if (v < minV || v > maxV) {
                printf("  ! 超出允许范围（%lld ~ %lld）\n", minV, maxV);
                continue;
            }
            *out = v;
            return 1;
        }
    }
}

/* ---------- 主流程 ---------- */

int main(void) {
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);

    if (!load_(&g_wh))
        printf("  提示：未找到 %s，从空仓库开始（首次运行属正常）。\n", SAVE_FILE);
    greeting();

    while (1) {
        long long choice;
        menu();
        if (!read_number("请选择: ", 0, 9, &choice)) break;

        if (choice == 1) {
            system("cls");
            show_items(&g_wh);
        }
        else if (choice == 2) {
            char name[NAME_LEN]; long long num; int r;
            if (!read_line("货品名称: ", name, sizeof name)) break;
            if (name[0] == '\0') { system("cls"); printf("  ! 货品名称不能为空\n"); continue; }
            if (!read_number("入库数量: ", 1, UINT_MAX, &num)) break;
            r = stock_in(&g_wh, name, (unsigned int)num);
            system("cls");
            if (r == 0)      printf("  -> 入库成功，已保存\n");
            else if (r == 1) printf("  ! 入库被拒绝：库存总量将超过最大值（溢出）\n");
            else if (r == 2) printf("  ! 仓库已满（%d 条），无法新增\n", MAX_ITEMS);
            else             printf("  ! 入库成功但写入文件失败\n");
        }
        else if (choice == 3) {
            char name[NAME_LEN]; long long num; int r;
            if (!read_line("货品名称: ", name, sizeof name)) break;
            if (name[0] == '\0') { system("cls"); printf("  ! 货品名称不能为空\n"); continue; }
            if (!read_number("出库数量: ", 1, UINT_MAX, &num)) break;
            r = stock_out(&g_wh, name, (unsigned int)num);
            system("cls");
            if (r == 0)      printf("  -> 出库成功，已保存\n");
            else if (r == 1) printf("  ! 无此货品\n");
            else if (r == 2) printf("  ! 库存不足，出库被拒绝\n");
            else             printf("  ! 出库成功但保存失败，请检查 %s 是否可写\n", SAVE_FILE);
        }
        else if (choice == 4) {
            char name[NAME_LEN]; long long i, num;
            system("cls");
            show_items(&g_wh);
            if (!read_number("要修改的编号: ", 0, INT_MAX, &i)) break;
            if (!read_line("新名称: ", name, sizeof name)) break;
            if (name[0] == '\0') { printf("  ! 新名称不能为空\n"); continue; }
            if (!read_number("新数量: ", 0, UINT_MAX, &num)) break;
            if (revise(&g_wh, (int)i, name, (unsigned int)num)) printf("  -> 修改成功\n");
            else printf("  ! 编号越界\n");
        }
        else if (choice == 5) {
            long long i;
            system("cls")
            ;
            show_items(&g_wh);
            if (!read_number("要删除的编号: ", 0, INT_MAX, &i)) break;
            if (delete_(&g_wh, (int)i)) printf("  -> 删除成功\n");
            else printf("  ! 编号越界\n");
        }
        else if (choice == 0) {
            break;
        }
        else {
            printf("  ! 没有这个功能，请重新选择\n");
        }
    }
    save_(&g_wh);
    printf("库存已保存，再见 :)\n");
    return 0;
}
