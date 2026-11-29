# Analysis notebooks

| Notebook | What it covers |
|---|---|
| `01_data_cleaning.ipynb` | Each cleaning rule, what it removes, answer times, and a check against the pipeline's report |
| `02_eda.ipynb` | Practice over the term, accuracy by topic, mastery levels, practice habits and school differences |
| `03_weak_topic_model.ipynb` | Weak-topic model against the app's rule: ROC, calibration, feature importance and recovery of the planted hard topics |
| `04_readiness_model.ipynb` | Readiness model: accuracy by week of term, calibration, coefficients and one student's explanation |
| `05_question_difficulty.ipynb` | Rasch difficulty, discrimination, written difficulty tags against measured difficulty, and faulty questions |
| `07_impact_assessment.ipynb` | Impact figures, which assumptions matter most, projections and the learning-gain caveat |

Notebook 06 (AI-generated against exam questions) is planned and needs exam-style questions in the banks.

All results come from the seeded synthetic data (`--seed 42`), not real students.

## Running them

From the repo root, build the processed data first:

```bash
pip install -r notebooks/requirements.txt
python -m src.synthetic.generate --seed 42
python -m src.pipeline.run
python -m src.models.train
python -m src.impact.report
```

Then open them with `jupyter lab notebooks/`. The text and code are kept in
`build_notebooks.py`; edit that file and run it to rewrite and rerun the notebooks so their
saved outputs stay current:

```bash
python notebooks/build_notebooks.py        # all
python notebooks/build_notebooks.py 04     # one
```
