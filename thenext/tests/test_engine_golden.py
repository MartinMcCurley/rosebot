"""Guard: the committed C# golden fixtures must equal a fresh generator build.

This keeps `tests/fixtures/engine_{cases,expected}.json` honest -- if the engine or the
generator changes, the fixtures must be regenerated (`python scripts/gen_engine_golden.py`)
or this fails. It also proves the generator is deterministic (no diff on re-run), the same
property the C# regression relies on.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_generator():
    spec = importlib.util.spec_from_file_location(
        "gen_engine_golden", REPO_ROOT / "scripts" / "gen_engine_golden.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_committed_fixtures_match_generator():
    gen = _load_generator()
    cases = gen.FIXTURES / "engine_cases.json"
    expected = gen.FIXTURES / "engine_expected.json"
    assert cases.read_text(encoding="utf-8") == gen.render(gen.build_cases_doc())
    assert expected.read_text(encoding="utf-8") == gen.render(gen.build_expected_doc())
