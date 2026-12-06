import dataclasses

import pytest

from billdecoder import errors
from billdecoder.config import ConfigError, ModelSpec, Settings, load_settings, parse_model_spec


def test_parse_model_spec_ok():
    assert parse_model_spec("google:gemini-3.1-pro-preview") == ModelSpec("google", "gemini-3.1-pro-preview")
    assert parse_model_spec(" anthropic:claude-opus-5-5 ") == ModelSpec("anthropic", "claude-opus-5-5")


@pytest.mark.parametrize("bad", ["", "gemini", "openai:gpt", "google:", ":model", "a:b:c:"])
def test_parse_model_spec_bad(bad):
    with pytest.raises(ConfigError) as e:
        parse_model_spec(bad)
    assert "provider:model" in str(e.value)


def test_defaults(monkeypatch):
    for k in ["EXTRACTOR_A", "EXTRACTOR_B", "USE_CACHE", "SELF_CONSISTENCY_RUNS", "LLM_BACKEND"]:
        monkeypatch.delenv(k, raising=False)
    s = load_settings(env_file=None)
    assert s.extractor_a == ModelSpec("google", "gemini-3.1-pro-preview")
    assert s.extractor_b == ModelSpec("anthropic", "claude-opus-5-5")
    assert s.use_cache is True and s.llm_backend == "live"
    assert s.self_consistency_runs == 3 and s.max_parallel_bills == 4
    assert s.cache_dir.name == "llm" and s.cache_dir.parent.name == "cache"
    assert s.templates_dir.name == "csv"


def test_env_overrides_and_frozen(monkeypatch):
    monkeypatch.setenv("EXTRACTOR_A", "google:foo")
    monkeypatch.setenv("USE_CACHE", "false")
    monkeypatch.setenv("LLM_BACKEND", "fake")
    monkeypatch.setenv("SELF_CONSISTENCY_RUNS", "5")
    s = load_settings(env_file=None)
    assert s.extractor_a.model == "foo" and s.use_cache is False and s.llm_backend == "fake"
    assert s.self_consistency_runs == 5
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.use_cache = True  # type: ignore[misc]


@pytest.mark.parametrize("name,val", [("LLM_BACKEND", "cloud"), ("SELF_CONSISTENCY_RUNS", "0"),
                                      ("MAX_PARALLEL_BILLS", "x"), ("USE_CACHE", "maybe"),
                                      ("GEMINI_MEDIA_RESOLUTION", "huge")])
def test_invalid_values(monkeypatch, name, val):
    monkeypatch.setenv(name, val)
    with pytest.raises(ConfigError) as e:
        load_settings(env_file=None)
    assert name in str(e.value)


def test_has_key(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "SECRET-TEST-KEY-123")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    s = load_settings(env_file=None)
    assert s.has_key("google") and not s.has_key("anthropic")
    assert "SECRET-TEST-KEY-123" not in repr(s)  # keys never appear in repr


ALL = [errors.ImageUnreadable, errors.ImageTooSmall, errors.NotAnElectricityBill,
       errors.MissingApiKey, errors.ModelError, errors.RateLimited, errors.ModelTimeout]


@pytest.mark.parametrize("cls", ALL)
def test_each_error_has_plain_user_message(cls):
    e = cls("technical detail here")
    assert isinstance(e, errors.BillDecoderError)
    assert e.tech_detail == "technical detail here"
    assert len(e.user_message) > 20
    for jargon in ["JSON", "API", "LLM", "token", "schema", "null"]:
        assert jargon not in e.user_message.split("(see Help)")[0]


def test_messages_match_copy_deck():
    assert errors.ImageTooSmall("x").user_message.startswith("This photo is too small or blurry")
    assert "isn't fully set up" in errors.MissingApiKey("x").user_message
    assert "try again in a minute" in errors.ModelTimeout("x").user_message
    assert "busy" in errors.RateLimited("x").user_message
