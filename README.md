# Exam Sprint · 期末冲刺

**每个考点有出处，每一分有依据，每道错题都有下一次练习。**

[![Agent Skills](https://img.shields.io/badge/Agent_Skills-SKILL.md-146C63)](https://agentskills.io/specification)
[![Python](https://img.shields.io/badge/Python-3.10%2B-316A9F)](requirements.txt)
[![License](https://img.shields.io/badge/License-MIT-7856A5)](LICENSE)
[![Demo](https://img.shields.io/badge/Demo-14%2F20-E17639)](examples/demo-walkthrough.md)

**简体中文** · [English](README_EN.md)

## 让 Agent 帮你安装

把下面这句话发给能访问 GitHub、读写本地文件的 Agent。

```text
请帮我安装 https://github.com/ReFleXAzusa/exam-sprint-skill 这个 Skill，检查依赖，并确认安装目录正确。
```

如果可以，请给[这个项目](https://github.com/ReFleXAzusa/exam-sprint-skill)点一颗 ⭐ Star。感谢支持！

也可以[手动安装](#手动安装到学习项目)。安装后开一个新会话，说「用 Exam Sprint 的高等数学示例，帮我排三晚的复习计划」。

**已安装？** 查看[指令速查](#指令速查)，或[复制一段完整的复习请求](#直接复制给-agent)。

## 它能帮我做什么？

高数考试还剩三晚，只有 105 分钟。讲义漏了占 20% 的无穷级数，昨天又把定积分当成了面积。今晚先做什么？

把大纲、课件和可用时间交给支持 Agent Skills 的助手。Exam Sprint 会指出能复习到哪里，生成带出处的学习包，分开发放题卷与解析，再根据实际丢分重新分配剩余时间。

| 复习中的问题 | 普通提问容易拿到的结果 | Exam Sprint 的交付物 |
|---|---|---|
| 哪一章漏了？ | 一份已有内容摘要 | 逐条对齐大纲的覆盖表，点名缺哪份材料 |
| 今天学什么？ | 按章节平均分天 | 按可用分钟、分值、薄弱点排期，每段有验收动作 |
| 能出三套卷吗？ | 题目和答案挨在一起 | 巩固、仿真、冲刺分套出题，学生卷与答案独立保存 |
| 我为什么丢分？ | 最终数字不对 | 逐点对照原答，保留正确过程分，更新错题本与复测日程 |

```mermaid
flowchart LR
  A["① 解析资料<br/>页码与大纲缺口"] --> B["② 排期和讲义<br/>每天做什么"]
  B --> C["③ 分套出卷<br/>题卷与答案分离"]
  C --> D["④ 逐点批改<br/>失分与复测"]
  D -->|调整剩余时间| B
  D -->|发现缺页| A
```

## 指令速查

在 Agent 对话里说「用 Exam Sprint」，再输入下表中的指令和要求。也可以只说自然语言。如果客户端拦截了 `/plan` 等同名命令，直接说「用 Exam Sprint 帮我排复习计划」即可。

| 指令 | 用途与输出 | 对话示例 |
|---|---|---|
| `/ingest` | 对照大纲和课件，列出已覆盖、缺失和待核对的考点，附页码或行号。 | `/ingest` 对照这份大纲和三份 PPT，找出漏讲的章节。 |
| `/plan` | 按剩余时间、目标分数和薄弱点排到每天，生成讲义与速查表。 | `/plan` 还剩 5 天，每晚 60 分钟，目标 85 分，重点补定积分。 |
| `/mock` | 按指定范围出卷。数字表示套数，默认 1 套。题卷与解析分开，先发题卷。 | `/mock 3` 按样卷结构出基础、仿真、冲刺卷各一套。 |
| `/grade` | 根据卷号、评分标准和作答逐步给分，汇总错因。模糊的转写先在聊天中核对。 | `/grade` 这是 A-v1 的作答，请标出每一步丢了几分。 |
| `/review` | 从错题本选取薄弱点，出变式题复测，按结果调整剩余计划。 | `/review` 只复测昨天做错的面积题，今晚只剩 30 分钟。 |
| `/pdf` | 将指定的已有资料重新导出为 A4 PDF，保留旧版。正常出卷无需再调用。 | `/pdf` 重新导出 A-v1 学生卷，给计算题多留几行。 |
| `/heatmap` | 用历年真题生成交互式热力图。可切换题数与分值，点格子查看原题出处。 | `/heatmap` 比较这五份真题，标出哪些年份考过分部积分。 |
| `/dashboard` | 创建或更新离线 HTML 仪表盘，查看成绩、勾选任务、筛选错因并导出进度。 | `/dashboard` 用当前计划和已批改的试卷生成复习仪表盘。 |

### 只想测一节课？

用 `/mock 1` 写清章节、时长和分值即可。附上对应课件，或沿用当前会话已核对的资料。

```text
用 Exam Sprint /mock 1，只考第三章第二节「复合函数求导」。
限时 20 分钟，满分 30 分，按难度递增。先发学生卷，等我交卷后再批改。
```

### 每次交卷都要输入 /dashboard 吗？

**不用每次输入。** 首次想看进度时用 `/dashboard` 启用。之后在同一课程中，排期、批改或复测结果有变化时，Agent 会生成新版 HTML。单独出卷时不保证更新。请打开最新文件查看变化，旧页面不会实时刷新。

## 一张试卷，一份热力图，一页复习进度

**补充信息直接在聊天里问。** 上传课件后，如果还缺考试日期、每天可用时间或某章讲义，直接回复 Agent 即可。诊断报告保留考纲缺口和影响，不夹带问卷。

**默认交付 A4 PDF，支持中英双语界面。** 使用自然语言或 `/plan`、`/mock`、`/grade`、`/review` 时，无需额外输入 `/pdf`。
试卷 PDF、讲义 PDF 与离线仪表盘均支持中文与英文界面（按输入语言自动识别，也可用 `--lang zh|en` 指定）。
Markdown 草稿与 JSON 进度留在内部，交互页保留 HTML。如要编辑源码，可明确要求 Markdown。
完整安装运行 `python -m pip install -r requirements.txt`。计划和讲义排版还需要本机 Chrome、Edge 或 Chromium。
独立试用讲义排版可运行 `python scripts/print_notes.py templates/study-pack.md -o .exam-sprint/preview.pdf`。

![离线仪表盘示例，显示历年考点、进度与待复测失分](examples/dashboard-preview.png)

在**源码仓库根目录**运行以下命令即可体验。仪表盘与热力图只需 Python，PDF 需要 ReportLab。
示例中的五份历年记录均为虚构，和下方的 A 卷小测分别演示两种工作流。只有完整试卷计入考点出现率的分母。用自己的资料时可让 Agent 按[数据协议](references/board-guide.md)整理 JSON。

```sh
python scripts/revision_board.py examples/revision.json -o .exam-sprint/dashboard.html
python scripts/revision_board.py examples/revision.json --heatmap -o .exam-sprint/heatmap.html
python -m pip install "reportlab>=4,<6"
python scripts/print_exam.py examples/A-v1-print.json examples/A-v1.json --key examples/A-v1-solutions.json -o .exam-sprint/print
```

输出目录内的 `papers/A-v1.pdf` 是学生卷，`keys/A-v1.pdf` 是评分参考。省略 `--key` 和其路径可只导出学生卷。
工具拒绝覆盖旧版本。PDF 支持纯文本和 Unicode 公式，复杂 LaTeX 与图片需另行排版。详见[打印说明](references/print-guide.md)。
勾选后点“导出进度”，把 JSON 带回 Agent 才能更新原始档案。

## 先看一次真实算分

[高等数学示例](examples/demo-walkthrough.md)里有一道题，要求分别算出 $g(x)=2x-2$ 在 $[0,3]$ 上的定积分和几何面积。

> 学生写道「零点是 1，取 $F(x)=x^2-2x$。$F(3)-F(0)=3$。定积分就是面积，所以面积也是 3。」

```text
Q2a  2/2   零点 x = 1 正确
Q2b  0/4   忽略变号。两段积分分别是 −1 和 4，几何面积为 1 + 4 = 5
Q2c  2/2   原函数正确
Q2d  2/2   定积分为 3，计算正确
全卷 14/20  Q1 失 2 分，Q2 失 4 分
明晚 30 分钟  核对级数讲义 4 分钟 → 积分与面积 14 分钟 → 求导与切线 12 分钟
```

看[学生卷](examples/A-v1-paper.md) · [独立解析](examples/A-v1-key.md) · [冻结分值表](examples/A-v1.json) · [实得分](examples/A-v1-try1.json)

## 手动安装到学习项目

下载或克隆本仓库。把干净的源码文件夹命名为 `exam-sprint-skill`，放在学习项目下。
若 GitHub 下载解压后带 `-main`，先改名。**在学习项目根目录**选一条命令执行，适用于 PowerShell 和常见 Unix shell。
使用 Python 3.10+，部分系统把 `python` 换成 `python3`。命令只复制本地文件，目标已存在时停止，避免覆盖修改。

**[Claude Code](https://code.claude.com/docs/en/skills)**

```sh
python -c "import shutil as s; s.copytree('exam-sprint-skill', '.claude/skills/exam-sprint-skill', ignore=s.ignore_patterns('.git','.venv','.exam-sprint','materials','__pycache__'))"
```

**[Cursor](https://cursor.com/docs/skills)**

```sh
python -c "import shutil as s; s.copytree('exam-sprint-skill', '.cursor/skills/exam-sprint-skill', ignore=s.ignore_patterns('.git','.venv','.exam-sprint','materials','__pycache__'))"
```

**[Antigravity](https://antigravity.google/docs/skills/)**

```sh
python -c "import shutil as s; s.copytree('exam-sprint-skill', '.agents/skills/exam-sprint-skill', ignore=s.ignore_patterns('.git','.venv','.exam-sprint','materials','__pycache__'))"
```

**[Gemini CLI](https://geminicli.com/docs/cli/skills/)**

```sh
python -c "import shutil as s; s.copytree('exam-sprint-skill', '.gemini/skills/exam-sprint-skill', ignore=s.ignore_patterns('.git','.venv','.exam-sprint','materials','__pycache__'))"
```

若同一项目中的多个宿主都能读取 `.agents/skills/`，保留一份即可。也可手动复制干净的文件夹，无需 Python。
在项目中开启新会话。Claude Code 可输入 `/exam-sprint-skill` 加需求，Gemini CLI 可用 `/skills list` 检查。
Cursor 和 Antigravity 可直接在 Agent 对话中说「使用 exam-sprint-skill 帮我排期」。
目录依据上方官方文档，实际发现方式随客户端版本和工作区信任设置变化。

**通用 LLM**　将 [SKILL.md](SKILL.md) 和当前阶段所需的 `references/`、`templates/` 文件作为上下文，
再附课程资料。若客户端不支持文件，粘贴相应文本。无法写文件时分轮取题与解析，自己保留进度卡。
这种用法没有原生技能发现，也不能保证跨会话保存评分标准。

## 直接复制给 Agent

**手边没课件也能试。** 在学习项目中发送「用 Exam Sprint，只读技能目录内的 `examples/syllabus.md` 和 `examples/notes.md`。还有三晚，分别 40、35、30 分钟。目标 80/100，复合函数求导最弱。先列出缺章，再给今晚的计划。」对照[演示](examples/demo-walkthrough.md)检查结果。

换成自己的课程时可以这样开始。

```text
使用 Exam Sprint。附件有课程大纲、讲义和两份往年样卷。
还剩 5 天，工作日每天 60 分钟，周末 90 分钟。目标 85/100，推导最弱。
先列考纲缺口和来源，再排到每一天。缺证据的地方请标出来。
生成 3 套由浅入深的练习卷。先只发第一套题面，等我交卷再给解析。
```

理工科保留 LaTeX、单位和推导条件。文商科把主张、事实、理论联系与适用边界分开计分。

## 资料提取与验分

在**源码仓库根目录**运行。只处理 Markdown 和验分时无需第三方依赖。

```sh
python scripts/extract_courseware.py examples/syllabus.md examples/notes.md -o .exam-sprint/index-v1.md
python scripts/check_scores.py examples/A-v1.json examples/A-v1-try1.json
```

第二条应输出 `TOTAL 14.00/20.00`。将判分表的某项改为 `null` 表示待核实，脚本给出上下界。
重复点号、缺项、超分、错卷或不平的总分都会报错。它只负责算分，语义判断仍由 Agent 按冻结标准完成。

处理 PDF、PPTX 时，建议在虚拟环境安装依赖。把授权使用的文件放进独立的 `materials/` 目录。

```sh
python -m pip install -r requirements.txt
python scripts/extract_courseware.py materials -o .exam-sprint/index-v2.md
```

- 递归读取指定目录，输出 UTF-8 Markdown。保留来源文件名、内容摘要值、PDF 物理页、PPTX 幻灯片序号和 Markdown 原始行号。输出文件已存在时换新版本名。
- 不做 OCR。图片、图表、讲者备注、多栏顺序、复杂公式可能缺失或失真。无文本页保留警告，请回看原件。旧式 PPT 先另存 PPTX。
- 脚本本地运行。发给模型的资料受所选服务的数据处理方式影响。请脱敏并检查授权，勿把课程资料、试卷或成绩提交到公开仓库。工作区另建时也要配置忽略规则。
- “预测卷”指依据已给材料编写的练习。无证据的章节只列缺口。分文件能防误看，无法限制同一工作区内的访问。

## 参与改进

[核心路由](SKILL.md) · [排期规则](references/study-plan-framework.md) · [命题规则](references/mock-exam-blueprint.md) · [判分协议](references/grading-rubric-protocol.md) · [模板](templates/)

欢迎提交匿名、可复现的反例，尤其是等价解法、OCR 疑字与案例题不同立场。请附预期评分点和实际差异。
运行 `python -m pip install -r tests/requirements.txt` 后执行 `python -m unittest discover -s tests -v`。

[MIT License](LICENSE)
