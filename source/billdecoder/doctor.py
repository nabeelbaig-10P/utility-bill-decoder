"""`python -m billdecoder.doctor`: check keys and make one tiny call to each configured model."""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

from billdecoder.config import ConfigError, ModelSpec, Settings, load_settings, parse_model_spec
from billdecoder.errors import BillDecoderError

KEY_VARS = {"google": "GOOGLE_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"],
          "additionalProperties": False}
PROMPT = 'Reply with JSON {"ok": true}.'


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""
    hint: str = ""
    provider: str = ""


def configured_specs(s: Settings, extra: list[ModelSpec] | None = None) -> list[ModelSpec]:
    seen: list[ModelSpec] = []
    for spec in [s.extractor_a, s.extractor_b, s.router_model, s.fallback_qa_model, *(extra or [])]:
        if spec not in seen:
            seen.append(spec)
    return seen


def run_checks(s: Settings, client, extra: list[ModelSpec] | None = None) -> list[Check]:
    checks: list[Check] = []
    for provider, var in KEY_VARS.items():
        if s.has_key(provider):
            checks.append(Check(f"{provider} key", True, f"{var} is set", provider=provider))
        else:
            checks.append(Check(f"{provider} key", False, f"{var} is missing", provider=provider,
                                hint=f"Add {var}=... to source/.env (copy .env.example to .env first)."))
    for spec in configured_specs(s, extra):
        name = f"{spec.provider} model {spec.model}"
        if not s.has_key(spec.provider):
            checks.append(Check(name, False, "skipped: no key", provider=spec.provider,
                                hint=f"Add {KEY_VARS[spec.provider]}=... to source/.env, or change the model in .env."))
            continue
        try:
            client.generate_json(task="doctor", prompt=PROMPT, images=[], json_schema=SCHEMA, spec=spec)
            checks.append(Check(name, True, "answered", provider=spec.provider))
        except BillDecoderError as e:
            checks.append(Check(name, False, e.tech_detail[:300], provider=spec.provider,
                                hint="Check the model name in .env (EXTRACTOR_A/B, ROUTER_MODEL, ...) and your key's access."))
    return checks


def exit_code(checks: list[Check]) -> int:
    """0 if at least one model call worked."""
    return 0 if any(c.ok and " model " in c.name for c in checks) else 1


def format_checks(checks: list[Check]) -> str:
    lines = []
    for c in checks:
        lines.append(f"{'✓' if c.ok else '✗'} {c.name}: {c.detail}")
        if not c.ok and c.hint:
            lines.append(f"    fix: {c.hint}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="billdecoder.doctor")
    ap.add_argument("--also", nargs="*", default=[], help="extra provider:model specs to probe")
    args = ap.parse_args(argv)
    try:
        s = load_settings()
        extra = [parse_model_spec(x) for x in args.also]
    except ConfigError as e:
        print(f"✗ settings: {e}\n    fix: check source/.env against .env.example")
        return 1
    from billdecoder.llm import build_client
    checks = run_checks(s, build_client(s, use_cache=False), extra)
    print(format_checks(checks))
    code = exit_code(checks)
    print("\nAll good." if code == 0 and all(c.ok for c in checks) else
          "\nSome checks failed." if code == 0 else "\nNo model works yet. See the fix lines above.")
    return code


if __name__ == "__main__":
    sys.exit(main())
