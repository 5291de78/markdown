// xuexi.c —— 实验室安全教育平台"在线学习"心跳程序（可配置 / 回包解析 / 异常告警版）
//
// 用法:
//   xuexi.exe                 按 config.txt 配置运行
//   xuexi.exe 30              间隔 30 秒（覆盖 config.txt 的 interval）
//   xuexi.exe 30 10           间隔 30 秒，共 10 次（0 = 无限）
//
// 配置文件: 与 exe 同目录的 config.txt，每行 key=value，# 开头为注释。
//   过期后只需改 config.txt 里的 cookie，重新启动程序即可，无需重新编译。
//
// 编译 (MinGW):  g++ xuexi.c -o xuexi.exe -lwinhttp -O2
// 编译 (MSVC):   cl xuexi.c /O2

#include <windows.h>
#include <winhttp.h>
#include <stdio.h>
#include <string.h>
#include <ctype.h>

#pragma comment(lib, "winhttp.lib")

// ==================== 配置 ====================
static char  g_cookie[2048] = "";
static char  g_ua[512]      = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)";
static int   g_interval     = 60;    // 间隔秒数
static int   g_rounds       = 0;     // 总次数，0 = 无限
static int   g_max_fail     = 5;     // 连续失败多少次后自动停止

static const wchar_t *HOST   = L"labsafetest.uestc.edu.cn";
static const wchar_t *PATH   = L"/exam_xuexi_online.php";
static const char    *BODY   = "cmd=xuexi_online";
static const wchar_t *REFERER =
    L"Referer: https://labsafetest.uestc.edu.cn/redir.php?catalog_id=121&object_id=2733\r\n";

// 从 exe 所在目录读 config.txt
static int load_config(void) {
    char path[MAX_PATH], line[2304];
    GetModuleFileNameA(NULL, path, MAX_PATH);
    char *slash = strrchr(path, '\\');
    if (slash) strcpy(slash + 1, "config.txt");

    FILE *fp = fopen(path, "r");
    if (!fp) return 0;
    while (fgets(line, sizeof(line), fp)) {
        char *p = line;
        while (isspace((unsigned char)*p)) ++p;
        if (*p == '#' || *p == '\0') continue;
        char *eq = strchr(p, '=');
        if (!eq) continue;
        *eq = '\0';
        char *key = p, *val = eq + 1;
        // 去尾部空白和换行
        char *e = val + strlen(val);
        while (e > val && isspace((unsigned char)e[-1])) --e;
        *e = '\0';
        if (!strcmp(key, "cookie"))      strncpy(g_cookie, val, sizeof(g_cookie) - 1);
        else if (!strcmp(key, "user_agent")) strncpy(g_ua, val, sizeof(g_ua) - 1);
        else if (!strcmp(key, "interval"))   g_interval = atoi(val);
        else if (!strcmp(key, "rounds"))     g_rounds   = atoi(val);
        else if (!strcmp(key, "max_fail"))   g_max_fail = atoi(val);
    }
    fclose(fp);
    return 1;
}

// ==================== 回包 JSON 解析 ====================
// 提取 "status":N，找不到返回 -1
static int json_status(const char *body) {
    const char *p = strstr(body, "\"status\"");
    if (!p) return -1;
    p = strchr(p, ':');
    return p ? atoi(p + 1) : -1;
}

