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


def test_build_matches_and_detail(larger_df):
    res = api_server.build_matches(larger_df, "Synthetic Test League", limit=10)
    assert res["total"] == len(larger_df)
    assert len(res["matches"]) == 10
    first = res["matches"][0]
    assert set(first) >= {"date", "home", "away", "score", "ht_score"}
    team0 = sorted(set(larger_df["home_team"]))[0]
    res_team = api_server.build_matches(larger_df, "Synthetic Test League", team=team0, limit=100)
    assert all(m["home"] == team0 or m["away"] == team0 for m in res_team["matches"])
    detail = api_server.build_match_detail(larger_df, "Synthetic Test League",
                                           first["date"], first["home"], first["away"])
    assert detail["home_ctx"]["form5"]["n"] >= 1
    assert "played" in detail["head_to_head"]


def test_league_table_has_form_and_team_has_recent_results(larger_df):
    league = api_server.build_league(larger_df, "Synthetic Test League")
    assert league["table"] and all("form5" in r for r in league["table"])
    assert league["season"] and league["season_matches"] >= 20
    team0 = league["table"][0]["team"]
    team = api_server.build_team(larger_df, "Synthetic Test League", team0)
    assert team["recent_results"]
    assert set(team["recent_results"][0]) >= {"date", "opponent", "venue", "score", "result"}


def test_montecarlo_seeded_reproducible_and_sums(larger_df):
    teams = sorted(set(larger_df["home_team"]) | set(larger_df["away_team"]))
    a = api_server.build_montecarlo(larger_df, "Synthetic Test League", teams[0], teams[1], n=5000, seed=7)
    b = api_server.build_montecarlo(larger_df, "Synthetic Test League", teams[0], teams[1], n=5000, seed=7)
    assert a["probs"] == b["probs"]
    assert abs(sum(a["probs"].values()) - 1.0) < 1e-9
    assert a["top_scorelines"]


def test_competitions_and_all_teams_shapes(larger_df):
    comps = api_server.build_competitions(larger_df, country="England")
    assert any(c["key"] == "premier_league" for c in comps)
    assert all(c["country"] == "England" for c in comps)
    teams = api_server.build_all_teams(larger_df, league="Synthetic Test League")
    assert len(teams) == 8
    assert all(t["crest_url"] is None for t in teams)  # no provider crests invented


def test_team_advanced_analysis_fields(larger_df):
    from analysis.advanced import attacking_analysis, defensive_analysis, team_momentum
    team = sorted(set(larger_df["home_team"]))[0]
    mom = team_momentum(larger_df, team)
    assert mom["index"] is not None and 0 <= mom["index"] <= 100
    assert "form" in mom["components"]
    att = attacking_analysis(larger_df, team)
    assert att["goals_per_match"] > 0
    assert att["xg_per_match"] is None  # no xG columns in fixture -> None, never imputed
    dfn = defensive_analysis(larger_df, team)
    assert 0.0 <= dfn["overall"]["clean_sheet_pct"] <= 1.0


def test_build_league_season_param_and_insights(larger_df):
    league = api_server.build_league(larger_df, "Synthetic Test League", season="2024-25")
    assert "2024-25" in league["season"]
    assert league["season_matches"] > 0
    insights = api_server.build_insights(larger_df)
    assert {"hottest_form", "best_attack", "best_defence"} <= set(insights)
    assert insights["hottest_form"] and insights["best_attack"] and insights["best_defence"]


def test_time_machine_and_briefing_and_risers(larger_df):
    # Time Machine: as_of mid-season -> fewer played matches than full data
    league = api_server.build_league(larger_df, "Synthetic Test League", as_of="2024-09-30")
    assert league["season_matches"] < len(larger_df)
    teams = sorted(set(larger_df["home_team"]) | set(larger_df["away_team"]))
    payload = api_server.build_predict(larger_df, "Synthetic Test League", teams[0], teams[1])
    assert payload["briefing"] and any(teams[0] in s or teams[1] in s for s in payload["briefing"])
    insights = api_server.build_insights(larger_df)
    assert "risers" in insights and "fallers" in insights


