# triage 保姆级搭建教程

> 这份教程假设你：**没装过 Python、没用过命令行、没上过 GitHub**。
> 每一步都给了「敲什么」「应该看到什么」「看到的不一样怎么办」。
>
> 全程 10 天，每天 1~3 小时。**不要跳步**，每一步的验收标准没达到就别往下走。

---

## 开始之前：这份教程的正确用法

**每天只做一天的内容。** 做不完就停，第二天接着做。原因：
一旦你一天里连做三步都失败，你会怀疑人生并放弃。这是绝大多数人死在第一周的真实原因。

**每条命令后面都有一个「应该看到」。** 对不上就别往下走，先去附录 A 查。

**遇到红色报错不要慌。** 附录 A 里 90% 的报错都有对应解法。还查不到，就把完整报错贴给 AI 问——注意要贴**完整**的，不要只贴最后一行。

---

# Day 0 · 装环境（30 分钟）

## 你要装两样东西

| 东西 | 是什么 | 为什么必须装 |
|---|---|---|
| **Python** | 编程语言运行环境 | 项目是用它写的 |
| **uv** | Python 的包管理工具 | 比 pip 快 10 倍，且能锁版本 |

## 0.1 先确认你到底有没有 Python

打开 **PowerShell**（开始菜单搜 `powershell`，不是 cmd），敲：

```powershell
python --version
```

**应该看到：** 类似 `Python 3.12.14` 的一行字。

**如果你看到的是：**
```
Python was not found; run without arguments to install from the Microsoft Store...
```
→ 说明你只有微软商店的占位符，**没真装**。继续往下走 0.2。

**如果你看到的是一个微软商店窗口弹出来** → 同上，关掉窗口。

## 0.2 装 Python

在 PowerShell 里敲：

```powershell
winget install -e --id Python.Python.3.12
```

**应该看到：** 一堆进度条，最后是 `Successfully installed`。

**关掉 PowerShell，重新打开一个。** 这一步不能省——环境变量要重新加载。

再敲一次：

```powershell
python --version
```

**应该看到：** `Python 3.12.x`。

> ⚠️ 如果 `winget` 命令本身不存在，说明你的 Windows 太老。
> 去 https://www.python.org/downloads/ 下载安装包，**安装时务必勾选
> `Add python.exe to PATH`**（这个勾选框在安装界面最底下，很多人漏掉）。

## 0.3 装 uv

```powershell
winget install -e --id astral-sh.uv
```

关掉 PowerShell，重新打开，验证：

```powershell
uv --version
```

**应该看到：** `uv 0.x.x`

## 0.4 ✅ Day 0 验收

```powershell
python --version
uv --version
git --version
```

三条都有版本号输出 → **Day 0 完成**。

> 你已经有的东西：`git version 2.54.0`（我之前查过你机器上有）。

---

# Day 1 · 建仓库，跑通空管道（1 小时）

这一天最重要。你要在**不花一分钱、不需要任何 API key** 的情况下，
看到整个系统跑起来。

## 1.1 进到项目目录

```powershell
cd C:\Users\19529\Documents\deepseek-harness\default-workspace\triage
```

我已经把项目建好了。先看看里面有什么：

```powershell
Get-ChildItem -Recurse -File | Select-Object -ExpandProperty FullName
```

**应该看到**这些文件（一共 15 个左右）：

```
triage\pyproject.toml
triage\README.md
triage\.gitignore
triage\.env.example
triage\triage\__init__.py
triage\triage\cli.py
triage\triage\core\types.py
triage\triage\core\adapter.py
triage\triage\core\recorder.py
triage\triage\core\router.py
triage\triage\core\runner.py
triage\triage\adapters\mock.py
triage\triage\adapters\doubao.py
triage\triage\adapters\gemini.py
triage\triage\adapters\claude_code.py
triage\triage\adapters\codex.py
triage\tests\test_router.py
```

## 1.2 建虚拟环境

