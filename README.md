# StudyBeta

**Weekly, curriculum-aligned question banks with AI-generated questions and learning analytics, so students practise what they are taught each week and schools spend study time, paper and teacher hours where they matter most.**

Built for the **10Alytics Global Hackathon 2026**, Education track (aligned with **SDG 12: Responsible Consumption and Production**).

StudyBeta organises practice around the **NERDC curriculum**, week by week: Class → Subject → Term → Week → Topic → Questions. When Week 4 of SS 2 Biology is *Excretion*, students get a question bank on Excretion only, combining AI-generated questions with standard exam-style questions on that same topic. Their answers feed machine-learning models and a school dashboard that show teachers which topics each class has mastered and which need reteaching.

StudyBeta has two parts: an offline student app built in Flutter (Android, iOS, macOS, Windows and Linux), and a Python analytics layer. This repository holds both: the curriculum map, the question banks, the student app, the AI question generator, the data pipeline, the models, the dashboard and the impact calculator.

| | |
|---|---|
| Live dashboard | `<add deployed Streamlit URL>` |
| Demo video | `<add link>` |
| Pitch deck (PDF) | [`docs/pitch-deck.pdf`](docs/pitch-deck.pdf) |
| Student app builds | `<add release links>` |

---

## Table of contents

1. [The problem](#1-the-problem)
2. [Our solution](#2-our-solution)
3. [Demo scope](#3-demo-scope)
4. [How it works](#4-how-it-works)
5. [Repository structure](#5-repository-structure)
6. [Data](#6-data)
7. [Models](#7-models)
8. [Dashboard](#8-dashboard)
9. [Impact measurement](#9-impact-measurement)
10. [Getting started (local setup)](#10-getting-started-local-setup)
11. [Deployment](#11-deployment)
12. [Reproducing our results](#12-reproducing-our-results)
13. [Privacy and data protection](#13-privacy-and-data-protection)
14. [Scope of this repository and content rights](#14-scope-of-this-repository-and-content-rights)
15. [Team](#15-team)
16. [License](#16-license)

---

## 1. The problem

Governments and families invest heavily in classrooms, textbooks and exam fees, yet many children still finish school without basic learning outcomes. In low-resource settings this shows up as:

- **Practice disconnected from teaching.** Students cram past questions before WAEC or NECO instead of practising each topic in the week it is taught, so gaps build up unseen for a whole term.
- **Wasted teacher time.** Teachers write, print and mark weekly class tests by hand, topic by topic.
- **Wasted paper and money.** Printed past-question books, photocopied class tests and repeated exam registrations consume paper and household income.
- **Wasted study time.** Students revise everything equally instead of the topics they are weakest in.
- **A sustainability literacy gap.** Topics such as pollution, conservation, soil and water management are in the curriculum, but students rarely practise them or see why they matter.

Teachers rarely have the data to see which students are falling behind, in which topics, until exam results arrive and it is too late.

## 2. Our solution

| Component | What it does | Who uses it |
|---|---|---|
| **NERDC curriculum map** | Class → Subject → Term → Week → Topic → Learning objectives, following the official scheme of work | Everyone; the backbone of the system |
| **Weekly topic question banks** | One bank per topic, mixing AI-generated questions and standard exam-style questions (WAEC, NECO, JAMB) on that topic only | Students, teachers |
| **AI question generator** | Writes new questions from each learning objective, checks them automatically and sends them to a teacher for approval | Teachers |
| **Weak-topic model** | Predicts how likely a student is to answer each topic correctly, so practice goes to the right topics first | Students (via the app), teachers |
| **Readiness model** | Estimates each student's chance of passing the subject from weekly mastery, coverage and habits | Students, teachers, parents |
| **Question difficulty model** | Measures how hard each question really is, and flags faulty ones | Teachers, content team |
| **School dashboard** | Weekly topic mastery by class, topics to reteach, at-risk students and AI question quality | Teachers, school heads |
| **Impact calculator** | Estimates paper, teacher time, data and money saved, with every formula and assumption shown | Schools, funders, judges |

Everything is designed for schools with **little or no internet**. Questions are generated and approved ahead of time, then bundled into the student app, which works fully offline. Results come back to the teacher's device over nearby links, and the dashboard can run locally on a school computer.

### The student app

Screenshots from the Android build running on a phone. The app works offline: the curriculum, the question banks and the readiness model are all bundled with it.

<table>
  <tr>
    <td align="center" width="25%"><img src="docs/screenshots/01-home.png" width="220" alt="Home screen: the current week's topics with mastery levels, and each subject's progress and readiness"><br><sub><b>Home.</b> This week's topics, mastery so far, and readiness per subject</sub></td>
    <td align="center" width="25%"><img src="docs/screenshots/02-topic.png" width="220" alt="Topic screen: week, learning objectives, sustainability badge and a button to start practice"><br><sub><b>Topic.</b> Learning objectives from the scheme of work</sub></td>
    <td align="center" width="25%"><img src="docs/screenshots/08-quiz-question.png" width="220" alt="Quiz question with four options, a progress bar and a skip button"><br><sub><b>Question.</b> Each question is labelled with its source and review status</sub></td>
    <td align="center" width="25%"><img src="docs/screenshots/03-quiz-correct.png" width="220" alt="Quiz question answered correctly, with an explanation"><br><sub><b>Correct.</b> The answer is confirmed with a short explanation</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/04-quiz-feedback.png" width="220" alt="Quiz question answered wrongly, showing the right answer and why"><br><sub><b>Feedback.</b> A wrong answer shows the right one and why</sub></td>
    <td align="center"><img src="docs/screenshots/05-results.png" width="220" alt="Results screen: score, skips, time, updated topic mastery and questions to review"><br><sub><b>Results.</b> Score, updated mastery and what to review</sub></td>
    <td align="center"><img src="docs/screenshots/09-topic-after-practice.png" width="220" alt="Topic screen after practice: mastery now shows Developing at 67% with 3 answered"><br><sub><b>Progress.</b> The topic's mastery updates straight after practice</sub></td>
    <td align="center"><img src="docs/screenshots/06-subject-readiness.png" width="220" alt="Subject screen: end-of-term readiness card with reasons, and the ten weekly topics"><br><sub><b>Subject.</b> Predicted chance of passing and what is lowering it, worked out on the phone</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/07-teacher.png" width="220" alt="Teacher screen: totals, readiness by subject, topics to revisit and a mastery-by-week grid"><br><sub><b>Collect results.</b> The teacher's view: readiness, topics to revisit and mastery by week</sub></td>
    <td align="center"><img src="docs/screenshots/10-teacher-export.png" width="220" alt="Teacher screen scrolled down: mastery-by-week grid, school ID field and the Export attempts.csv button"><br><sub><b>Export.</b> Results leave the device as a CSV with random IDs only, no names</sub></td>
    <td></td>
    <td></td>
  </tr>
</table>

## 3. Demo scope

To keep the demo focused, the hackathon build covers:

| | |
|---|---|
| **Class** | SS 2 |
| **Term** | First term |
| **Subjects** | Biology, Agricultural Science, Geography |
| **Weeks** | Weeks 1–10 |
| **Topics** | 30 topics (14 with sustainability content), 60 learning objectives, from the NERDC scheme of work |
| **Questions** | 300 AI-generated questions awaiting teacher review (100 per subject, 10 per weekly topic), plus `<n>` exam-style questions (kept private, see [Section 14](#14-scope-of-this-repository-and-content-rights)) |

Subjects were chosen so that several weekly topics carry sustainability content (for example ecology and pollution in Biology, soil conservation and food storage in Agricultural Science), which addresses the sustainability literacy gap straight from the curriculum.

## 4. How it works

```
 NERDC scheme of work (curriculum/*.csv)
   Class → Subject → Term → Week → Topic → Learning objectives
            │
            ▼
 AI question generator (src/generation)
   generate from objectives → auto-check → teacher approval
            │                                   + exam-style questions on the same topic
            ▼
 Weekly topic question banks (JSON packs)
            │  loaded into the Flutter app, shared to phones offline
            ▼
 Students' devices (StudyBeta app, Flutter, offline, local SQLite)
            │  answers, keyed by class, subject, week, topic and question
            ▼
 Teacher's device: "Collect results"  ──►  export (CSV, anonymised)
                                                   │
                                                   ▼
                           ┌────────── Python analysis ───────────┐
                           │  1. Validate & clean  (src/pipeline) │
                           │  2. Feature building  (src/features) │
                           │  3. Models            (src/models)   │
                           │  4. Impact calculator (src/impact)   │
                           │  5. Dashboard         (dashboard/)   │
                           └──────────────────────────────────────┘
                                                   │
                                                   ▼
          Weekly mastery · topics to reteach · readiness · impact report
```

## 5. Repository structure

```
studybeta/
├── README.md
├── LICENSE
├── pubspec.yaml              # Flutter student app
├── lib/                      # app code: curriculum loading, quiz, mastery, CSV export
├── test/                     # Flutter tests
├── android/ ios/ macos/ windows/ linux/
├── requirements.txt
├── Dockerfile
├── .env.example
├── curriculum/
│   ├── topics.csv            # Class → Subject → Term → Week → Topic (from NERDC)
│   └── objectives.csv        # learning objectives per topic
├── content/
│   └── question-banks/       # AI-generated, teacher-approved questions per topic (JSON)
├── data/
│   ├── raw/                  # public reference datasets (see data/SOURCES.md)
│   ├── synthetic/            # generated sample answer logs
│   ├── processed/            # cleaned, feature-ready tables
│   └── SOURCES.md            # every dataset, its source, licence and date accessed
├── schema/
│   ├── curriculum.schema.json
│   ├── question.schema.json
│   └── attempts.schema.json
├── notebooks/
│   ├── 01_data_cleaning.ipynb
│   ├── 02_eda.ipynb
│   ├── 03_weak_topic_model.ipynb
│   ├── 04_readiness_model.ipynb
│   ├── 05_question_difficulty.ipynb
│   ├── 06_ai_vs_exam_questions.ipynb   # planned: needs exam-style questions in the banks
│   ├── 07_impact_assessment.ipynb
│   └── build_notebooks.py    # writes and runs the notebooks
├── src/
│   ├── generation/           # AI question generation and automatic checks
│   ├── pipeline/             # loading and validation
│   ├── features/             # feature engineering
│   ├── models/               # training, evaluation, inference
│   ├── impact/               # impact calculator
│   └── synthetic/            # synthetic data generator
├── models/                   # trained model files (.joblib and .json for the Flutter app)
├── dashboard/
│   └── app.py                # Streamlit dashboard
├── tests/
└── docs/
    ├── pitch-deck.pdf
    ├── impact-assessment.md
    └── methodology.md
```

## 6. Data

### 6.1 Content hierarchy

All content follows the NERDC scheme of work, and every analysis rolls up along the same path:

```
Class                          e.g. SS 2
 └── Subject                   e.g. Biology
      └── Term                 e.g. First term
           └── Week            e.g. Week 4
                └── Topic      e.g. Excretion
                     └── Learning objective   e.g. Describe the structure of the kidney
                          └── Question        AI-generated, WAEC, NECO, JAMB or teacher-written
```

| Level | What we analyse | Model / output |
|---|---|---|
| **Class** | Readiness distribution, at-risk students, practice volume | Readiness model, class overview page |
| **Subject** | Score and grade per subject, strongest and weakest subject | Subject comparison chart |
| **Week** | Whether the class mastered this week's topic before moving on | Weekly mastery tracker |
| **Topic / objective** | Mastery per student per topic, topics to reteach | Weak-topic model, topic heatmap |
| **Question** | Difficulty, time taken, most-missed questions, faulty questions, AI vs exam performance | Question difficulty model, question quality report |

### 6.2 Tables

The full formats are in [`schema/`](schema/).

**`curriculum/topics.csv`**: one row per topic.

| Field | Type | Description |
|---|---|---|
| `class_id` | string | e.g. `SS2` |
| `subject_id` | string | e.g. `BIO` |
| `subject_name` | string | e.g. `Biology` |
| `term` | int | `1`, `2` or `3` |
| `week` | int | Week number in the scheme of work |
| `topic_id` | string | e.g. `SS2-BIO-T1-W4` |
| `topic_name` | string | e.g. `Excretion` |
| `sustainability_link` | bool | Whether the topic carries sustainability content |

**`curriculum/objectives.csv`**: one row per learning objective.

| Field | Type | Description |
|---|---|---|
| `objective_id` | string | e.g. `SS2-BIO-T1-W4-O2` |
| `topic_id` | string | Links to `topics.csv` |
| `objective` | string | Short description, e.g. `Describe the structure of the kidney` |

**Question metadata** (`content/question-banks/*.json`): one record per question.

| Field | Type | Description |
|---|---|---|
| `question_id` | string | Unique ID |
| `topic_id` | string | Links to `topics.csv` |
| `objective_id` | string | Links to `objectives.csv` |
| `source` | string | `ai`, `waec`, `neco`, `jamb` or `teacher` |
| `exam_year` | int | For past exam questions only |
| `bloom_level` | string | `remember`, `understand` or `apply` |
| `difficulty_tag` | string | Author's or generator's label: `easy`, `medium`, `hard` |
| `review_status` | string | `draft`, `approved` or `rejected` |
| `generator_model` | string | AI model used, for `ai` questions |
| `question`, `options`, `answer`, `explanation` | — | Included for AI-generated questions only |

**Question banks.** `content/question-banks/` has one JSON file per weekly topic, named after its topic ID (for example `SS2-BIO-T1-W4.json`). Every bank holds 10 four-option multiple-choice questions, so each subject has 100 questions for the term. Each question is linked to one of the topic's two learning objectives and carries an answer key and a short explanation. The correct options are spread across A to D. All 300 questions are AI-generated (`generator_model: claude-opus-5-5`) and marked `draft` until a teacher approves them.

| Subject | Questions | Easy / medium / hard | Remember / understand / apply |
|---|---|---|---|
| Biology | 100 | 42 / 42 / 16 | 39 / 40 / 21 |
| Agricultural Science | 100 | 42 / 45 / 13 | 42 / 35 / 23 |
| Geography | 100 | 40 / 42 / 18 | 37 / 42 / 21 |
| **Total** | **300** | 124 / 129 / 47 | 118 / 117 / 65 |

Every topic below has 10 questions:

| Week | Biology | Agricultural Science | Geography |
|---|---|---|---|
| 1 | Nutrient cycling: the carbon cycle | Land and its uses | The earth's crust and rocks |
| 2 | Nitrogen and water cycles | Land tenure systems | Weathering |
| 3 | Ecological associations | Soil formation and the soil profile | Mountains |
| 4 | Tolerance and adaptation | Soil fertility and its maintenance | Rivers and river features |
| 5 | Pollution | Soil erosion and conservation | Elements of weather and climate |
| 6 | Microorganisms around us | Farm surveying | Climate change |
| 7 | Microorganisms in action | Farmstead planning | Vegetation zones of Nigeria |
| 8 | Towards better health | Crop improvement | Environmental hazards |
| 9 | Excretion in animals | Crop storage and food preservation | Population |
| 10 | Conservation of natural resources | Forest management | Settlements |

`tests/test_content.py` checks every bank against `schema/question.schema.json` and confirms that every question ID is unique and each question links to an objective of its own topic.

**`attempts.csv`**: one row per answered question, exported from the Flutter app.

| Field | Type | Description |
|---|---|---|
| `attempt_id` | string | Unique attempt ID |
| `student_id` | string | Random ID generated on export, never a name or device ID |
| `school_id` | string | Random school ID |
| `topic_id` | string | Links to `topics.csv` (which gives class, subject, term and week) |
| `question_id` | string | Links to the question metadata |
| `session_id` | string | Groups answers from one practice or test session |
| `mode` | string | `weekly`, `practice`, `drill`, `exam` |
| `is_correct` | bool | Whether the answer was right |
| `skipped` | bool | Whether the question was left unanswered |
| `time_taken_s` | int | Seconds spent on the question |
| `answered_at` | datetime | Timestamp (ISO 8601) |

The Flutter app writes `attempts.csv` from its local SQLite database. The Python pipeline joins it to the curriculum and question tables on the IDs, so results roll up from question to objective, topic, week, subject and class.

### 6.3 Datasets used

| Dataset | Type | Use | Source |
|---|---|---|---|
| NERDC scheme of work (demo subjects) | Curriculum | Topic and objective map | `<NERDC, edition and year>`; topic names and short objectives only |
| AI-generated question banks | Generated | Weekly practice, model training | `src/generation/` |
| Exam-style questions (WAEC, NECO, JAMB) | Reference | Weekly practice, AI quality comparison | Kept private, see [Section 14](#14-scope-of-this-repository-and-content-rights) |
| Synthetic answer logs | Generated | Model training and the public demo | `src/synthetic/` (seeded, reproducible) |
| Anonymised pilot logs | Real, aggregated | Validation (only if consent is in place) | `<describe pilot school(s) or remove this row>` |
| Out-of-school and completion rates | Public | Problem framing, impact scale | `<e.g. UNESCO UIS, add link and date>` |
| Exam pass-rate trends | Public | Readiness baseline | `<e.g. WAEC / NECO published results, add link>` |
| Paper and print cost references | Public | Impact calculator assumptions | `<add source>` |

> **Note:** The public demo runs on **synthetic answer data** so that no real student data is ever published. See [Section 13](#13-privacy-and-data-protection).

## 7. Models

### 7.1 AI question generation and validation

- **Task:** write new multiple-choice questions for each NERDC learning objective, so every weekly topic has a full bank even where past exam questions are few.
- **Generation:** a large language model (`<model name>`) receives the class, subject, topic, objective, Bloom level and target difficulty, plus a few approved example questions as style guides. It returns the question, four options, the answer and an explanation.
- **Automatic checks:**
  - schema check: four options, exactly one correct answer;
  - answer check: a second model call answers the question blind, and disagreements are flagged;
  - duplicate check: embedding similarity against every existing question on the topic;
  - level check: reading level suited to the class.
- **Teacher approval:** only questions a teacher marks `approved` are shared to students.
- **Feedback loop:** once students answer, the difficulty model (7.4) measures each AI question; questions that behave badly are sent back for review.

### 7.2 Weak-topic model

- **Task:** predict `P(correct)` for a student on each topic and learning objective.
- **Approach:** a gradient-boosted classifier (scikit-learn `HistGradientBoostingClassifier`) using accuracy so far on the topic, subject and overall, number of answers, weeks since the topic was taught and since it was last practised, and the question's Rasch difficulty. Each training row only uses answers given before it.
- **Output:** a ranked list of topics to revisit, including topics from earlier weeks that are slipping.

### 7.3 Readiness model

- **Task:** estimate the probability that a student passes the subject at the end of term.
- **Features:** weekly mastery, share of taught topics practised, test scores, streak length, spaced-review completion.
- **Approach:** logistic regression on standardised features, trained on snapshots at weeks 4, 6, 8 and 10 so it works mid-term. It is small enough to export as JSON weights (`models/readiness.json`) and run inside the Flutter app with no internet.
- **Explainability:** SHAP values show which factors raised or lowered each student's score. For a linear model these are exact: coefficient × standardised feature value.

### 7.4 Question difficulty and quality

- **Task:** measure how hard each question really is from how students answer it.
- **Approach:** a one-parameter IRT (Rasch) model fitted on `attempts.csv`, plus checks for questions that strong students miss more often than weak ones.
- **Output:** a calibrated difficulty for every question, and a list of questions that may have a wrong answer key or confusing wording.

### 7.5 Results

| Model | Metric | Baseline | Ours |
|---|---|---|---|
| AI generator | Share passing automatic checks | n/a | `<value>` |
| AI generator | Share approved by teachers | n/a | `<value>` |
| AI vs exam questions | Difference in mean Rasch difficulty on the same topics | n/a | `<value>` |
| Weak-topic | AUC | 0.6526 (app's mastery rule) | 0.7735 |
| Readiness | AUC | 0.8923 (mastery only) | 0.9420 (week 4: 0.9177) |
| Readiness | Calibration (Brier, lower is better) | 0.2225 (base rate) | 0.0907 |

| Question quality | Planted faulty questions flagged (synthetic) | n/a | 2/2, no false flags |

Results are measured on 399 held-out students from the seeded synthetic data (`--seed 42`, 1,999 of the 2,000 simulated students practised at least once), not on real pupils. They use the full 300-question banks, so each simulated session answers 10 questions per topic. On this data the readiness model beats mastery alone (AUC 0.94 against 0.89), mainly because the share of taught topics a student practises adds signal on top of mastery. It also gives early warning (AUC 0.92 at week 4) and per-student reasons. The question difficulty model separates the three difficulty tags as expected (mean Rasch difficulty −0.66 for easy, +0.23 for medium and +1.12 for hard), and flags one very hard question for teacher review.

The notebooks in `notebooks/` walk through each step with charts: cleaning (01), exploration (02), the three models (03 to 05) and impact (07).

The AI-versus-exam comparison is planned for `notebooks/06_ai_vs_exam_questions.ipynb`. It will test whether AI-generated questions are as hard and as discriminating as real exam questions on the same topic. It needs exam-style questions in the banks first; until then `ai_vs_exam` in `src/models/difficulty.py` reports that there is nothing to compare.

## 8. Dashboard

The Streamlit dashboard has five pages:

1. **This week:** the current week's topics per subject, how many students practised them and the class mastery level.
2. **Topic heatmap:** mastery by topic and week, so teachers can see what to reteach before moving on.
3. **At-risk students:** students below a readiness threshold, with the top reasons from SHAP.
4. **Question bank:** AI-generated questions waiting for approval, difficulty of each question and flagged faulty questions.
5. **Impact:** paper, teacher time, data and money saved, with the formulas and assumptions behind each number.

Teachers upload the CSV exported from the app, or use the built-in synthetic sample. Uploads are cleaned, scored with the saved models and shown in memory only. Each page can be linked directly, for example `?page=at-risk-students`. All charts have a table view.

On a fresh deployment with no `data/` folder, the dashboard rebuilds the seeded synthetic sample on first load (about 30 seconds).

## 9. Impact measurement

Every figure is calculated in `src/impact/` and explained in [`docs/impact-assessment.md`](docs/impact-assessment.md). Assumptions are configurable in `src/impact/assumptions.yaml`.

| Metric | Formula | Key assumption |
|---|---|---|
| **Paper saved** (sheets) | questions practised ÷ questions per printed page | `<questions per page>` |
| **CO₂ avoided** (kg) | sheets saved × CO₂ per sheet | `<kg CO₂ per sheet, with source>` |
| **Teacher time saved** (hours) | weekly tests generated × time to write and print one test by hand | `<hours per test>` |
| **Data saved** (MB) | (students × full bank size) − actual bytes shared by nearby sync | `<bank size per student>` |
| **Money saved** (₦) | printing cost avoided + data cost avoided | `<₦ per page, ₦ per MB>` |
| **Gaps caught early** | topics flagged for reteaching in the week taught, not at exam time | measured |
| **Learning gain** | change in topic mastery over the term | measured |

### Projected impact at scale

| Scale | Students | Paper saved | Teacher hours saved | Money saved |
|---|---|---|---|---|
| One school | `<n>` | `<value>` | `<value>` | `<value>` |
| One state | `<n>` | `<value>` | `<value>` | `<value>` |
| National | `<n>` | `<value>` | `<value>` | `<value>` |

## 10. Getting started (local setup)

### Requirements

- Python 3.11 or newer
- Flutter 3.47 or newer (for the student app)
- Git
- An API key for the language model, only if you want to generate new questions
- Optional: Docker 24+

### Install

```bash
git clone https://github.com/<your-username>/studybeta.git
cd studybeta

python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows
.venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env
```

### Run the full pipeline

```bash
# 1. Generate questions for the demo topics (optional: approved banks are already in content/)
python -m src.generation.generate --topics curriculum/topics.csv --per-objective 5 --out content/question-banks/

# 2. Generate synthetic answer logs (seeded, reproducible)
python -m src.synthetic.generate --students 2000 --seed 42 --out data/synthetic/attempts.csv

# 3. Clean and build features
python -m src.pipeline.run --input data/synthetic/attempts.csv --out data/processed/

# 4. Train the models (also exports JSON weights for the Flutter app)
python -m src.models.train --data data/processed/ --out models/

# 5. Calculate impact
python -m src.impact.report --data data/processed/ --out docs/impact-report.json
```

### Open the notebooks

```bash
pip install -r notebooks/requirements.txt
jupyter lab notebooks/
```

The notebooks are committed with their outputs. To rerun them all after the data changes, use `python notebooks/build_notebooks.py`.

### Run the student app

```bash
flutter pub get
flutter run -d linux      # or windows, macos, or a connected Android/iOS device
flutter test
```

The app reads `curriculum/`, `content/question-banks/` and `models/readiness.json` as bundled assets, so it shows each student's end-of-term readiness offline. After retraining, rebuild the app and refresh the parity fixture with `python -m tests.make_readiness_fixture`, so `flutter test` keeps checking that the app and Python agree. Teachers export `attempts.csv` from the "Collect results" screen.

### Run the dashboard

```bash
streamlit run dashboard/app.py
```

Open http://localhost:8501 in your browser.

### Run the tests

```bash
pytest
```

## 11. Deployment

### Option A: Streamlit Community Cloud (used for the live demo)

1. Push this repository to a public GitHub repo.
2. Sign in at [share.streamlit.io](https://share.streamlit.io) and choose **New app**.
3. Select the repository, branch `main` and main file `dashboard/app.py`.
4. Under **Advanced settings**, set Python 3.11 or newer. The dashboard needs no secrets; add `LLM_API_KEY` only if you run question generation there. Never commit the API key.
5. Deploy. The trained models and question banks are in the repository. The synthetic sample isn't, so the first visitor waits about 30 seconds while it is rebuilt from the seed; after that it is cached.

### Option B: Docker (any server or a school computer)

```bash
docker build -t studybeta .
docker run -p 8501:8501 --env-file .env studybeta
```

Open http://localhost:8501. The image contains only the Python layer, with the synthetic sample built into it so the dashboard opens at once.

### Option C: Offline on a school computer

For schools without internet, install Python and the requirements once from a USB drive (`pip download -r requirements.txt -d wheels/`, then `pip install --no-index --find-links wheels/ -r requirements.txt`), then run `streamlit run dashboard/app.py`. The dashboard and models need no internet after installation. Only generating new questions needs a connection, and that is done ahead of time, not in the classroom.

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `LLM_API_KEY` | none | Language model API key, needed only for question generation |
| `LLM_MODEL` | `<model name>` | Language model used for generation |
| `DATA_PATH` | `data/synthetic/attempts.csv` | Default dataset loaded by the dashboard |
| `MODEL_DIR` | `models/` | Location of trained models |
| `READINESS_THRESHOLD` | `0.5` | Probability below which a student is flagged as at risk |
| `IMPACT_ASSUMPTIONS` | `src/impact/assumptions.yaml` | Impact calculator assumptions |

## 12. Reproducing our results

All randomness is seeded (`--seed 42`). Running steps 2 to 5 in [Section 10](#10-getting-started-local-setup) reproduces the dataset, models, metrics and impact figures in the pitch deck. Step 1 calls a language model, so newly generated questions will differ; the approved banks used for the demo are committed in `content/question-banks/`. The notebooks run top to bottom against `data/processed/`.

## 13. Privacy and data protection

Most users are children, so privacy comes first:

- **No real student data is published in this repository.** The public demo uses synthetic answer data only.
- Exports carry **random IDs**, never names, phone numbers or device identifiers.
- Any pilot data is used only with school and parent consent, aggregated, and never committed to this repo.
- No student data is ever sent to the language model; generation uses only curriculum topics and objectives.
- The dashboard processes uploaded files in memory and does not store them.
- Designed with the Nigeria Data Protection Act 2023 in mind.

## 14. Scope of this repository and content rights

This repository contains the hackathon build: the curriculum map, the student app, the AI question generator, the AI-generated question banks, the analytics pipeline, the models, the dashboard and the impact calculator.

- **NERDC curriculum.** Only topic names, week numbers and short learning-objective descriptions are included, as a reference map. The curriculum documents themselves are not reproduced.
- **Past exam questions.** WAEC, NECO and JAMB questions belong to their exam bodies and are **not** published here. Only their metadata (topic, source, year, difficulty) is used in the public analysis.
- **AI-generated questions.** Created for this project and published in `content/question-banks/`.
- **Student app.** Built for this hackathon by the StudyBeta team, in `lib/`.

## 15. Team

| Name | Role | Contact |
|---|---|---|
| Oluokun Kabiru Adesina | Lead engineer: architecture, Flutter app, ML, dashboard | `<email / LinkedIn / GitHub>` |
| `<name>` | `<role, e.g. curriculum and content>` | `<contact>` |
| `<name>` | `<role, e.g. data analysis>` | `<contact>` |

## 16. License

`<Choose before submission, after checking the hackathon rules. For example: AGPL-3.0, or "Copyright © 2026 The StudyBeta team. All rights reserved." for view-only.>`
