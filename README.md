# 初中一元一次方程错因诊断

## 原Agent文字分支＋MCP的ProcessBench评测

`eval_processbench_agent.py` 调用 `main.run(..., mode='mcp', input_type='text')`，不是直接Qwen评审。复用批量评测的原子保存、续跑和评分代码，输出独立保存到 `evaluation/processbench_agent/`。

```powershell
# 已设置OPENAI_API_KEY、DIAGNOSIS_MODEL=qwen4-max及OPENAI_BASE_URL后
.\.venv\Scripts\python.exe -B eval_processbench_agent.py --workers 8
# 失败重跑（成功记录仍跳过）
.\.venv\Scripts\python.exe -B eval_processbench_agent.py --workers 8 --retry-failed
```

默认数据仍为 `D:\Desktop\数据-基础\数据\processbench\gsm8k.jsonl`，不筛选400条。Agent仅接收problem/steps。ProcessBench标准label只由评分器读取；原始0基首错下标直接比较，全对-1。待确认错因标签与首错定位是不同字段，不因错因库不覆盖而丢弃合法的首错预测。

`results.json` 包含完整agent_output（模型轮次、MCP参数和结果、诊断、补救题）、标准label、预测、理由、耗时和状态。`summary.json` 另汇总模型请求数、实际MCP执行数、工具异常及补救验证；`attempts.jsonl` 保存所有历史尝试。工具调用异常但模型仍返回有效首错时，保留首错预测并在tool_errors单列。没有标准错因类别，不计算M17/M18分类准确率。模型请求超时固定沿用45秒，每题工具请求最多2次。

## 原Agent新增文字分支

```powershell
.\.venv\Scripts\python.exe main.py examples/text_transposition.json --input-type text --diagnosis mcp
.\.venv\Scripts\python.exe main.py examples/text_correct.json --input-type text --diagnosis mcp
```

Python调用：`main.run({'problem': problem, 'steps': steps}, logger, mode='mcp', input_type='text')`。输入保留完整原始步骤；即使包含label等字段，也不会传给模型。默认仍为equation分支，原入口和编号不变。

文字分支在 `text_agent.py`，首错由模型检查计算、列式、文字推理和结论；编号是原始steps的0基下标，全对-1，失败null并标记diagnosis_failed。这里不能用SymPy验证一般文字推理，因此输出明确标记 `sympy_verified_original_steps=false`。全对文字题也需调用模型判定，不像方程分支能先由SymPy跳过模型。

两个分支共用 `tool_diagnosis.run_tool_loop()`，允许模型自主请求本地MCP搜索，最多2次。并未强制检索。M17/M18复用原补救模板和SymPy验算；库外错因返回待确认，不强行分类。文字分支暂支持mcp/tools，不支持rule/model。此分支与此前直接Qwen评测脚本不同；此前92.5%不是新分支的成绩，也不自动重新运行400题。

## ProcessBench 完整文字解答评测（独立入口）

`eval_processbench_text.py` 独立于方程 Agent，不使用 SymPy 输入筛选。显式读取指定 gsm8k.jsonl，要求400条且id唯一，文件缺失会显示实际路径。每条请求只含题面和附0基index的全部原始步骤，不发送label、final_answer_correct或其他元数据。输出first_error_step=-1表示全对。

配置已有 OPENAI_API_KEY、DIAGNOSIS_MODEL、OPENAI_BASE_URL 后：

```powershell
$env:PYTHONIOENCODING = 'utf-8'
.\.venv\Scripts\python.exe -B -m unittest test_processbench_text -v
.\.venv\Scripts\python.exe -B eval_processbench_text.py --data 'D:\Desktop\数据-基础\数据\processbench\gsm8k.jsonl' --workers 8
# 续跑：成功记录自动跳过；加此开关会重跑失败/非法输出记录
.\.venv\Scripts\python.exe -B eval_processbench_text.py --workers 8 --retry-failed
```

`evaluation/processbench_text/results.json` 保存逐题id、label、prediction、reason、correct、elapsed_seconds、status和完整请求响应；`summary.json` 保存统计。`items/` 每条原子写入，`attempts.jsonl` 保留历史尝试，重跑失败不删除历史。`manifest.json` 保存数据哈希、模型地址和提示词；数据或配置改变会拒绝混用旧结果，应指定新 `--out`。普通续跑保留已有失败，--retry-failed只重跑失败。