```powershell
uv venv
```

**应该看到：** `Using CPython 3.12.x` + `Creating virtual environment at: .venv`

**虚拟环境是什么？** 你在自己电脑里划出一块独立的空间，专门放这个项目的依赖包。
好处：装坏了删掉 `.venv` 文件夹重来就行，不会污染系统。

## 1.3 把项目装进这个环境

```powershell
uv pip install -e .
```

**应该看到：** 最后一行 `Installed 1 package` 或 `Successfully installed triage-0.1.0`。

> `-e` 意思是「可编辑安装」——你改了源码，不用重装就生效。开发时必用。

## 1.4 激活虚拟环境（★ 最容易漏的一步）

`uv pip install` 把 `triage` 命令装进了 `.venv\Scripts\` 里面，
但你的终端默认站在**门外**，所以敲 `triage` 会报：

```
triage : 无法将"triage"项识别为 cmdlet、函数、脚本文件或可运行程序的名称。
```

**这不是装错了，是没进门。** 敲：

```powershell
.\.venv\Scripts\Activate.ps1
```

**应该看到**命令行前面多出 `(.venv)`：

```
(.venv) PS C:\Users\19529\Documents\deepseek-harness\default-workspace\triage>
```

> ⚠️ 如果报「在此系统上禁止运行脚本」，先敲这条（只影响当前窗口）：
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`，再激活一次。

**不想激活也可以**，三种等价写法任选：

| 写法 | 何时用 |
|---|---|
| `.\.venv\Scripts\triage.exe doctor` | **首选**，最稳，不联网 |
| `uv run --no-sync triage doctor` | 备选，`--no-sync` 必须带 |
| `.\.venv\Scripts\python.exe -m triage.cli doctor` | 要看完整报错栈时 |

> ⚠️ **不要用裸的 `uv run triage ...`。** 它会先把 `.venv` 同步成
> `pyproject.toml` 里声明的样子，**把你手动 `uv pip install` 的包删掉**。
> 装包用 `uv pip install xxx`，跑命令用 `.\.venv\Scripts\triage.exe`，两者互不干扰。

> 每次新开 PowerShell 窗口都要重新激活（或改用 `uv run`）。
> 这是设计，不是 bug——防止你在 A 项目里却以为自己在 B 项目。

## 1.5 跑第一个命令

```powershell
triage doctor
```

**应该看到：**

```
后端            可用      单次成本        说明
------------------------------------------------------------------------------
mock          ✔       $0.000      内置假后端，永远可用
doubao        ✘       $0.004      缺环境变量 ARK_API_KEY
gemini        ✘       $0.010      缺环境变量 GEMINI_API_KEY
claude-code   ✘       $0.050      找不到 claude 命令（没装或不在 PATH 上）
codex         ✘       $0.020      找不到 codex 命令（没装或不在 PATH 上）

提示：✘ 是正常的，说明还没配。只要有一个 ✔ 就能跑。
```

**✘ 是正常现象，不是错误。** 它只是告诉你「这个后端还没配」。
你现在只需要一个 ✔。

## 1.6 跑通第一件事

```powershell
triage run "帮我总结这篇论文的方法部分" --tag mock
```

**应该看到：**

```
任务   t-20261202-97ebb1aa
类型   mock
后端   mock
结果   成功
耗时   0 ms
成本   $0.0000
记录   runs\r-20261202-3b90b133
------------------------------------------------------------
[mock] 我收到了一个任务。
  task_id : t-20261202-97ebb1aa
  intent  : 帮我总结这篇论文的方法部分
  budget  : $0.50
这是假后端，用来验证管道。接上真后端后它会自动被换掉。
```

## 1.7 看看它记下了什么

```powershell
Get-Content runs\index.jsonl
```

**应该看到：** 一行 JSON。这就是「可追溯」的最小形态——
每一件活都有一行记录，将来你要写论文、做对比，全部从这一行开始。

