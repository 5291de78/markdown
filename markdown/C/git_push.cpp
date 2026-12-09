#include <iostream>
#include <cstdlib>
#include <string>
using namespace std;

int main() {
    // 关键:cd 和 git 命令必须写在同一个 system 调用里,用 && 连接。
    // 因为每一次 system() 都会启动一个新的 cmd 进程,
    // 上一行的 cd 对下一行没有任何影响。
    // && 表示前一条命令成功才执行下一条,任何一步失败就停止。
    string cmd =
        "cd /d \"C:\\Users\\wangq\\PycharmProjects\\潜心练剑\" && "
        "git add . && "
        "git commit -m \"update by AP\" && "
        "git push";

    cout << "> " << cmd << endl;
    int code = system(cmd.c_str());

    if (code != 0) {
        cerr << "操作失败,退出码: " << code << endl;
        return 1;
    }
    cout << "推送完成" << endl;
    return 0;
}
