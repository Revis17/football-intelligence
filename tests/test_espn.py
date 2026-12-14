"""ESPN parser units (no network): standings + schedule payload handling."""
from data_collection.espn_client import parse_schedule, parse_standings


def _standings_payload():
    return {"children": [{"standings": {"entries": [
        {"team": {"id": "359", "displayName": "Arsenal", "shortDisplayName": "Arsenal",
                  "logos": [{"href": "https://a.espncdn.com/i/teamlogos/soccer/500/359.png"}]},
         "stats": [{"name": "gamesPlayed", "value": 15}, {"name": "wins", "value": 10},
                   {"name": "ties", "value": 4}, {"name": "losses", "value": 1},
                   {"name": "pointsFor", "value": 25}, {"name": "pointsAgainst", "value": 12},
                   {"name": "points", "value": 34}]},
    ]}}]}


def test_parse_standings_extracts_rows_and_crest():
    rows = parse_standings(_standings_payload())
    assert rows[0]["name"] == "Arsenal"
    assert rows[0]["P"] == 15 and rows[0]["Pts"] == 34
    assert rows[0]["crest_url"].endswith("/359.png")


def test_parse_schedule_splits_played_and_fixtures():
    payload = {"events": [
        {"date": "2026-12-13T14:00Z",
         "competitions": [{"status": {"type": {"name": "STATUS_FULL_TIME", "state": "post", "completed": True}},
                           "competitors": [
             {"homeAway": "home", "team": {"displayName": "Arsenal"}, "score": {"value": 4.0}},
             {"homeAway": "away", "team": {"displayName": "AFC Bournemouth"}, "score": "1"},
         ]}]},
        {"date": "2026-12-20T15:00Z", "status": {"type": {"name": "STATUS_SCHEDULED", "state": "pre"}},
         "competitions": [{"competitors": [
             {"homeAway": "home", "team": {"displayName": "Arsenal"}, "score": None},
             {"homeAway": "away", "team": {"displayName": "Chelsea"}, "score": None},
         ]}]},
    ]}
    matches, fixtures = parse_schedule(payload, "Premier League")
    assert len(matches) == 1 and matches[0]["home_goals"] == 4 and matches[0]["away_goals"] == 1
    assert matches[0]["data_source"] == "espn"
    assert len(fixtures) == 1 and fixtures[0]["home_team"] == "Arsenal"