```powershell
Get-ChildItem runs -Recurse | Select-Object FullName
```

**应该看到** `runs\r-20261202-xxxx\` 这个目录，里面有 `record.json` 和 `traces\`。

## 1.8 跑测试

```powershell
python tests\test_router.py
```

**应该看到：**

```
ok  test_classify_by_tag
ok  test_dispatch_falls_back_when_unavailable
ok  test_dispatch_records_and_succeeds
ok  test_every_kind_has_a_route
ok  test_explicit_kind_wins

5 个测试全部通过
```

## 1.9 ✅ Day 1 验收

- [ ] `triage doctor` 能跑，mock 是 ✔
- [ ] 命令行前面有 `(.venv)`（或你用的是 `uv run triage`）
- [ ] `triage run "..." --tag mock` 返回成功
- [ ] `runs\index.jsonl` 里有一行记录
- [ ] `python tests\test_router.py` 5 个全过

四条全打勾才能进 Day 2。

---

# Day 2 · 读懂代码（2 小时）

**不要跳过这一天。** 面试官会问你「这个项目你自己写的吗」，答不上来比没有项目更糟。

## 2.1 先看最外层的 `pyproject.toml`

```powershell
Get-Content pyproject.toml
```

你只需要理解三件事：

| 部分 | 作用 |
|---|---|
| `dependencies = []` | 项目**零依赖**。核心逻辑只用标准库 |
| `[optional-dependencies] llm = [...]` | 接真模型时才装 `openai` |
| `[project.scripts]` | 把 `triage` 这个词变成一个命令 |

> **为什么零依赖？** 这不是洁癖，是设计。依赖越少，别人 clone 下来越容易跑通，
> 而「能跑通」是别人给你的项目打星的第一个理由。

## 2.2 看数据结构 `triage/core/types.py`

这个文件定义了三个东西，是整个项目的骨架：

```
Task      —— 你要做的事（描述）
Handoff   —— 派活单（跨 agent 传递的东西）
RunResult —— 后端交回来的结果
```

**重点看 `Handoff`。** 注意它的字段：

```python
intent: str                      # 一句话：要它干什么
artifacts: list[str]             # 文件路径，不是文件内容
constraints: list[str]           # "别改 tests/"
done_when: list[str]             # 可判定的完成条件
```

**为什么不让 agent 之间直接传自然语言？**
因为「帮我把上面那个改改」这种话，接手的 agent 只能靠猜。
一旦猜错，你要花三倍时间排查。**这是多 agent 系统最常见的死法。**

## 2.3 看插座标准 `triage/core/adapter.py`

```python
class AgentAdapter(Protocol):
    name: str
    capabilities: frozenset[str]
    unit_cost_usd: float
    def available(self) -> tuple[bool, str]: ...
    def run(self, handoff, timeout_s) -> RunResult: ...
