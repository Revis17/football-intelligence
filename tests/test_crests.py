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


def test_live_standings_html_parser():
    from data_collection.live_standings import _parse_table_html
    html = """
    <h2><span id="League_table">League table</span></h2>
    <table class="wikitable">
      <tr><th>Pos</th><th>Team</th><th>Pld</th><th>W</th><th>D</th><th>L</th><th>GF</th><th>GA</th><th>GD</th><th>Pts</th></tr>
      <tr><td>1</td><td><a href="/wiki/Arsenal_F.C.">Arsenal</a></td><td>15</td><td>10</td><td>4</td><td>1</td><td>25</td><td>12</td><td>+13</td><td>34</td></tr>
      <tr><td>2</td><td>Manchester City</td><td>15</td><td>8</td><td>4</td><td>3</td><td>30</td><td>20</td><td>+10</td><td>28</td></tr>
    </table>"""
    rows = _parse_table_html(html)
    assert rows[0]["team"] == "Arsenal" and rows[0]["Pts"] == 34 and rows[0]["P"] == 15
    assert rows[0]["GD"] == 13
    assert rows[1]["team"] == "Manchester City"


def test_clean_thumb_url_strips_query():
    m = _load()
    assert m.clean_thumb_url("https://x/y.png?utm_source=z") == "https://x/y.png"
    assert m.clean_thumb_url(None) is None
