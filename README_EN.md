# Exam Sprint

**Trace a topic to its source, a lost mark to a step, and a mistake to tomorrow’s practice.**

[![Agent Skills](https://img.shields.io/badge/Agent_Skills-SKILL.md-146C63)](https://agentskills.io/specification)
[![Python](https://img.shields.io/badge/Python-3.10%2B-316A9F)](requirements.txt)
[![License](https://img.shields.io/badge/License-MIT-7856A5)](LICENSE)
[![Demo](https://img.shields.io/badge/Demo-14%2F20-E17639)](examples/demo-walkthrough.md)

[简体中文](README.md) · **English** · [Try the paper](examples/A-v1-paper.md) · [Full walkthrough in Chinese](examples/demo-walkthrough.md)

Three evenings left. You have 105 minutes, a chapter worth 20% is missing from the slides, and yesterday’s calculation went wrong. What should you do first?

Give your agent the syllabus, course materials and available minutes. Exam Sprint maps coverage, builds a study pack, keeps solutions separate and reschedules practice using the marks you actually lost.

| Question | A typical one-off answer | With Exam Sprint |
|---|---|---|
| What did I miss? | Summary of available notes | Syllabus crosswalk with missing evidence |
| How do I spend tonight? | One chapter per day | Timed blocks with a test for completion |
| Can I get three papers? | Questions mixed with solutions | Foundation, exam-style and challenge papers with separate keys |
| Why did I lose marks? | A corrected final number | Point-by-point evidence, follow-through credit and a retest |

```mermaid
flowchart LR
  A["1 · Ingest<br/>Sources and gaps"] --> B["2 · Plan<br/>Daily tasks and guide"]
  B --> C["3 · Mock<br/>Paper and separate key"]
  C --> D["4 · Grade<br/>Errors and retests"]
  D -->|Reallocate time| B
  D -->|Missing evidence| A
```

## Printable exams and offline progress

**A4 PDF is the default for student documents.** Plans, study guides, papers, feedback and review sheets need no extra command.
Markdown drafts and JSON records stay internal unless requested. Interactive pages remain HTML.
Run `python -m pip install -r requirements.txt` for all dependencies. Notes require local Chrome, Edge or Chromium.
Try `python scripts/print_notes.py templates/study-pack.md -o .exam-sprint/preview.pdf`.

![Local dashboard with historical coverage, a study plan and retests](examples/dashboard-preview.png)

| In-chat request | Output |
|---|---|
| `/pdf` Typeset my exam on A4 | A student PDF with writing space and a separate optional grading key |
| `/heatmap` Compare past papers | Switch between question counts and marks. Click a cell to inspect evidence. Only complete papers count toward appearance rates |
| `/dashboard` Update my study plan | A standalone HTML dashboard with checkboxes, score trends, error filters and JSON export |

Try these from the repository root. The dashboard uses a separate, fictional five-paper sample. Its controls are in Chinese.
Ask your agent to map real papers and study records into the [data format](references/board-guide.md).

```sh
python scripts/revision_board.py examples/revision.json -o .exam-sprint/dashboard.html
python scripts/revision_board.py examples/revision.json --heatmap -o .exam-sprint/heatmap.html
python -m pip install "reportlab>=4,<6"
python scripts/print_exam.py examples/A-v1-print.json examples/A-v1.json --key examples/A-v1-solutions.json -o .exam-sprint/print
```

Open the HTML files locally and export progress to JSON to resume with your agent. The page never rewrites your course files.
The PDF command writes `papers/A-v1.pdf` and `keys/A-v1.pdf` in separate folders. Omit `--key` and its path for the student version alone.
Use fresh output paths. [Printing](references/print-guide.md) supports plain text and Unicode formulas. Complex LaTeX and diagrams need separate typesetting.

## What partial credit looks like

The [mini-course](examples/demo-walkthrough.md) uses a fictional business case. A student writes “Each extra unit earns the selling price of 12, so 30 units add 360 in profit. That clears the 200 threshold. Proceed.”

```text
Q2a  2/2  Correct increase in volume, 30 units
Q2b  0/4  Confuses price with contribution. Notes L1 and L3 imply (12−7)×30=150
Q2c  2/2  Correct arithmetic and units given the earlier value
Q2d  2/2  Applies the threshold consistently to that value
Exam 14/20, with 2 marks lost on Q1 and 4 on Q2
Tomorrow  4 min checking the gap → 14 min on decisions → 12 min on break-even checks
```

[Student paper](examples/A-v1-paper.md) · [Worked key](examples/A-v1-key.md) · [Point caps](examples/A-v1.json) · [Awards](examples/A-v1-try1.json)

## Install in a study project

Download or clone this repository. Put a clean source folder named `exam-sprint-skill` inside your study project.
Remove the `-main` suffix if present. **From the parent study project**, run one command below with Python 3.10+.
These work in PowerShell and common Unix shells. Substitute `python3` where needed. Copying stops if the destination exists.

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

Keep a single installation if your clients already share `.agents/skills/`. You can also copy the folder manually without Python.
Start a new session. In Claude Code use `/exam-sprint-skill` followed by your request. In Gemini CLI check `/skills list`.
In Cursor or Antigravity ask the agent to use `exam-sprint-skill`. Discovery depends on the client version and workspace trust.
The links above document each client’s skill locations.

**General chat models** can use [SKILL.md](SKILL.md) plus the relevant files from `references/` and `templates/` as context.
Attach course evidence or paste the corresponding text. Ask for the paper and solutions in separate turns and keep a progress card.
A chat without file support cannot guarantee a persisted, precommitted key. The operating instructions and examples are in Chinese.
The skill directs the agent to respond in your language while retaining original course notation.

## Try this request

**No course files handy?** Ask your agent to use Exam Sprint with only `exam-sprint-skill/examples/syllabus.md` and `exam-sprint-skill/examples/notes.md`. Give it three evenings of 40, 35 and 30 minutes, a target of 80/100 and a weakness in break-even calculations. Ask for the missing chapter and tonight’s plan in English. Compare with the [walkthrough](examples/demo-walkthrough.md).

For your own course, start here.

```text
Use Exam Sprint and reply in English. I have attached the syllabus, slides and two past papers.
I have five days, 60 minutes on weekdays and 90 on weekends. I want 85/100 and struggle with derivations.
Map missing evidence first. Build a daily plan. Prepare three progressively harder papers.
Show me only the first question paper until I hand in my answers.
```

| In-chat intent | Example |
|---|---|
| `/ingest` | Which objectives have no supporting slide? Include locations. |
| `/plan` | Rework tomorrow for 45 minutes and make a formula sheet. |
| `/mock 3` | Match the sample format. Keep the three keys separate. |
| `/grade` | Mark A-v1 using this transcription. Flag uncertain digits. |
| `/review` | Retest yesterday’s errors with new questions. |

These phrases are interpreted within the skill. If the client reserves a slash command, use natural language.
STEM guides retain LaTeX, units and assumptions. Essays and cases earn distinct marks for claims, facts, reasoning and limits.

## Run the local utilities

Run from the **repository root**. Markdown input and score checks need only Python.

```sh
python scripts/extract_courseware.py examples/syllabus.md examples/notes.md -o .exam-sprint/index-v1.md
python scripts/check_scores.py examples/A-v1.json examples/A-v1-try1.json
```

Expect `TOTAL 14.00/20.00`. A `null` award produces a pending range. Duplicate IDs, missing awards, excess credit,
wrong versions and inconsistent totals fail validation. The checker handles arithmetic. The agent interprets answers against the rubric.

For PDF and PPTX extraction, install the optional packages in a virtual environment. Put authorized input files in `materials/`.

```sh
python -m pip install -r requirements.txt
python scripts/extract_courseware.py materials -o .exam-sprint/index-v2.md
```

- The recursive index records filenames, content hashes, physical PDF pages, slide positions and original Markdown line numbers.
  Use a new output filename for each revision. Existing files are protected.
- No OCR is included. Figures, speaker notes, multi-column layouts and equations may be missing or distorted.
  Inspect the original when warnings appear. Convert legacy PPT files to PPTX first.
- The scripts run locally. Check your model provider’s data handling before attaching materials.
  Keep notes, keys and grades out of public Git history. Configure ignore rules in the study project too.
- Practice exams reflect supplied evidence. They cannot predict future questions. File separation prevents accidental spoilers,
  while anyone with workspace access may still open a key.

## Contribute

[Router](SKILL.md) · [Scheduling](references/study-plan-framework.md) · [Exam design](references/mock-exam-blueprint.md) · [Grading](references/grading-rubric-protocol.md) · [Templates](templates/)

Share an anonymized case with expected and actual marks. Equivalent solutions, uncertain handwriting and alternative essay arguments are especially useful.
Run `python -m pip install -r tests/requirements.txt` followed by `python -m unittest discover -s tests -v`.
If this helped you catch a missing chapter, a star helps other students find it.

[MIT License](LICENSE)
