"""Crest-sync validation: wrong/stadium images must be rejected,
correct logos accepted — no network (pure functions)."""
import importlib.util
from pathlib import Path


def _load():
    spec = importlib.util.spec_from_file_location(
        "sync_crests", Path(__file__).resolve().parents[1] / "scripts" / "sync_crests.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_candidate_titles_variants():
    m = _load()
    cands = m.candidate_titles("Arsenal FC")
    assert "Arsenal FC" in cands
    assert "Arsenal" in cands
    assert "Arsenal F.C." in cands


def test_validate_accepts_clear_crest():
    m = _load()
    url = "https://thumb.wikimedia.org/wikipedia/en/thumb/5/53/Arsenal_FC.svg/330px-Arsenal_FC.svg.png"
    assert m.validate_crest("Arsenal FC", "Arsenal F.C.", url) is True


def test_validate_rejects_stadium_photo():
    m = _load()
    url = "https://upload.wikimedia.org/wikipedia/commons/thumb/Arsenal_Stadium.jpg/330px-Arsenal_Stadium.jpg"
    assert m.validate_crest("Arsenal FC", "Arsenal F.C.", url) is False


def test_validate_rejects_wrong_club():
    m = _load()
    url = "https://thumb.wikimedia.org/wikipedia/en/thumb/Chelsea_FC_crest.svg/330px-Chelsea_FC_crest.svg.png"
    assert m.validate_crest("Arsenal FC", "Chelsea F.C.", url) is False


def test_validate_rejects_painting_for_single_token_team():
    # regression: 'Arsenal' with a Canaletto painting thumbnail was accepted
    # by the old lenient rule (title containment on a 1-token name)
    m = _load()
    url = ("https://thumb.wikimedia.org/wikipedia/commons/thumb/2/2e/"
           "View_of_the_entrance_to_the_Arsenal_by_Canaletto%2C_1732.jpg/"
           "330px-View_of_the_entrance_to_the_Arsenal_by_Canaletto%2C_1732.jpg")
    assert m.validate_crest("Arsenal", "Arsenal F.C.", url) is False


def test_validate_accepts_svg_crest_without_logo_word():
    m = _load()
    url = "https://thumb.wikimedia.org/wikipedia/en/thumb/5/53/Arsenal_FC.svg/330px-Arsenal_FC.svg.png"
    assert m.validate_crest("Arsenal FC", "Arsenal F.C.", url) is True


def test_clean_thumb_url_strips_query():
    m = _load()
    assert m.clean_thumb_url("https://x/y.png?utm_source=z") == "https://x/y.png"
    assert m.clean_thumb_url(None) is None
