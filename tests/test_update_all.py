"""update_all step builder: API steps only appear with a key configured."""
import importlib.util
from pathlib import Path


def _load():
    spec = importlib.util.spec_from_file_location(
        "update_all", Path(__file__).resolve().parents[1] / "scripts" / "update_all.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_steps_without_api_key_skip_api():
    m = _load()
    steps = m.build_steps(has_api_key=False)
    labels = [s[0] for s in steps]
    assert "espn-current-season" in labels
    assert "openfootball-history" in labels
    assert labels[-1] == "registry-rebuild"
    assert not any(l.startswith("api:") for l in labels)


def test_steps_with_api_key_include_competitions():
    m = _load()
    steps = m.build_steps(has_api_key=True, api_competitions=["ucl", "premier_league"])
    labels = [s[0] for s in steps]
    assert "api:ucl" in labels and "api:premier_league" in labels
    assert all(any("sync_data.py" in part for part in cmd) for _, cmd in steps if _.startswith("api:"))


def test_steps_skip_flags_and_crests():
    m = _load()
    steps = m.build_steps(skip_espn=True, skip_openfootball=True, has_api_key=False, crests=True)
    labels = [s[0] for s in steps]
    assert labels == ["crest-topup", "registry-rebuild"]
