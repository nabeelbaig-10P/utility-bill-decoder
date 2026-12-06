import dataclasses

from billdecoder import doctor
from billdecoder.config import load_settings
from billdecoder.errors import ModelError


class FakeClient:
    def __init__(self, bad=()):
        self.bad = set(bad)
        self.specs = []

    def generate_json(self, *, spec, **kw):
        self.specs.append(str(spec))
        if str(spec) in self.bad:
            raise ModelError("model not found")
        return {"ok": True}


def settings(monkeypatch, google=True, anthropic=True):
    for k, v in (("GOOGLE_API_KEY", google), ("ANTHROPIC_API_KEY", anthropic)):
        if v:
            monkeypatch.setenv(k, "key-" + k)
        else:
            monkeypatch.delenv(k, raising=False)
    return load_settings(env_file=None)


def test_all_ok(monkeypatch):
    checks = doctor.run_checks(settings(monkeypatch), FakeClient())
    assert all(c.ok for c in checks) and doctor.exit_code(checks) == 0
    assert any("google" in c.name for c in checks) and any("anthropic" in c.name for c in checks)


def test_missing_key_says_which_and_how(monkeypatch):
    client = FakeClient()
    checks = doctor.run_checks(settings(monkeypatch, google=False), client)
    bad = [c for c in checks if not c.ok]
    assert bad and all("GOOGLE_API_KEY" in c.hint and ".env" in c.hint for c in bad)
    assert not any(s.startswith("google:") for s in client.specs)  # no call attempted without a key
    assert doctor.exit_code(checks) == 0  # anthropic still works


def test_no_provider_works_exits_nonzero(monkeypatch):
    checks = doctor.run_checks(settings(monkeypatch, google=False, anthropic=False), FakeClient())
    assert doctor.exit_code(checks) != 0


def test_model_failure_reported_with_hint(monkeypatch):
    s = settings(monkeypatch)
    checks = doctor.run_checks(s, FakeClient(bad={str(s.extractor_a)}))
    failed = [c for c in checks if not c.ok]
    assert any("model not found" in c.detail and c.hint for c in failed)


def test_secrets_never_printed(monkeypatch):
    out = doctor.format_checks(doctor.run_checks(settings(monkeypatch), FakeClient()))
    assert "key-GOOGLE_API_KEY" not in out and "key-ANTHROPIC_API_KEY" not in out
    assert "✓" in out
