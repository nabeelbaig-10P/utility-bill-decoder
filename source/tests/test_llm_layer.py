import json
import threading
from dataclasses import replace

import pytest

from billdecoder import prompts
from billdecoder.config import ModelSpec, load_settings
from billdecoder.errors import ModelError, RateLimited
from billdecoder.llm.base import LLMClient, ProviderResult
from billdecoder.llm.cache import DiskCache, cache_key
from billdecoder.llm.fake import FakeBackendMiss, FakeAdapter
from billdecoder.llm.trajectory import Trajectory

SPEC = ModelSpec("google", "m1")
SCHEMA = {"type": "object", "properties": {"a": {"type": "integer"}}}


class CountingAdapter:
    def __init__(self, payload=None, fail=None):
        self.calls = 0
        self.payload = payload or {"a": 1}
        self.fail = fail

    def call(self, *, task, prompt, images, json_schema, spec, run_index, params):
        self.calls += 1
        if self.fail:
            raise self.fail
        return ProviderResult(data=dict(self.payload), usage={"input_tokens": 3, "output_tokens": 2})


def make_client(tmp_path, adapter, **kw):
    return LLMClient(adapters={"google": adapter, "anthropic": adapter},
                     cache=DiskCache(tmp_path / "cache"),
                     trajectory=Trajectory(tmp_path / "traj.jsonl"), use_cache=kw.get("use_cache", True),
                     sleep=lambda s: None)


def call(client, **over):
    args = dict(task="extract", prompt="hello", images=[b"img1"], json_schema=SCHEMA, spec=SPEC, run_index=0)
    args.update(over)
    return client.generate_json(**args)


def test_cache_hit_returns_identical_dict_and_skips_provider(tmp_path):
    ad = CountingAdapter()
    c = make_client(tmp_path, ad)
    first = call(c)
    second = call(c)
    assert first == second == {"a": 1}
    assert ad.calls == 1


def test_cache_persists_across_clients(tmp_path):
    ad = CountingAdapter()
    call(make_client(tmp_path, ad))
    ad2 = CountingAdapter(payload={"a": 99})
    assert call(make_client(tmp_path, ad2)) == {"a": 1}
    assert ad2.calls == 0


def test_no_cache_forces_fresh_call(tmp_path):
    ad = CountingAdapter()
    c = make_client(tmp_path, ad, use_cache=False)
    call(c); call(c)
    assert ad.calls == 2


@pytest.mark.parametrize("over", [dict(prompt="other"), dict(images=[b"img2"]), dict(run_index=1),
                                  dict(task="reread"), dict(spec=ModelSpec("google", "m2")),
                                  dict(json_schema={"type": "object"})])
def test_cache_key_changes(over):
    base = dict(task="extract", prompt="hello", image_hashes=["h1"], schema=SCHEMA, spec=SPEC, run_index=0, params={})
    k0 = cache_key(**base)
    changed = dict(base)
    if "images" in over:
        changed["image_hashes"] = ["h2"]
    for k, v in over.items():
        if k == "json_schema": changed["schema"] = v
        elif k != "images": changed[k] = v
    assert cache_key(**changed) != k0


def test_cache_key_changes_with_prompt_version(monkeypatch):
    base = dict(task="t", prompt="p", image_hashes=[], schema=SCHEMA, spec=SPEC, run_index=0, params={})
    k0 = cache_key(**base)
    monkeypatch.setattr(prompts, "PROMPT_VERSION", prompts.PROMPT_VERSION + "-x")
    assert cache_key(**base) != k0


def test_trajectory_line_per_call_hit_and_miss(tmp_path):
    c = make_client(tmp_path, CountingAdapter())
    call(c); call(c)
    lines = [json.loads(l) for l in (tmp_path / "traj.jsonl").read_text().splitlines()]
    assert [l["cache_hit"] for l in lines] == [False, True]
    for l in lines:
        assert l["task"] == "extract" and l["provider"] == "google" and l["model"] == "m1"
        assert l["prompt_version"] == prompts.PROMPT_VERSION
        assert len(l["image_sha256s"]) == 1 and len(l["image_sha256s"][0]) == 64
        assert l["response"] == {"a": 1} and "latency_ms" in l and l["error"] is None
    assert "img1" not in (tmp_path / "traj.jsonl").read_text()


def test_trajectory_records_error(tmp_path):
    c = make_client(tmp_path, CountingAdapter(fail=ModelError("boom")))
    with pytest.raises(ModelError):
        call(c)
    line = json.loads((tmp_path / "traj.jsonl").read_text().splitlines()[-1])
    assert "boom" in line["error"]


def test_trajectory_thread_safe(tmp_path):
    t = Trajectory(tmp_path / "t.jsonl")
    def w(i):
        for j in range(50):
            t.write({"i": i, "j": j})
    ths = [threading.Thread(target=w, args=(i,)) for i in range(8)]
    [x.start() for x in ths]; [x.join() for x in ths]
    rows = [json.loads(l) for l in (tmp_path / "t.jsonl").read_text().splitlines()]
    assert len(rows) == 400


def test_retries_then_succeeds(tmp_path):
    class Flaky(CountingAdapter):
        def call(self, **kw):
            self.calls += 1
            if self.calls < 3:
                raise RateLimited("429")
            return ProviderResult(data={"a": 5}, usage={})
    ad = Flaky()
    assert call(make_client(tmp_path, ad)) == {"a": 5}
    assert ad.calls == 3


def test_gives_up_after_4_attempts(tmp_path):
    ad = CountingAdapter(fail=RateLimited("429"))
    with pytest.raises(RateLimited):
        call(make_client(tmp_path, ad))
    assert ad.calls == 4


def test_fake_backend_raises_on_miss_and_serves_fixture(tmp_path):
    fx = tmp_path / "fx"; fx.mkdir()
    fake = FakeAdapter(fixtures_dir=fx)
    c = LLMClient(adapters={"google": fake}, cache=DiskCache(tmp_path / "c"),
                  trajectory=Trajectory(tmp_path / "t.jsonl"), use_cache=True, sleep=lambda s: None)
    with pytest.raises(FakeBackendMiss) as e:
        call(c)
    assert "fixture" in str(e.value).lower()
    key = cache_key(task="extract", prompt="hello", image_hashes=[__import__("hashlib").sha256(b"img1").hexdigest()],
                    schema=SCHEMA, spec=SPEC, run_index=0, params={})
    (fx / f"{key}.json").write_text(json.dumps({"a": 7}))
    assert call(c) == {"a": 7}


def test_prompts_loader_and_version():
    assert isinstance(prompts.PROMPT_VERSION, str) and prompts.PROMPT_VERSION
    with pytest.raises(FileNotFoundError):
        prompts.load("does_not_exist")