```

**三样属性 + 两个方法 = 一个后端。**

这就是为什么「加 Gemini 只要半天」——
Gemini 和豆包的代码有 80% 是一样的，因为插座是统一的。

## 2.4 看调度 `triage/core/runner.py`

`dispatch()` 这个函数，你按这五步读：

```
1. 拿到候选链（哪些后端可以试）
2. 逐个检查：存在吗？可用吗？钱够吗？
3. 派活，记时间
4. 跑，成功就返回
5. 失败就换下一个，全都失败就记一条失败
```

**这就是全部。没有魔法。**

## 2.5 三道自测题（先自己答，再看下面）

**第 1 题：加一个本地 Ollama 后端，要改几个文件？**

三个，缺一不可：

| 步骤 | 改哪里 | 不做的后果 |
|---|---|---|
| 1 新建 | `triage/adapters/ollama.py` | 后端根本不存在 |
| 2 注册 | `triage/cli.py` 的 `build_registry()` | 系统不认识它 |
| 3 排进候选链 | `triage/core/router.py` 的 `ROUTES` | 注册了也不会被调用 |

> 第 3 步最容易忘。**注册 ≠ 会被用**，这两件事是分开的。

**第 2 题：为什么 `Handoff` 存路径不存内容？**

因为内容会过期。下一个 agent 接手时文件可能已变，塞进去的是旧版本。
传路径 = 让它自己读最新的。

**第 3 题：豆包和 Gemini 都没配 key，`--kind bulk_zh` 会怎样？**

候选链 `["doubao","gemini"]` → 两个 `available()` 都返回 False → 都跳过 →
链走完一个没成 → 记一条 `"ok": false`，`attempts` 里两条 `skipped`。

**关键：不抛异常，干净地失败并记录。** 所以一次派 50 个任务时，
某个后端挂掉不会让整批停掉。

## 2.6 ✅ Day 2 验收

合上电脑，用嘴讲一遍：

> 「`Task` 是任务，`Handoff` 是派活单，`RunResult` 是结果。
> 每个后端实现 `available()` 和 `run()` 就能插进来。
> `dispatch()` 按候选链依次试，失败就降级，全程记进 `runs/`。」

讲得出来 → Day 2 完成。

---

# Day 3 · 接豆包（1 小时）

## 3.1 拿 API Key

1. 打开 https://console.volcengine.com/ark
2. 注册 / 登录（要实名）
3. 左侧找「API Key 管理」→ 创建
4. 复制那串 key（形如 `xxxxxxxx-xxxx-...`）

5. **还要创建一个「接入点」**：左侧「在线推理」→「创建推理接入点」→ 选一个豆包模型
   → 创建后会得到一个 ID，形如 `ep-20261202abc-xxxxx`

> ⚠️ 这一步最容易卡住。很多人拿到 API Key 就去跑，结果报
> `InvalidEndpointOrModel`。因为方舟的 `model` 参数填的是**接入点 ID**，不是模型名。

## 3.2 装 openai 库

```powershell
uv pip install -e ".[llm]"
```

**应该看到：** `Installed ... openai-1.x.x`

## 3.3 配密钥

```powershell
Copy-Item .env.example .env
notepad .env
```

把 `.env` 改成（把 `ep-...` 换成你自己的接入点 ID）：

```
ARK_API_KEY=你复制的那串key
ARK_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
DOUBAO_MODEL=ep-20261202abc-xxxxx
```

保存关闭。**注意：`.env` 已经在 `.gitignore` 里，不会被传上 GitHub。**

## 3.4 验证

```powershell
triage doctor
```

**应该看到** doubao 那一行变成：

```
doubao        ✔       $0.004      ok
```

## 3.5 跑一次真的

```powershell
triage run "用一句话解释什么是 Transformer" --kind bulk_zh
```

**应该看到**类似：

```
任务   t-20261202-...
类型   bulk_zh
后端   doubao
结果   成功
耗时   3200 ms
成本   $0.0000
记录   runs\r-20261202-...
------------------------------------------------------------
Transformer 是一种基于自注意力机制的神经网络架构...
```

🎉 **你第一次用自己写的程序调通了真实大模型。**

## 3.6 ✅ Day 3 验收

- [ ] `doctor` 里 doubao 是 ✔
- [ ] `triage run ... --kind bulk_zh` 后端显示 `doubao`
- [ ] `runs\index.jsonl` 最新一行里 `"agent":"doubao"`

**出错怎么办：**
- `InvalidEndpointOrModel` → `DOUBAO_MODEL` 填了模型名，应填 `ep-` 开头的接入点 ID
- `AuthenticationError` → key 错了，或者 `.env` 没生效（确认你在项目根目录跑的）
- 一直转圈 → 网络问题，方舟在国内，一般不会有

---

# Day 4 · 接 Gemini（40 分钟）

**这一天你会真正体会到抽象层的价值。** 你会发现——几乎不用写代码。

## 4.1 拿 Key

打开 https://aistudio.google.com/apikey → Create API key → 复制。

## 4.2 只改一个文件的三行

`notepad .env`，加两行：

```
GEMINI_API_KEY=你的key
GEMINI_MODEL=gemini-3.5-flash-lite
```

**就这样。** 不用改任何 Python 代码。

## 4.3 验证

```powershell
triage doctor
```

gemini 变成 ✔。

```powershell
triage run "这篇PDF讲了什么" --file paper.pdf
```

后端应该显示 `gemini`——因为 router 看到 `.pdf` 就归到 `multimodal_long`，
而这一类的候选链是 `gemini > doubao`。

## 4.4 ⚠️ 如果报 404「模型不再对公众开放」

**这个坑一定会遇到，不是你的错。**

谷歌会定期下架旧型号，对新用户直接返回 404：

```
This model models/gemini-2.5-flash is no longer available to new users.
```

**解法：先问谷歌有哪些模型可用，别猜。** 跑这一条：

```powershell
.\.venv\Scripts\python.exe -c "import json,os,urllib.request;from pathlib import Path;from triage.cli import _load_dotenv;_load_dotenv(Path('.env'));k=os.environ['GEMINI_API_KEY'];d=json.load(urllib.request.urlopen('https://generativelanguage.googleapis.com/v1beta/models?key='+k));[print(m['name']) for m in d['models'] if 'generateContent' in m.get('supportedGenerationMethods',[])]"
```

会列出几十个名字。挑一个形如 `models/gemini-x.y-flash-lite` 的，
**去掉 `models/` 前缀**，填进 `.env` 的 `GEMINI_MODEL`。

> 截止写这份教程时，`gemini-3.5-flash-lite` 可用。
> 但**不要相信任何写死在文档里的型号**——包括这一行。

**顺便说一句：这和豆包那个 `ep-` ID 是同一类问题。**
所有云厂商的模型名都会变，所以你的项目要能把型号放在**配置里**而不是代码里。
这就是 `.env` 存在的意义。

## 4.5 你现在该意识到什么

**豆包和 Gemini 的适配器代码有 80% 一样。** 因为两者都提供
OpenAI 兼容接口（Gemini 的是 `https://generativelanguage.googleapis.com/v1beta/openai`）。