全量准确率=判对数/400；有效预测准确率=判对数/有效预测数。request_failed和invalid_output单列且计入400分母，未完成条目显示pending。手写测试仅验证评分与解析逻辑，不充当真实模型成绩。每个请求默认90秒超时，无自动重试；不会回退到开发样例。

## 三组固定数据对比

配置 OPENAI_API_KEY、DIAGNOSIS_MODEL=qwen4-max 和 OPENAI_BASE_URL 后运行：

```powershell
.\.venv\Scripts\python.exe -B compare_frozen.py --inputs examples/dev_eval_inputs.json --gold examples/dev_eval_gold.json
```

脚本复用 main.run，逐题运行 rule、model、mcp；仅传入 original/steps。标准答案在全部预测后解析评分。默认数据是已有五条开发样例，并非新建独立测试集；可通过参数指定自己冻结的数据。每轮保存原始文件快照、SHA256、代码哈希、模型配置、未评分输出及评分结果。没有重试挑选结果。

输出目录 `evaluation/frozen_comparison/`：`results.json` 为逐题预期、实际、正确性、耗时和失败原因；`summary.json` 为指标和增退题目列表；`manifest.json` 为复现信息。再次运行会覆盖目录中同名文件，可用 `--out` 指定其他目录。

首错准确率分母为全部题；错因准确率与补救覆盖率分母为标注了错因的题；补救验算通过率分母为返回的补救题数。待确认与失败不从准确率分母剔除，运行失败记错并单列。MCP相对规则/固定Workflow的多判对与退步，以首错和标签同时正确为标准。实际有符号求解通过不代表题目教学针对性已验证。

## 五题 MCP 开发评测

输入存于 `examples/dev_eval_inputs.json`，评分标准单独存于 `examples/dev_eval_gold.json`。`evaluate_dev_mcp.py` 只把 original/steps 传给现有 `main.run(..., mode='mcp')`，所有预测完成后才读取标准进行评分；不重试挑选结果。

```powershell
# 先在本机配置 OPENAI_API_KEY；不要把密钥保存到项目或发到聊天。
$env:DIAGNOSIS_MODEL = 'qwen4-max'
$env:OPENAI_BASE_URL = 'https://cn-beijing.maas.qianwenaiapi.com/compatible-mode/v1'
$env:PYTHONIOENCODING = 'utf-8'
.\.venv\Scripts\python.exe -B evaluate_dev_mcp.py
```

结果写入 `evaluation/dev_mcp/results.json`，汇总为 `summary.json`，未评分预测为 `predictions.json`，日志为 `run.log`。再次运行会覆盖这些文件。输出保留完整模型请求和 MCP 轨迹。首错准确率分母为5，错因准确率分母为4条有标签错题；另用 SymPy 重新求解、代回并检查参考步骤和答案。全对没有补救题属于预期行为。此评测是开发检查，不是ProcessBench成绩或泛化准确率。

## ProcessBench 范围检查与评测

```powershell
$env:PYTHONIOENCODING = 'utf-8'
.\.venv\Scripts\python.exe -B evaluate_processbench.py --data 'D:\Desktop\数据-基础\数据\processbench\gsm8k.jsonl'
.\.venv\Scripts\python.exe -B -m unittest test_processbench -v
```

当前转换器只支持完整方程序列：题面直接给出独立基准方程，每个原始步骤可完整转换为同一 x 的方程。它不具备文字应用题建模能力，不把学生第一条方程当正确基准，不删去算术或文字步骤。仅做乘号、数学分隔符等语法转换。该保守范围比“数学上可用一元方程求解”更窄。

本地400条gsm8k记录、375个题面组，当前适配器接受0条、跳过400条：全部缺少可直接解析的题面基准方程，且包含无法完整转为方程的原始步骤。覆盖率0%，准确率不可计算，Agent实际调用0次；不能把范围检查当作Agent能力得分。没有可用样本，因此未执行5条试跑和后续批量预测。

`evaluation/processbench/screening.json` 保存逐条原文、跳过原因和未建立的映射（null），`groups.json` 将完全相同题面的不同解答归组，`summary.json` 保存统计和数据哈希；`pilot.json`、`results.json` 此次为空。筛选函数只接收 problem、steps；只有评分函数读取 label。Agent第0步是基准，第1步起是学生步骤，首错通过映射转回ProcessBench steps下标；未发现错误映射为-1。映射测试是合成契约测试，不是基准样本成绩。