def test_security_headers_and_token_guard(monkeypatch):
    from fastapi.testclient import TestClient
    client = TestClient(api_server.app, raise_server_exceptions=False)
    r = client.get("/api/health")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert "frame-ancestors 'none'" in r.headers.get("content-security-policy", "")
    # without API_TOKEN set, protected endpoint is open (local mode)
    monkeypatch.setenv("API_TOKEN", "test-secret-token")
    teams = client.get("/api/meta").json()["teams"]
    body = {"league": "All", "home": teams[0], "away": teams[1], "n": 1000, "seed": 1}
    denied = client.post("/api/montecarlo", json=body)
    assert denied.status_code == 401
    allowed = client.post("/api/montecarlo", json=body, headers={"X-API-Token": "test-secret-token"})
    assert allowed.status_code == 200


def test_sponsor_slots_privacy_and_ads_txt():
    from fastapi.testclient import TestClient
    client = TestClient(api_server.app, raise_server_exceptions=False)
    html = client.get("/").text
    assert 'id="adTop"' in html and 'id="adDash"' in html and 'id="adFoot"' in html
    assert "Privacy Policy" in html and "About Football Intelligence" in html
    ads = client.get("/ads.txt")
    assert ads.status_code == 200 and "pub-" in ads.text or "ads.txt" in ads.text


def test_crypto_config_and_invoice_guards(monkeypatch):
    from fastapi.testclient import TestClient
    for var in ["CRYPTO_BTC_ADDRESS", "CRYPTO_ETH_ADDRESS", "CRYPTO_USDT_ADDRESS",
                "CRYPTO_LTC_ADDRESS", "NOWPAYMENTS_API_KEY", "API_TOKEN"]:
        monkeypatch.delenv(var, raising=False)
    client = TestClient(api_server.app, raise_server_exceptions=False)
    cfg = client.get("/api/crypto/config").json()
    assert cfg["coins"] == {} and cfg["invoice_configured"] is False
    assert client.get("/api/crypto/qr/BTC").status_code == 404
    inv = client.post("/api/payments/crypto-invoice", json={"amount_usd": 25})
    assert inv.status_code == 400  # key not configured -> honest refusal, no fake invoice


def test_crest_proxy_allowlist_and_cache(monkeypatch):
    from fastapi.testclient import TestClient
    import api_server as srv
    srv.CREST_PROXY_CACHE.clear()
    client = TestClient(srv.app, raise_server_exceptions=False)
    # SSRF guard: non-allowlisted host is rejected before any fetch
    assert client.get("/api/crest", params={"url": "https://example.com/evil.png"}).status_code == 400
    assert client.get("/api/crest", params={"url": "http://thumb.wikimedia.org/x.png"}).status_code == 400
    # allowlisted host: fake upstream, verify caching (2nd hit serves from memory)
    calls = {"n": 0}
    class _Resp:
        status_code = 200
        headers = {"content-type": "image/png"}
        content = b"\x89PNG-fake-crest"
    def _fake_get(url, **kw):
        calls["n"] += 1
        return _Resp()
    import requests as _rq
    monkeypatch.setattr(_rq, "get", _fake_get)
    url = "https://thumb.wikimedia.org/wikipedia/en/thumb/5/53/Arsenal_FC.svg/330px-Arsenal_FC.svg.png"
    r1 = client.get("/api/crest", params={"url": url})
    r2 = client.get("/api/crest", params={"url": url})
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.headers.get("cache-control", "").startswith("public")
    assert calls["n"] == 1  # second request served from cache
    assert srv._crest_proxy_url("https://evil.example/x.png") is None
    assert srv._crest_proxy_url("/static/logo-512.png") == "/static/logo-512.png"


def test_news_parser_and_endpoint(monkeypatch):
    import api_server as srv
    srv.NEWS_CACHE["data"] = None
    srv.NEWS_CACHE["ts"] = 0.0
    xml = b"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>
    <item><title>Test &amp; Headline</title><link>https://example.com/a</link>
    <description>&lt;b&gt;Bold&lt;/b&gt; summary</description>
    <pubDate>Tue, 22 Dec 2026 15:33:06 GMT</pubDate></item>
    </channel></rss>"""
    items = srv._parse_rss(xml, "BBC Sport")
    assert items[0]["title"] == "Test & Headline"
    assert items[0]["description"] == "Bold summary"
    assert items[0]["source"] == "BBC Sport"
    # endpoint uses cache + graceful empty state when feeds fail
    class _Resp:
        status_code = 200
        content = xml
    import requests as _rq
    monkeypatch.setattr(_rq, "get", lambda url, **kw: _Resp())
    from fastapi.testclient import TestClient
    payload = TestClient(srv.app, raise_server_exceptions=False).get("/api/news?limit=5").json()
    assert payload["items"] and payload["sources"]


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
