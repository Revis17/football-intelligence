"""Headless UI smoke test: loads app, visits every page, runs Predictor."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")
at = AppTest.from_file(APP, default_timeout=180).run()
assert len(at.exception) == 0, at.exception
print("default page OK, df rows =", len(at.session_state["df"]))

pages = ["Dashboard", "Match Predictor", "Team Analysis", "League Analysis",
         "Correct Score Explorer", "Goals Probability", "Model Performance",
         "Historical Database", "Settings"]
for page in pages:
    at.radio[0].set_value(page).run()
    status = "OK" if len(at.exception) == 0 and len(at.error) == 0 else "FAIL"
    print(f"{page}: {status} exceptions={len(at.exception)} errors={[e.value for e in at.error]}")
    if page == "Match Predictor":
        # pick first two teams already selected by defaults; click Predict
        print("  buttons:", [b.label for b in at.button])
        at.button[0].click().run()
        result = at.session_state.get("last_prediction")
        print("  prediction computed:", result is not None)
        if result:
            print("  teams:", result["home_team"], "vs", result["away_team"])
            print("  ensemble:", {k: round(v, 3) for k, v in result["ensemble"]["probabilities"].items()})
print("smoke test done")
