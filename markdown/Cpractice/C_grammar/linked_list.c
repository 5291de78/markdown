/* 单向链表 - 仿 p08_warehouse 的风格：typedef struct + static 函数 + 文件级 static 数据
 * 功能：头插 / 尾插 / 按值删除 / 查找 / 打印 / 释放
 */
#include <stdio.h>
#include <stdlib.h>

/* ---------- 结构体：链表的"一节" ---------- */
typedef struct Node {
    int data;              /* 这一节装的数据 */
    struct Node *next;     /* 指向下一节；注意这里必须用 struct Node，不能写 Node */
} Node;

/* ---------- 文件级 static 变量：只有本文件能看见 ---------- */
static Node *g_head = NULL;   /* 头指针，空表 = NULL */

/* ---------- static 函数：本文件的"私有函数" ---------- */

/* 造一个新节点，失败返回 NULL */
static Node *new_node(int data) {
    Node *p = (Node *)malloc(sizeof(Node));
    if (!p) return NULL;
    p->data = data;
    p->next = NULL;
    return p;
}

/* 头插：新节点成为新的第一节。成功 1 失败 0 */
static int push_front(int data) {
    Node *p = new_node(data);
    if (!p) return 0;
    p->next = g_head;
    g_head = p;
    return 1;
}

/* 尾插：走到最后一节，挂上去 */
static int push_back(int data) {
    Node *p = new_node(data);
    Node *cur;
    if (!p) return 0;
    if (g_head == NULL) {          /* 空表：新节点就是头 */
        g_head = p;
        return 1;
    }
    cur = g_head;
    while (cur->next != NULL)      /* 停在最后一节 */
        cur = cur->next;
    cur->next = p;
    return 1;
}

/* 按值查找：找到返回节点指针，否则 NULL */
static Node *find(int data) {
    Node *cur = g_head;
    while (cur != NULL) {
        if (cur->data == data) return cur;
        cur = cur->next;
    }
    return NULL;
}

/* 按值删除：成功 1，没找到 0 */
static int delete_(int data) {
    Node *cur = g_head, *prev = NULL;
    while (cur != NULL) {
        if (cur->data == data) {
            if (prev == NULL)      /* 删的是头 */
                g_head = cur->next;
            else
                prev->next = cur->next;   /* 跳过这一节 */
            free(cur);                   /* 还内存 */
            return 1;
        }
        prev = cur;
        cur = cur->next;
    }
    return 0;
}

static void print(void) {
    Node *cur = g_head;
    if (!cur) { printf("(空表)\n"); return; }
    while (cur != NULL) {
        printf("%d -> ", cur->data);
        cur = cur->next;
    }
    printf("NULL\n");
}

/* 全部释放：遍历一节还一节 */
static void free_all(void) {
    Node *cur = g_head;
    while (cur != NULL) {
        Node *next = cur->next;    /* 先记住下一节再放掉当前节 */
        free(cur);
        cur = next;
    }
    g_head = NULL;
}

/* ---------- 演示 ---------- */
int main(void) {
    push_back(1);
    push_back(2);
    push_back(3);
    push_front(0);
    print();                       /* 0 -> 1 -> 2 -> 3 -> NULL */

    printf("find(2): %s\n", find(2) ? "找到了" : "没有");

    delete_(0);                    /* 删头 */
    delete_(3);                    /* 删尾 */
    print();                       /* 1 -> 2 -> NULL */
    printf("delete_(99): %s\n", delete_(99) ? "成功" : "没有");

    free_all();
    print();                       /* (空表) */
    return 0;
}