// 提取 "shichang":"..." 并解码 \uXXXX 为 UTF-8 中文，成功返回 1
static int json_shichang(const char *body, char *out, size_t outsz) {
    const char *p = strstr(body, "\"shichang\"");
    if (!p) return 0;
    p = strchr(p, ':');
    if (!p) return 0;
    p = strchr(p, '"');
    if (!p) return 0;
    ++p;
    size_t o = 0;
    while (*p && *p != '"' && o + 4 < outsz) {
        if (p[0] == '\\' && p[1] == 'u' &&
            isxdigit((unsigned char)p[2]) && isxdigit((unsigned char)p[3]) &&
            isxdigit((unsigned char)p[4]) && isxdigit((unsigned char)p[5])) {
            // 必须手动逐位解析恰好 4 个十六进制位——strtoul 会把后面紧跟的
            // 十六进制字符（如 \u5206 后面的 "1"）也吃掉
            unsigned cp =
                ((unsigned)(isdigit((unsigned char)p[2]) ? p[2]-'0' : tolower(p[2])-'a'+10) << 12) |
                ((unsigned)(isdigit((unsigned char)p[3]) ? p[3]-'0' : tolower(p[3])-'a'+10) << 8)  |
                ((unsigned)(isdigit((unsigned char)p[4]) ? p[4]-'0' : tolower(p[4])-'a'+10) << 4)  |
                (unsigned)(isdigit((unsigned char)p[5]) ? p[5]-'0' : tolower(p[5])-'a'+10);
            if (cp < 0x80) { out[o++] = (char)cp; }
            else if (cp < 0x800) {
                out[o++] = (char)(0xC0 | (cp >> 6));
                out[o++] = (char)(0x80 | (cp & 0x3F));
            } else {
                out[o++] = (char)(0xE0 | (cp >> 12));
                out[o++] = (char)(0x80 | ((cp >> 6) & 0x3F));
                out[o++] = (char)(0x80 | (cp & 0x3F));
            }
            p += 6;
        } else {
            out[o++] = *p++;
        }
    }
    out[o] = '\0';
    return o > 0;
}

// ==================== 告警 ====================
static void alert(const char *reason, const char *advice) {
    MessageBeep(MB_ICONHAND);
    printf("  [警报] %s\n  [建议] %s\n", reason, advice);
}

// WinHTTP 错误码 → 原因与建议
static void explain_winerror(DWORD err) {
    switch (err) {
    case 12002: alert("网络超时 (ERROR_WINHTTP_TIMEOUT)",
                      "检查网络连通性；校园网可能需要先登录认证或挂 VPN"); break;
    case 12007: alert("DNS 解析失败 (NAME_NOT_RESOLVED)",
                      "检查本机 DNS / 代理设置，确认能访问 labsafetest.uestc.edu.cn"); break;
    case 12029: alert("无法连接到服务器 (CANNOT_CONNECT)",
                      "检查网络、防火墙、校园网认证状态"); break;
    case 12030: alert("连接被异常重置 (CONNECTION_ERROR)",
                      "网络不稳定或服务器拒绝，稍后重试；频繁出现请换网络环境"); break;
    case 12152: alert("服务器响应格式异常 (INVALID_SERVER_RESPONSE)",
                      "服务端可能正在维护，稍后重试"); break;
    default:    alert("请求失败", "查看错误码含义；持续失败请检查网络与 Cookie"); break;
    }
    printf("  (WinHTTP 错误码: %lu)\n", err);
}

// HTTP 状态码 → 原因与建议
static int handle_http_status(DWORD code) {
    switch (code) {
    case 200: return 1;                       // 正常，交给 JSON 解析
    case 301: case 302: case 303: case 307: case 308:
        alert("服务器要求重定向（通常是跳 CAS 登录页）",
              "Cookie 已过期！重新登录平台抓包，更新 config.txt 中的 cookie 后重启程序");
        return 0;
    case 401: case 403:
        alert("服务器拒绝访问 (401/403)",
              "Cookie 无效或平台开启了防护（如 WAF/频率限制）；更新 Cookie，或增大请求间隔");
        return 0;
    case 404:
        alert("接口不存在 (404)", "检查 PATH 是否被修改");
        return 0;
    default:
        if (code >= 500) alert("服务器内部错误 (5xx)", "平台端故障，稍后重试");
        else             alert("意外的 HTTP 状态码", "抓包对比正常请求，检查配置");
        return 0;
    }
}

