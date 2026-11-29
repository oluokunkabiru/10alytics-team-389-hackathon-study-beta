import jsonschema
import pandas as pd
import pytest

from src.pipeline import load
from src.synthetic.generate import generate


@pytest.fixture(scope="module")
def clean_run():
    return generate(n_students=60, seed=7, n_schools=3, noise=0.0)


def test_same_seed_gives_same_data(clean_run):
    again, outcomes, truth = generate(n_students=60, seed=7, n_schools=3, noise=0.0)
    pd.testing.assert_frame_equal(clean_run[0], again)
    pd.testing.assert_frame_equal(clean_run[1], outcomes)
    assert clean_run[2] == truth


def test_rows_match_export_schema(clean_run):
    attempts = clean_run[0]
    assert list(attempts.columns) == load.ATTEMPT_COLUMNS
    validator = jsonschema.Draft202012Validator(load.schema("attempts"))
    for row in attempts.head(300).to_dict("records"):
        validator.validate({
            **row,
            "is_correct": row["is_correct"] == "true",
            "skipped": row["skipped"] == "true",
            "time_taken_s": int(row["time_taken_s"]),
        })
    questions = load.load_question_meta().set_index("question_id")["topic_id"]
    assert (attempts["question_id"].map(questions) == attempts["topic_id"]).all()


def test_outcomes_cover_every_student_and_subject(clean_run):
    attempts, outcomes, _ = clean_run
    assert len(outcomes) == 60 * 3
    assert set(attempts["student_id"]) <= set(outcomes["student_id"])


def test_noise_counts_are_recorded():
    attempts, _, truth = generate(n_students=60, seed=7, n_schools=3, noise=0.05)
    injected = truth["injected_noise"]
    assert injected["duplicate_rows"] > 0
    assert attempts.duplicated().sum() == injected["duplicate_rows"]
    assert (attempts["student_id"] == "").sum() == injected["missing_student_id"]