这就是「抽象成立」的证据。**把这句话记下来，面试要讲。**

## 4.6 ✅ Day 4 验收

- [ ] gemini 在 doctor 里是 ✔
- [ ] 带 `--file xxx.pdf` 时后端自动选了 gemini
- [ ] 你能说清「为什么接 Gemini 不用改代码」

---

# Day 5 · 接 Claude Code / Codex（1~2 小时）

这两个是**命令行工具**，不是 API。接入方式和前两个不一样。

## 5.1 先装它们

```powershell
npm install -g @anthropic-ai/claude-code
```

> 需要 Node.js。没有的话先 `winget install OpenJS.NodeJS.LTS`。

Codex：

```powershell
npm install -g @openai/codex
```

装完分别验证：

```powershell
claude --version
codex --version
```

## 5.2 各自登录一次

```powershell
claude
```

按提示登录，然后输入 `/exit` 退出。

```powershell
codex
```

同样登录一次。

## 5.3 验证接入

```powershell
triage doctor
triage run "列出当前目录有几个 .py 文件" --kind single_file_patch
```

后端应该显示 `codex`（因为 `single_file_patch` 的候选链是 `codex > claude-code > doubao`）。

## 5.4 理解「外包工 vs 函数」——这一天最重要的认知

跑一下这个：

```powershell
Measure-Command { claude -p "说一个字" --output-format json }
```

看 `TotalSeconds`。你会发现**即使只让它说一个字，也要 3~8 秒**。

**所以：**

| ❌ 错误用法 | ✅ 正确用法 |
|---|---|
| 让它「读一下这个文件」 | 让它「重构整个 src/ 模块」 |
| 一次任务调它 20 次 | 一次任务调它 1~2 次 |
| 当作 tool 挂在对话里 | 当作「派一整块活的外包工」 |