// ==================== 发送一次请求 ====================
static int send_once(int round) {
    HINTERNET hSession = NULL, hConnect = NULL, hRequest = NULL;
    DWORD err = 0, status = 0, slen = sizeof(status), read = 0, total = 0;
    char buf[8192] = {0};
    wchar_t headers[4096] = {0};
    int ok = 0;

    // 组装请求头（Cookie 与 UA 来自配置）
    _snwprintf(headers, 4095,
        L"Content-Type: application/x-www-form-urlencoded; charset=UTF-8\r\n"
        L"X-Requested-With: XMLHttpRequest\r\n"
        L"%s"
        L"User-Agent: %S\r\n"
        L"Cookie: %S\r\n",
        REFERER, g_ua, g_cookie);

    hSession = WinHttpOpen(L"xuexi-online/2.0",
        WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
        WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!hSession) goto fail;

    hConnect = WinHttpConnect(hSession, HOST, INTERNET_DEFAULT_HTTPS_PORT, 0);
    if (!hConnect) goto fail;

    hRequest = WinHttpOpenRequest(hConnect, L"POST", PATH,
        NULL, WINHTTP_NO_REFERER,
        WINHTTP_DEFAULT_ACCEPT_TYPES, WINHTTP_FLAG_SECURE);
    if (!hRequest) goto fail;

    if (!WinHttpSendRequest(hRequest, headers, (DWORD)-1,
            (LPVOID)BODY, (DWORD)strlen(BODY), (DWORD)strlen(BODY), 0))
        goto fail;
    if (!WinHttpReceiveResponse(hRequest, NULL)) goto fail;

    WinHttpQueryHeaders(hRequest,
        WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER,
        WINHTTP_HEADER_NAME_BY_INDEX, &status, &slen, WINHTTP_NO_HEADER_INDEX);

    while (total < sizeof(buf) - 1 &&
           WinHttpReadData(hRequest, buf + total, sizeof(buf) - 1 - total, &read) && read > 0)
        total += read;

    if (!handle_http_status(status)) goto done;      // 已告警

    {   // 解析业务 JSON
        int st = json_status(buf);
        char shichang[128] = {0};
        int has_t = json_shichang(buf, shichang, sizeof(shichang));
        if (st == 1) {
            printf("[第 %d 次] HTTP 200 | status=1 成功 | 时长: %s\n",
                   round, has_t ? shichang : "(未返回)");
            ok = 1;
        } else if (st == -1) {
            alert("回包不是预期的 JSON（可能返回了 HTML 页面）",
                  "Cookie 可能已过期或平台改版；抓包对比，必要时更新 config.txt");
            printf("  原始回包: %.200s\n", buf);
        } else {
            alert("业务状态码非 1（请求被拒绝）",
                  "可能触发频率限制或账号异常；拉长 interval，或重新登录抓包换 Cookie");
            printf("  原始回包: %.200s\n", buf);
        }
    }
    goto done;

fail:
    err = GetLastError();
    explain_winerror(err);
done:
    if (hRequest) WinHttpCloseHandle(hRequest);
    if (hConnect) WinHttpCloseHandle(hConnect);
    if (hSession) WinHttpCloseHandle(hSession);
    return ok;
}

// ==================== 入口 ====================
int main(int argc, char **argv) {
    SetConsoleOutputCP(CP_UTF8);   // 让控制台正确显示中文

    int cfg = load_config();
    printf("=== 在线学习心跳程序 v2.0 ===\n");
    if (!cfg) {
        alert("未找到 config.txt", "在 exe 同目录创建 config.txt，写入 cookie=你的Cookie");
        return 1;
    }
    if (!g_cookie[0]) {
        alert("config.txt 中 cookie 为空", "从浏览器抓包复制 Cookie 整行填入 config.txt");
        return 1;
    }
    printf("已加载配置:\n  Cookie: %.40s...\n  UA: %.40s\n  间隔: %d 秒, 连续失败 %d 次后停止\n\n",
           g_cookie, g_ua, g_interval, g_max_fail);

    if (argc > 1) g_interval = atoi(argv[1]);
    if (argc > 2) g_rounds   = atoi(argv[2]);

    int consecutive_fail = 0;
    for (int round = 1; g_rounds == 0 || round <= g_rounds; ++round) {
        if (!send_once(round)) {
            if (++consecutive_fail >= g_max_fail) {
                alert("连续失败次数达到上限，程序停止",
                      "最可能的原因：Cookie 过期。重新登录抓包更新 config.txt 后再运行");
                break;
            }
        } else {
            consecutive_fail = 0;
        }
        if (g_rounds != 0 && round >= g_rounds) break;
        Sleep((DWORD)g_interval * 1000);
    }
    return 0;
}
