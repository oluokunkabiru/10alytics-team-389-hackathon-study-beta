"""Checks the shared curriculum and question-bank files against the schemas."""

import jsonschema

from src.pipeline import load


def test_topics_match_schema():
    validator = jsonschema.Draft202012Validator(
        {**load.schema("curriculum"), "$ref": "#/$defs/topic"}
    )
    topics = load.load_topics()
    assert len(topics) == 30
    for row in topics.to_dict("records"):
        validator.validate({k: (v.item() if hasattr(v, "item") else v) for k, v in row.items()})
    assert topics["topic_id"].is_unique


def test_objectives_link_to_topics():
    validator = jsonschema.Draft202012Validator(
        {**load.schema("curriculum"), "$ref": "#/$defs/objective"}
    )
    objectives = load.load_objectives()
    for row in objectives.to_dict("records"):
        validator.validate(row)
    assert objectives["objective_id"].is_unique
    assert set(objectives["topic_id"]) == set(load.load_topics()["topic_id"])


def test_question_banks_are_valid_and_linked():
    questions = load.load_question_banks()  # validates each file
    assert questions["question_id"].is_unique
    assert set(questions["topic_id"]) <= set(load.load_topics()["topic_id"])
    assert set(questions["objective_id"]) <= set(load.load_objectives()["objective_id"])
    # The objective must belong to the question's own topic.
    assert (questions["objective_id"].str.rsplit("-", n=1).str[0] == questions["topic_id"]).all()