**这是多 agent 系统最值钱的一条经验。** 写进 README 的「设计取舍」里。

## 5.5 ✅ Day 5 验收

- [ ] `claude --version` 和 `codex --version` 都有输出
- [ ] `doctor` 里两个都是 ✔
- [ ] 你能解释「为什么 CLI agent 不适合做细粒度工具调用」

---

# Day 6 · 改一次路由表（2 小时）

**这一天你要动手改代码。** 不改一次，你永远不算"会"。

## 6.1 看现在的路由

```powershell
triage kinds
```

## 6.2 任务：加一个「翻译」类型

打开 `triage/core/router.py`：

```powershell
notepad triage\core\router.py
```

**改动 1**：在 `ROUTES` 里加一行

```python
"translate":         ["doubao", "gemini"],
```

**改动 2**：在 `classify()` 里加判断（放在 `# 第 2 层：规则` 下面）

```python
    if "translate" in tags:
        return "translate"
```

保存。

## 6.3 验证

```powershell
triage kinds
```

应该多出一行 `translate -> doubao > gemini`。

```powershell
triage run "把这段翻译成英文：今天天气不错" --tag translate
```

后端应该是 `doubao`。

## 6.4 再改一次：让它故意降级

把 `ROUTES["translate"]` 改成：

```python
"translate":         ["claude-code", "doubao"],
```

再跑一次同样的命令。观察 `attempts` 字段：

```powershell
triage run "翻译：你好" --tag translate --json
```

你会看到它先试 `claude-code`（成功但慢且贵），**没有降级**——因为成功了。

现在把 claude 从 PATH 里去掉是做不到的，所以我们换个验证方式：
把 `unit_cost_usd` 改大，或者把 `--budget` 设成 0.01：

```powershell
triage run "翻译：你好" --tag translate --budget 0.01 --json
```

看一眼 `attempts` 里出现了什么。**这就是降级链在起作用。**

## 6.5 ✅ Day 6 验收

- [ ] `triage kinds` 里有 `translate`
- [ ] 用 `--budget 0.01` 能看到 `attempts` 里有「预算不足，跳过」
- [ ] 你能解释「降级链」和「预算熔断」的区别

---

# Day 7 · 建你自己的评测集（半天）

**这一天决定你的项目能不能上简历。**

## 7.1 什么是评测集

就是 20~40 条**你真实会做的任务**，每条都附一个「怎么算做好了」的判据。

不是 benchmark，是你自己的工作样本。**这才是别人没有的东西。**

## 7.2 建文件

```powershell
New-Item evals\tasks\mine.jsonl -ItemType File
notepad evals\tasks\mine.jsonl
```

每行一个任务，格式：

```json
{"id":"m-001","prompt":"把这段摘要压缩到 100 字以内","kind":"bulk_zh","tags":["zh"],"rubric":"字数≤100且保留主要结论"}
{"id":"m-002","prompt":"重构 triage/core/router.py，把 ROUTES 抽成配置文件","kind":"single_file_patch","tags":["edit"],"rubric":"测试全过且无硬编码"}
```

**写 20 条就够了。** 挑你真实做过的：读论文、写周报、改脚本、整理数据。

## 7.3 ✅ Day 7 验收

- [ ] `mine.jsonl` 里有 ≥20 行
- [ ] 每行都有 `rubric`（判据）
- [ ] 至少覆盖 3 种 `kind`

---

# Day 8 · 出第一张表（半天）

## 8.1 跑两种策略

```powershell
# 策略 A：全部走便宜的
triage run "..." --to doubao --policy all_cheap --json >> runs\exp_a.jsonl

# 策略 B：全部走强的
triage run "..." --to claude-code --policy all_strong --json >> runs\exp_b.jsonl
```

**每条评测任务都跑一遍**（写个 for 循环，或者手动跑 20 次——手动也行，20 次不累）。

## 8.2 汇总