## 随模板自动生成补救步骤

换题只修改 `remediation.py` 顶部 `TEMPLATES` 中对应标签的 `problem`。无需手写答案或加减提示。M17 用 SymPy 展开括号并验证解集不变，已移除答案必须为6的运行时检查。M18 支持 ax+b=c（a非零），从左侧读取带符号的常数 b：b>0 两边减b，b<0 两边加其绝对值，b=0 无需移项。除了解集等价，还检查化简后左侧常数为0。

运行 `.\.venv\Scripts\python.exe demo_remediation.py` 可验证 `3*(x+2)=12`、`4*x-7=23`、`4*x+7=23` 三题，报告保存在 `logs/remediation_templates.json`。演示只临时更换内存模板，不改默认题库。所有答案通过唯一实数解和代回验证。

## M18 补救练习更新

M18 现在有对应练习，不再返回 null（下文先前演示中的“暂无对应变式题”为历史运行记录）。`remediation.py` 的 `TEMPLATES` 字典将 M17 映射到 `3*(x-2)=12`，M18 映射到 `4*x+7=23`。

M18 要求先写出两边同时减7的方程，再求 x。程序生成参考步骤 `4*x+7-7=23-7 → 4*x=16 → x=4`，其中答案由 SymPy 求解得出，并代回原练习题。每个中间方程也会比较解集，验证等价。`worked_steps` 是参考答案步骤，目前不读取学生对补救题的新作答。未知标签仍返回 null。

## 本地 MCP 模式

新增 `mcp` 模式，保留 `rule`、`model` 和直接函数调用的 `tools` 模式。MCP 使用官方 Python SDK 1.30.0（v1 API），stdio 传输，无需开端口或手工启动服务器。客户端使用当前虚拟环境解释器启动服务器子进程，会话结束自动关闭；每次检索建立一个短会话，超时30秒。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONIOENCODING = 'utf-8'
# 不需要模型密钥：独立列工具，并检索“移项符号错误”
.\.venv\Scripts\python.exe misconception_client.py
# 在已有模型环境变量配置下运行 Agent
.\.venv\Scripts\python.exe main.py examples/mcp_transposition.json --diagnosis mcp
# 同题直接调用版对照
.\.venv\Scripts\python.exe main.py examples/mcp_transposition.json --diagnosis tools
.\.venv\Scripts\python.exe -m unittest -v
```

- `misconception_server.py`：`@server.tool()` 注册唯一工具，函数内部调用原有 `tool_diagnosis.search_misconceptions()`，没有复制检索规则。
- `misconception_client.py`：`initialize()` → `list_tools()` → `call_tool()`，检查工具列表和返回状态。`search_via_mcp()` 为同步 Agent 提供调用边界。
- `tool_diagnosis.py`：`backend='mcp'` 分支将模型 query 传给 `search_via_mcp()`；返回条目仍通过原有 `role=tool` 消息交回模型。每题2次调用上限、最终输出校验和补救流程保持不变。
- `examples/mcp_transposition.json`：`3*x+5=14 → 3*x=14+5`；现有解析器要求显式乘号。
- `test_mcp.py`：验证真实 MCP 结果与本地函数一致，以及全对不连接 MCP。

2026-11-18 实测：独立客户端仅列出 search_misconceptions，以“移项符号错误”检索返回 M18。Qwen4-Max 在 Agent 演示中主动请求 query=“移项不变号”，通过真实 MCP 返回 M18，再输出移项未变号的证据。首错为1，解集从 {3} 变为 {19/3}；暂无对应变式题。独立报告为 `logs/mcp_standalone.json`，Agent 完整输出为 `logs/mcp_agent.json`，日志为 `logs/mcp_transposition.mcp.log`。模型也可能直接诊断，请以当次记录为准。

## 最小工具调用模式

现有 `rule`（规则）和 `model`（固定模型 Workflow）保留，新增 `tools` 模式。三种模式均先由 Python/SymPy 定位首错，全对立即结束诊断，不调用模型。

在上文使用过的模型环境变量配置完成后运行：

```powershell
.\.venv\Scripts\python.exe main.py examples/transposition_error.json --diagnosis tools
.\.venv\Scripts\python.exe demo_tools.py
.\.venv\Scripts\python.exe -m unittest -v
```

`tool_diagnosis.py` 的 `diagnose_tools()` 先发送首错前后方程与唯一工具说明，不直接附带候选库。`tool_choice=auto` 让模型选择检索或直接诊断。`search_misconceptions(query)` 从原有 `model_diagnosis.CANDIDATES` 按标签或中文双字片段匹配，返回原条目；没有匹配则返回空数组。

关键流程：读取响应 `message.tool_calls` → 检查工具白名单和参数 → 执行 `search_misconceptions()` → 将结果作为 `role=tool` 消息追加，以 `tool_call_id` 匹配请求 → 再调用模型。消息格式参考[阿里云 Function Calling 文档](https://www.alibabacloud.com/help/en/model-studio/qwen-function-calling)。

每题最多执行2次工具请求，非法请求也占预算，同一轮多个请求分别计数。超额请求返回错误，不执行函数；预算耗尽后 `tool_choice=none`。最多3轮模型请求；仍未给出最终答案时返回待确认。最终诊断复用 `validate_response()`，补救题及 SymPy 验证完全复用原实现。自然语言证据仍不能由结构校验保证正确。

`demo_tools.py` 演示移项错误、漏乘、全对；完整轨迹位于 `logs/tools_demo.json`，可读日志位于 `logs/tools_demo.log`。每轮 `request` 保存实际发送的消息及工具定义，`response` 保存模型最终内容及调用请求（不记录推理过程），`tool_calls` 保存参数、是否执行及结果。

2026-11-18 使用 qwen4-max 真实演示：移项错误主动检索“移项不变号”，返回 M18；漏乘主动检索“去括号 漏乘 分配律”，返回 M17。两题各执行1次检索、2次模型请求；全对为0次。M17 的练习 x=6 验证通过，M18 暂无对应变式题。以后运行时模型也可能直接诊断，应以实际轨迹为准。

`test_tools.py` 用模拟响应覆盖直接诊断、工具往返、批量请求上限、非法工具/参数、持续调用停止以及全对跳过；这些测试不充当真实模型演示。

这是一个终端原型：Python + SymPy，固定执行“验算 → 可切换诊断 → 补救验证”。默认规则模式；model 模式只将首错相邻两行交给模型。

## Windows / PyCharm 运行

在 PyCharm 打开本项目，底部 Terminal 选择 PowerShell，确认当前目录为项目目录。安装 Python 3.11 或更新版本（MCP客户端使用 asyncio.timeout）后执行：

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONIOENCODING = 'utf-8'
.\.venv\Scripts\python.exe main.py examples/distribution_error.json
.\.venv\Scripts\python.exe main.py examples/error_step2.json
.\.venv\Scripts\python.exe main.py examples/all_correct.json
```

