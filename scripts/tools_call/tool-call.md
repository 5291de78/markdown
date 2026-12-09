## 动作⼀：定义⼯具

⽤ JSON Schema 声明⼯具

## 动作⼆：模型下单

输出结构化的 tool_calls ：

## 动作三：回传结果

OpenAI 的 Chat Completions 协议是业界事实标准

[OpenAI API 协议、 Chat Completions API、Responses API 协议 对比和联系，适用场景以及还有哪些其他协议详解_openai协议api-CSDN博客](https://blog.csdn.net/bsklhao/article/details/161458065)

## 细节

arguments 是 JSON 字符串，不是字典

 回传结果⽤ tool_call_id ，不是 tool_name

![1796820172992](C:\Users\wangq\Desktop\markdown\计算机科学\mind_pic\1796820172992.png)

> `shell = True`会执⾏模型⽣成的任意命令。⽣产环境务必加命令⽩名单，或
> 先打印、⼈⼯确认再执⾏，防⽌模型"想歪了"执⾏ 