```powershell
python -c "import json,statistics as s; rows=[json.loads(l) for l in open('runs/index.jsonl',encoding='utf-8')]; g={}; [g.setdefault(r['policy'],[]).append(r) for r in rows]; [print(k, 'n=',len(v), 'cost=%.4f'%sum(x['cost_usd'] for x in v), 'avg_ms=%d'%s.mean([x['latency_ms'] for x in v])) for k,v in g.items()]"
```

**应该看到**类似：

```
all_cheap n= 20 cost=0.0000 avg_ms=3200
all_strong n= 20 cost=1.0400 avg_ms=18400
```

## 8.3 这就是你简历上的数字

**「20 条真实任务，成本降低 X%，延迟降低 Y%」**——只要你还能证明质量没掉，
这就是一个能写进简历、能在面试讲 3 分钟的结论。

质量怎么证明？Day 7 的 `rubric` 派上用场：人工打分，或者用另一个模型当裁判（要说明）。

## 8.4 ✅ Day 8 验收

- [ ] 两张表都跑完了
- [ ] 你能报出「成本降了多少、延迟降了多少」
- [ ] 你知道质量怎么衡量（哪怕还没测）

---

# Day 9~10 · 上架 GitHub（1 天）

## 9.1 初始化仓库

```powershell
git init
git add .
git status
```

**⚠️ 检查 `git status` 的输出里有没有 `.env`。** 有就立刻停下——那里面是密钥。

## 9.2 先扫一遍密钥

```powershell
git diff --cached | Select-String -Pattern "sk-|API_KEY=[A-Za-z0-9]"
```

**应该没有输出。** 有的话说明你哪里硬编码了密钥，先删掉再继续。

## 9.3 分多次提交（不要一次全塞进去）

```powershell
git add pyproject.toml .gitignore .env.example
git commit -m "chore: 项目骨架与依赖声明"

git add triage/core/types.py
git commit -m "feat(core): 定义 Task / Handoff / RunResult 数据结构"

git add triage/core/adapter.py
git commit -m "feat(core): 适配器协议与注册表"

git add triage/core/recorder.py
git commit -m "feat(core): 运行记录器，原始输出落盘前脱敏"

git add triage/core/router.py triage/core/runner.py
git commit -m "feat(core): 规则路由与降级调度"

git add triage/adapters/mock.py
git commit -m "feat(adapters): 内置假后端，便于零配置验证管道"

git add triage/adapters/doubao.py triage/adapters/gemini.py
git commit -m "feat(adapters): 豆包与 Gemini（OpenAI 兼容）"

git add triage/adapters/claude_code.py triage/adapters/codex.py
git commit -m "feat(adapters): Claude Code 与 Codex 命令行后端"

git add triage/cli.py tests/
git commit -m "feat(cli): doctor / run / kinds 三个命令与单元测试"

git add README.md TUTORIAL.md
git commit -m "docs: README 与搭建教程"
```

> **为什么要拆这么多次？** 因为招聘方会点开 commit 历史。
> 一次 `initial commit` 塞进 3000 行，看起来像抄的；
> 十次语义化的提交，看起来像"长出来的"。

## 9.4 建远程仓库并推送

```powershell
gh repo create triage --public --source=. --push
```

没有 `gh` 的话：去 github.com 手动 New repository，然后

```powershell
git remote add origin https://github.com/<你的用户名>/triage.git
git branch -M main
git push -u origin main
```

## 9.5 收尾三件事

1. **加 LICENSE**：GitHub 仓库页面 → Add file → Create new file → 输入 `LICENSE` → 选 MIT 模板
2. **改 README 顶部**：把 `git clone https://github.com/<you>/triage.git` 里的 `<you>` 换成你
3. **加一个 release**：仓库页面右侧 → Releases → Create a new release → tag 填 `v0.1.0`

## 9.6 ✅ Day 9~10 验收

