"""Premium web app API: payload builders + HTTP surface (no Streamlit)."""
import pytest

import api_server


def test_build_meta_counts(larger_df):
    meta = api_server.build_meta(larger_df)
    assert meta["matches"] == len(larger_df)
    assert "Synthetic Test League" in meta["leagues"]
    assert len(meta["teams"]) == 8


def test_build_predict_payload(larger_df):
    teams = sorted(set(larger_df["home_team"]) | set(larger_df["away_team"]))
    payload = api_server.build_predict(larger_df, "Synthetic Test League", teams[0], teams[1])
    probs = payload["probs"]
    assert abs(sum(probs.values()) - 1.0) < 1e-9
    assert 0.0 <= payload["btts_yes"] <= 1.0
    assert payload["matrix"][0][0] > 0
    assert payload["top_scores"]


def test_build_predict_with_odds_ev(larger_df):
    teams = sorted(set(larger_df["home_team"]) | set(larger_df["away_team"]))
    payload = api_server.build_predict(larger_df, "Synthetic Test League", teams[0], teams[1],
                                       odds={"home": 2.0, "draw": 4.0, "away": 4.0})
    oa = payload["odds_analysis"]
    assert oa and oa["available"]
    home_row = [r for r in oa["rows"] if "Home" in r["outcome"]][0]
    assert home_row["expected_value_per_unit"] == pytest.approx(payload["probs"]["home"] * 2.0 - 1.0)


def test_build_predict_unknown_team_raises(larger_df):
    with pytest.raises(ValueError):
        api_server.build_predict(larger_df, "Synthetic Test League", "Nope FC", "Also Nope")


def test_http_health_meta_and_frontend():
    from fastapi.testclient import TestClient
    client = TestClient(api_server.app, raise_server_exceptions=False)
    health = client.get("/api/health")
    assert health.status_code == 200 and health.json()["status"] == "ok"
    meta = client.get("/api/meta")
    assert meta.status_code == 200
    assert "matches" in meta.json()
    index = client.get("/")
    assert index.status_code == 200
    assert "Football Intelligence" in index.text
    assert "logo-512" in index.text
