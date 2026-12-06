import json

from billdecoder import read_one
from billdecoder.schema import LEVEL1_KEYS
from tests.test_pipeline_read import Stub, good_wire, png
from billdecoder import pipeline
from billdecoder.config import load_settings


def test_format_result_shows_json_status_and_failed_checks(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "fake")
    s = load_settings(env_file=None)
    r = pipeline.read_bill(png(), "a.png", client=Stub({"google": good_wire(), "anthropic": good_wire()}), settings=s)
    out = read_one.format_result(r)
    first = out.split("\n", 1)[0]
    assert list(json.loads(first)) == list(LEVEL1_KEYS)
    assert "agreed" in out and "checks" in out.lower()