- [ ] 仓库是 public 的
- [ ] `git log --oneline` 有 ≥8 条提交
- [ ] 仓库里搜不到 `ARK_API_KEY=` 后面跟真实值
- [ ] 有 LICENSE

---

# 附录 A · 报错对照表

| 报错 | 原因 | 解法 |
|---|---|---|
| `Python was not found` | 只有商店占位符 | Day 0.2，装完**重开** PowerShell |
| `uv : 无法将"uv"项识别为...` | PATH 没刷新 | 关掉所有 PowerShell 窗口重开 |
| `No module named triage` | 没装进虚拟环境 | `uv pip install -e .` |
| `uv run` 卡很久 / 报 `- openai==x` | uv 在同步环境，会删未声明的包 | 改用 `.\.venv\Scripts\triage.exe`；装包用 `uv pip install` |
| `无法将"triage"项识别为...` | **虚拟环境没激活** | 见 1.4：`.\.venv\Scripts\Activate.ps1` 或直接用 `uv run triage` |
| `禁止运行脚本` (Activate.ps1) | Windows 执行策略 | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| `NotFoundError: 404` + `no longer available` | 模型被厂商下架 | 按 4.4 查在线模型列表，改 `.env` 里的型号 |
| `503 UNAVAILABLE` / `high demand` | 服务端临时繁忙 | 等几分钟重试，或换 `-lite` 型号 |
| `InvalidEndpointOrModel` | 方舟的 model 填错 | 填 `ep-` 开头的接入点 ID，不是模型名 |
| `AuthenticationError` | key 错/`.env` 没读到 | 确认在项目根目录跑，且文件名是 `.env` |
| `找不到 claude 命令` | 没装或 PATH 没刷新 | `npm i -g @anthropic-ai/claude-code`，重开窗口 |
| `JSONDecodeError` | Claude Code 输出格式变了 | 看 `runs/<id>/traces/`，改 `_parse_json_output` |
| 中文乱码 | 控制台编码 | `$env:PYTHONIOENCODING="utf-8"` |
| `PermissionError` 写 runs/ | 目录被占用 | 关掉正在读它的编辑器 |

---

# 附录 B · 命令速查

```powershell
# 环境
uv venv                                  # 建虚拟环境
uv pip install -e ".[llm]"               # 装依赖（含 llm 可选依赖）

# 日常
triage doctor                            # 看后端状态
triage kinds                             # 看路由表
triage run "要做的事" --kind bulk_zh      # 派活
triage run "要做的事" --tag edit          # 用标签路由
triage run "要做的事" --to gemini --json  # 强制指定后端

# 测试
python tests\test_router.py

# Git
git status
git log --oneline
git add . && git commit -m "feat: xxx"
```

---

# 附录 C · 10 天清单

| 天 | 目标 | 完成标志 |
|---|---|---|
| 0 | 装 Python / uv | 三个 `--version` 都有输出 |
| 1 | 跑通空管道 | mock 返回成功，5 个测试全过 |
| 2 | 读懂代码 | 能口述五个文件的职责 |
| 3 | 接豆包 | doctor 里 doubao 是 ✔ |
| 4 | 接 Gemini | 几乎不改代码就接上了 |
| 5 | 接 CLI agent | 理解了「外包工不是函数」 |
| 6 | 改路由表 | 自己加了一个任务类型 |
| 7 | 建评测集 | 20 条带 rubric 的任务 |
| 8 | 出第一张表 | 能报出成本降幅 |
| 9–10 | 上架 | public 仓库 + 8 条提交 + LICENSE |

---

# 最后

做完这十天，你手上有的不是一个"练手项目"，而是：

1. 一个能日常用的工具（省钱、有记录）
2. 一个能在面试讲 3 分钟的故事（含取舍和踩坑）
3. 一个能支撑论文的数据格式（runs/index.jsonl）

**接下来不要急着加功能。** 先真的用它做两周你自己的活。
你会撞上一堆"设计时没想到"的问题——那些问题，才是你面试时最值钱的部分。
