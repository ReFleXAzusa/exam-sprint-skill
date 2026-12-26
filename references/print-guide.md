# A4 打印流程

所有面向学生的文档默认执行本协议。学习区的内部档案可以是 Markdown 或 JSON。只导出本次明确请求的材料。
示例命令从技能根目录运行；实际使用时用绝对路径，成品写入当前学习项目的版本目录，不写入技能安装目录。

## 计划、讲义、诊断与错题

将每份文档写成独立的 UTF-8 Markdown 内部草稿，再分别运行 [讲义排版脚本](../scripts/print_notes.py)。
例子仅演示工具调用。正式生成时替换样例输入为课程草稿，清除模板说明，勿将模板直接交给学生。

```sh
python scripts/print_notes.py templates/study-pack.md -o .exam-sprint/preview/study-pack.pdf
```

脚本使用系统 Chrome、Edge 或 Chromium 的无头打印，需安装 requirements.txt 中的依赖。
找不到浏览器时可以设置 EXAM_SPRINT_BROWSER 为可执行文件路径。输入按标题、列表、表格、引用组织，
使用 `$...$` 行内公式，独立公式用上下各一行 `$$`。公式不放入代码块。保留可见的文件名及页码，链接只保留文字。
不加载外部图片，复杂命令需核验。渲染后核对中文、公式、表格和页数；超宽表拆列，过长公式拆行。
多份文档分别导出，不能将答案、评分记录或内部进度信息拼入题面。交互页面保留 HTML。

## 模拟卷与复测卷

先核对[命题协议](mock-exam-blueprint.md)和现有卷号，按用户指定范围和语言制卷。一次处理一个版本。
用户已有试卷时保留原题、分值和符号，不擅自修改考试要求。已有 Markdown 转为下述结构后逐题比对，脚本不直接解释 Markdown。

## 输入的三份文件

- 公开题面参考 [A-v1-print.json](../examples/A-v1-print.json)。`exam` 用 1–32 位英数字、短横线或下划线，首位为英数字。
  `title` 是短标题，`minutes` 是总时长，`instructions` 放考试须知。`questions` 按发卷顺序排列，
  每题只含 `id`、`title`、`minutes`、`body`、`lines`。标题不得透露解法。选项与案例原文在 body 中按换行分隔。
  时间用正整数分钟，所有题的建议时间相加等于总时长。答题横线 1–100 行，短答建议 3–5 行，计算 7–10 行，论述按预计篇幅增加。
- 私有[冻结表](../examples/A-v1.json)沿用验分格式，题号、各点上限、题分和总分必须平衡。
  没有原始细则而只需印已有题面时，按原题明示分值为每题建一个临时排版点，不将其充当教师评分标准。
- 私有解析参考 [A-v1-solutions.json](../examples/A-v1-solutions.json)。`exam` 与题卷同版，`solutions` 以题号索引，
  各含 `source` 精确出处、`steps` 完整推导或论证、`criteria` 按冻结点号给出可观察标准、`note` 等价解法和扣分说明。
  逐点分值从冻结表自动读取。缺失正式标准时遵循[批改协议](grading-rubric-protocol.md)。

## 实际运行

以下从仓库根目录运行。安装版改用脚本和课程数据的绝对路径。ReportLab 为唯一排版依赖，按需安装 `python -m pip install "reportlab>=4,<6"`。

```sh
python scripts/print_exam.py examples/A-v1-print.json examples/A-v1.json --key examples/A-v1-solutions.json -o .exam-sprint/print-v1
```

`papers/A-v1.pdf` 是学生卷，`keys/A-v1.pdf` 是评分参考。只需学生卷时省略 `--key` 及其文件名，
生成器不读取解析。默认仅发学生卷，不共享包含答案的父目录。每次输出选新目录，已有同名文件会拒绝覆盖。

## 排版和检查

- 试卷脚本直接打印纯文本和 Unicode 记号，换行用 JSON 的 `\n`。不解释 LaTeX 或嵌入图片。
  简单公式按原符号无损转为 Unicode，示例 `Q₀`、`x²`。需要分式、矩阵等 LaTeX 排版时，按冻结表逐项核对后，
  改用上面的讲义脚本分别打印题卷与解析，题卷加答题区，解析保留给分点。遇到无法忠实还原的图形或公式必须明确指出。
- 默认优先使用系统中文字体。可传 `--font` 加本机 TrueType 字体路径，或设置 `EXAM_SPRINT_FONT`。
  无可用文件时回退到阅读器提供的中文 CID 字体；分发前优先嵌入允许使用的字体。
- 打开成品或渲染各页，检查中文、上下标、题目换页、续页标识、答题空间和页码。
  对照冻结表抽查每题得分上限，并确保学生 PDF 文本、元数据与文件名中没有答案、出处暗示或评分细则。
  不能实际运行或检查时，明确列出未验证内容。