直接调用虚拟环境解释器，不需要激活脚本。如果没有 `py`，用已安装的 `python` 替换第一行的 `py`。PyCharm 的项目解释器也可设置为 `.venv\Scripts\python.exe`。

## 输入与输出

JSON 包含 `original`（第0步）和 `steps`（学生步骤数组）。乘法必须写 `*`，仅支持变量 `x`、数字、小数、括号和四则运算，除数必须为非零常数。不支持幂、函数、多元方程和不等式；非线性表达式会被拒绝。小数转为精确有理数，例如 3.5 → 7/2。

输出 JSON：`first_error_step` 为首错步，正确时为 null；`label` 为 M17、待确认或 null；`explanation` 为解释；`exercise` 包含变式题、答案及验证；`verification` 包含每步解集与相邻比较。输入不合法时输出说明并以退出码2结束。

日志写入 `logs/<输入文件名>.<模式>.log`，使用 UTF-8，同名示例再次运行会覆盖日志。日志记录每步解集、相邻比较、首错诊断和补救验证。

## 关键代码与文件

- `equation.py`：AST 白名单解析算术表达式，不执行用户代码。`solveset(..., domain=S.Reals)` 求实数解集；比较解集可以判断两个步骤是否等价。包含 x 的恒等式和矛盾式也可处理，分别返回 Reals 和 EmptySet。
- `diagnosis.py`：识别 `k*(a+b)` 变为 `k*a+b` 的有限模式，要求另一侧保持等价。它是教学示例规则，不是完整错因分类器；没有命中时返回待确认。
- `remediation.py`：M17 选择 `3*(x-2)=12`，检查唯一实数解、答案为6，并把6代回等式。检查失败则拒绝输出题目。
- `main.py`：负责读取输入、组织固定流程、输出 JSON 和日志。`first` 初始为 None，循环中仅第一次发现解集不同才赋值，因此没有写死首错步。
- `examples/distribution_error.json`：第1步漏乘。
- `examples/error_step2.json`：先正确减去1，再在第2步漏乘。
- `examples/all_correct.json`：每步正确。
- `requirements.txt`：固定 SymPy 版本。
- `.gitignore`：排除虚拟环境和 Python 缓存。

