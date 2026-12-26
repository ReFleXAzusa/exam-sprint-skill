# Exam Sprint

**Trace a topic to its source, a lost mark to a step, and a mistake to tomorrow’s practice.**

[![Agent Skills](https://img.shields.io/badge/Agent_Skills-SKILL.md-146C63)](https://agentskills.io/specification)
[![Python](https://img.shields.io/badge/Python-3.10%2B-316A9F)](requirements.txt)
[![License](https://img.shields.io/badge/License-MIT-7856A5)](LICENSE)
[![Demo](https://img.shields.io/badge/Demo-14%2F20-E17639)](examples/demo-walkthrough.md)

[简体中文](README.md) · **English**

## Ask your agent to install the skill

Send this to an agent with GitHub access and permission to write local files.

```text
Please install the skill at https://github.com/ReFleXAzusa/exam-sprint-skill, check its dependencies and verify the installation directory.
```

If you find it useful, please give [the project](https://github.com/ReFleXAzusa/exam-sprint-skill) a ⭐ Star. Thank you!

Prefer [manual installation](#manual-installation)? Once installed, start a new session and ask for a three-evening study plan using the included calculus example.

**Already installed?** Jump to the [command guide](#command-guide) or [copy a full study request](#try-this-request).

## What can it do?

Three evenings left before your calculus exam. You have 105 minutes, the missing series chapter is worth 20%, and you just confused a definite integral with geometric area. Where should you start?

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

## Command guide

In your agent’s chat, start with “Use Exam Sprint” and add a command and your requirements. Plain language works too. If your client intercepts a command like `/plan`, say “Use Exam Sprint to plan my revision.”

| Command | What you get | Example request |
|---|---|---|
| `/ingest` | A comparison of your syllabus and course files, with page or line references for covered, missing and uncertain topics. | `/ingest` Compare the syllabus with these three slide decks. Which chapters are missing? |
| `/plan` | A daily schedule, study guide and quick reference based on your time, target and weak topics. | `/plan` I have five evenings of 60 minutes each. I want 85/100 and struggle with definite integrals. |
| `/mock` | Papers on the topics you specify. The number sets the paper count, defaulting to one. Keys stay separate until you request them or submit your answers. | `/mock 3` Use the sample format for a foundation paper, an exam-style paper and a challenge paper. |
| `/grade` | Step-by-step credit and error analysis using the matching paper, rubric and answers. Unclear transcriptions are checked in chat. | `/grade` Here are my answers to A-v1. Show where I lost marks on each step. |
| `/review` | New questions targeting previous mistakes, followed by a revised schedule based on your retest. | `/review` Retest only the area problems I missed yesterday. I have 30 minutes tonight. |
| `/pdf` | A fresh A4 copy of a specific document, preserving the original. New papers already come as PDFs. | `/pdf` Re-export the A-v1 student paper with extra writing space for calculations. |
| `/heatmap` | An interactive comparison of past papers. Switch between question counts and marks, then select a cell to see its sources. | `/heatmap` Which of these five papers tested integration by parts? |
| `/dashboard` | An offline HTML dashboard with scores, task checkboxes, error filters and progress export. | `/dashboard` Build a dashboard from my current plan and graded attempts. |

### Can I test just one section?

Use `/mock 1` with a section, duration and mark total. Attach the relevant notes or refer to materials already checked in the current session.

```text
Use Exam Sprint /mock 1. Cover only Section 3.2 on the chain rule.
Make it 20 minutes and 30 marks, with increasing difficulty.
Show only the student paper until I submit my answers.
```

### Do I need /dashboard after every submission?

**No.** Use `/dashboard` once to enable it for the course. The agent generates a new HTML file when the schedule, grades or retest results change. Generating a paper alone may leave the dashboard unchanged. Open the latest file to see changes. An older page will not refresh itself.

## Printable exams and offline progress

**Answer follow-up questions in chat.** After an upload, the agent asks there for missing dates, available study time or lecture files. The PDF records coverage gaps and their impact without a questionnaire.

**A4 PDF is the default for student documents.** Plans, study guides, papers, feedback and review sheets need no extra command.
Markdown drafts and JSON records stay internal unless requested. Interactive pages remain HTML.
Run `python -m pip install -r requirements.txt` for all dependencies. Notes require local Chrome, Edge or Chromium.
Try `python scripts/print_notes.py templates/study-pack.md -o .exam-sprint/preview.pdf`.

![Local dashboard with historical coverage, a study plan and retests](examples/dashboard-preview.png)

Try these from the repository root. The bundled sample data is in Chinese and uses a separate, fictional five-paper archive.
All local generators (`print_exam.py`, `print_notes.py`, and `revision_board.py`) support both English and Chinese interfaces: English inputs are detected automatically, or you can pass `--lang en` (or `--lang zh`) explicitly.
Only complete papers count toward topic appearance rates.
Ask your agent to map real papers and study records into the [data format](references/board-guide.md).

```sh
python scripts/revision_board.py examples/revision.json --lang en -o .exam-sprint/dashboard.html
python scripts/revision_board.py examples/revision.json --heatmap --lang en -o .exam-sprint/heatmap.html
python -m pip install "reportlab>=4,<6"
python scripts/print_exam.py examples/A-v1-print.json examples/A-v1.json --key examples/A-v1-solutions.json --lang en -o .exam-sprint/print
```

Open the HTML files locally and export progress to JSON to resume with your agent. The page never rewrites your course files.
The PDF command writes `papers/A-v1.pdf` and `keys/A-v1.pdf` in separate folders. Omit `--key` and its path for the student version alone.
Use fresh output paths. [Printing](references/print-guide.md) supports plain text and Unicode formulas. Complex LaTeX and diagrams need separate typesetting.

## What partial credit looks like

The [calculus walkthrough](examples/demo-walkthrough.md) asks for both the definite integral and the geometric area between $g(x)=2x-2$ and the horizontal axis on $[0,3]$.

> A student writes “The zero is 1. Take $F(x)=x^2-2x$. Then $F(3)-F(0)=3$, so the area is also 3.”

```text
Q2a  2/2  Correct zero at x = 1
Q2b  0/4  Missed the sign change. The two integrals are −1 and 4, so the area is 5
Q2c  2/2  Correct antiderivative
Q2d  2/2  The definite integral is indeed 3
Exam 14/20, with 2 marks lost on Q1 and 4 on Q2
Tomorrow  4 min checking series notes → 14 min on area → 12 min on tangent lines
```

[Student paper](examples/A-v1-paper.md) · [Worked key](examples/A-v1-key.md) · [Point caps](examples/A-v1.json) · [Awards](examples/A-v1-try1.json)

## Manual installation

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
A chat without file support cannot guarantee a persisted, precommitted key. The skill instructions are written in Chinese with canonical English terms,
and direct the agent and export scripts (`--lang en` or auto-detected) to produce full English chat replies, PDFs, and offline dashboards while retaining original course notation.

## Try this request

**No course files handy?** Ask your agent to use Exam Sprint with only `examples/syllabus.md` and `examples/notes.md` from its skill directory. Give it three evenings of 40, 35 and 30 minutes, a target of 80/100 and difficulty with the chain rule. Ask for the missing chapter and tonight’s plan in English. Compare with the [walkthrough](examples/demo-walkthrough.md).

For your own course, start here.

```text
Use Exam Sprint and reply in English. I have attached the syllabus, slides and two past papers.
I have five days, 60 minutes on weekdays and 90 on weekends. I want 85/100 and struggle with derivations.
Map missing evidence first. Build a daily plan. Prepare three progressively harder papers.
Show me only the first question paper until I hand in my answers.
```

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

[MIT License](LICENSE)
