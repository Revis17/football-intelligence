"""Scanner self-tests: patterns must fire on planted fakes (built by
concatenation so this test file itself contains no credential-shaped
strings) and stay quiet on clean code."""
import importlib.util
from pathlib import Path


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_secrets", Path(__file__).resolve().parents[1] / "scripts" / "check_secrets.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scanner_detects_planted_secrets():
    m = _load()
    fake_gh = "ghp_" + "A1" * 18
    fake_assign = "api" + "_key = " + '"' + "x" * 16 + '"'
    text = f"token = {fake_gh}\n{fake_assign}\nclean line\n"
    findings = m.scan_text(text, "sample.py")
    assert len(findings) == 2


def test_scanner_quiet_on_clean_code():
    m = _load()
    text = 'api_key = os.environ.get("FOOTBALL_DATA_API_KEY", "")\nprint("ok")\n'
    assert m.scan_text(text, "clean.py") == []