## 扩展边界

模型诊断在 `model_diagnosis.py`，规则诊断仍在 `diagnosis.py`；SymPy 验算仍独立负责数学判断。MCP 可包装这些函数作为工具，Skill 可描述调用流程；当前不实现这些集成。出题可以替换候选来源，但仍须通过符号验证。

## 切换模型诊断

### 已实测的 Qwen4-Max 配置

在本机设置 `OPENAI_API_KEY` 后，在同一个 PowerShell 终端执行：

```powershell
$env:OPENAI_BASE_URL = 'https://cn-beijing.maas.qianwenaiapi.com/compatible-mode/v1'
$env:DIAGNOSIS_MODEL = 'qwen4-max'
$env:PYTHONIOENCODING = 'utf-8'
.\.venv\Scripts\python.exe compare.py
```

本项目读取 `OPENAI_API_KEY`；如果你已设置示例中的 `DASHSCOPE_API_KEY`，可执行 `$env:OPENAI_API_KEY = $env:DASHSCOPE_API_KEY`。密钥不存入项目文件。

2026-11-18 已实际调用该接口：两个漏乘样例返回 M17，移项错误返回 M18，全部正确样例跳过模型。M17 的练习答案 x=6 验证通过，M18 显示暂无对应变式题。完整请求和原始模型输出保存在 `logs/comparison.json`。这是小规模开发样例验证，不代表一般准确率。

本次成功使用非流式 JSON 请求；没有开启示例中的 `enable_thinking`，也不读取或展示推理过程，只保留最终诊断证据。

模型适配器使用 Python 标准库调用支持 Chat Completions 和 JSON mode 的服务，无新增依赖。接口格式参考 [官方 JSON mode 文档](https://developers.openai.com/api/docs/guides/structured-outputs)。先在本机环境中配置 `OPENAI_API_KEY`；不要把真实密钥写进代码、样例或提交到仓库。

```powershell
# 在当前终端设置供应商提供的模型名和 API 根地址（含 /v1，如供应商要求）
$env:DIAGNOSIS_MODEL = '替换为你的模型名'
$env:OPENAI_BASE_URL = 'https://api.openai.com/v1'
.\.venv\Scripts\python.exe main.py examples/distribution_error_step2.json --diagnosis rule
.\.venv\Scripts\python.exe main.py examples/distribution_error_step2.json --diagnosis model
.\.venv\Scripts\python.exe compare.py
.\.venv\Scripts\python.exe -m unittest -v
```

`OPENAI_BASE_URL` 默认 OpenAI 地址；其他供应商须支持 `/chat/completions` 和 `response_format: json_object`。密钥和模型名缺失时不会发出请求，也不会自动退回规则结果。请求超时为45秒。

候选 M17=分配律漏乘，M18=移项符号错误（M18 为本项目自定义标签）。模型输出标签、一句证据、证据是否充分以及引用的两行方程。代码检查标签白名单、证据非空、充分性标记和方程引用；不通过则返回待确认。这些检查是结构与引用校验，不能证明自然语言证据数学正确，模型仍可能误判。

输出 `model_call.messages` 是完整提示词；未配置时仅为准备发送的内容，不能称为模型已收到。`attempted` 标记是否尝试 HTTP 调用，`response_received` 标记是否收到响应，`raw_response` 保存原始模型文本。全对输入状态为 `skipped_no_error`，不会进入模型适配器。日志不记录密钥。

`exercise_status` 为“已验证”“无需补救”或“暂无对应变式题”；M18 当前没有对应出题器。规则模式保持原来的 M17 规则，因此移项错误会返回待确认。

`compare.py` 用相同四条开发样例比较两种模式，完整报告在 `logs/comparison.json`，日志在 `logs/comparison.log`。缺配置的模型结果不是模型能力评估。`test_workflow.py` 中 mock 仅用于接口测试，绝不作为真实模型结果。

本原型仅判断每一步是否保持解集，不评判解答是否已经完成；没有学生步骤也会报告未发现错误。先检查全部输入是否合法，再进行诊断。输入限于本地、小规模教学示例。
