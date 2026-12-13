# Platforms: PC, Android, iOS & GitHub

One codebase, three ways to run it. The Python/Streamlit service does all the
work; each platform is a different shell around the same service.

```
                 ┌──────────────────────────────┐
                 │ Streamlit service (app.py)   │  ← Poisson/DC/Elo/xG/ML, SQLite
                 └──────────────┬───────────────┘
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
   PC desktop exe        Android / iOS app        GitHub-hosted builds
   (local server +       (Capacitor shell or      (Actions: CI, desktop
    native window)        PWA on home screen)      zips, APK, iOS sim build)
```

## 0. Put it on GitHub (unlocks everything below)

GitHub CLI was installed on this machine and this folder is already a local
git repository with a first commit. Two ways to publish:

**Option A — GitHub CLI (one login, then two commands)**
```powershell
gh auth login            # interactive: choose GitHub.com → HTTPS → login with browser
gh repo create football-intelligence --public --source=. --remote=origin --push
```

**Option B — github.com in the browser**
1. Create an empty repo named `football-intelligence` at <https://github.com/new>
   (do **not** add a README/.gitignore — this repo already has everything).
2. Then:
```bash
git remote add origin https://github.com/<YOUR-USERNAME>/football-intelligence.git
git push -u origin main
```

> The local commit author is the machine's git identity (`Frostyrx3`). To change it: `git config user.name "..."` / `user.email "..."` then re-commit with `git commit --amend --no-edit --reset-author`.

### Deploy the web service free (needed by the mobile apps)
On <https://share.streamlit.io>: *New app* → pick your repo/branch →
**Main file path: `app.py`** → Advanced settings → Python version 3.12 → Deploy.
You get `https://<your-app>.streamlit.app`. Remember this URL — PC-less users,
Android and iOS all open it.

*Alternative:* run `python -m streamlit run app.py` on your own PC/VPS and use
that address (phone/tablet must be on the same network for a LAN address).

## 1. PC (Windows / macOS / Linux)

**Just run it**
```bash
pip install -r requirements.txt
python desktop/launcher.py        # native window if pywebview installed, else browser
python -m streamlit run app.py    # classic way
```

**Build a real app binary** (`.exe` / `.app` / Linux binary, no Python needed by the user)
```powershell
# Windows          (macOS/Linux: bash scripts/build_desktop.sh)
powershell -ExecutionPolicy Bypass -File scripts\build_desktop.ps1
```
Output: `dist/FootballIntelligence/` — zip the **whole folder** to share it.
Or skip local building: GitHub Actions *“Build desktop apps”* builds all three
OSes; push a tag like `v1.0.0` and the zips attach to a GitHub Release automatically.

## 2. Android

Prereqs: [Android Studio](https://developer.android.com/studio) with **JDK 21** (Capacitor 7 requires Java 21) + Android SDK platform 35.
```bash
cd mobile
npm install
$env:APP_URL="https://<your-app>.streamlit.app"   # PowerShell; macOS/Linux: export APP_URL=...
npx cap add android        # skip if android/ already exists
npx cap sync
npx cap open android       # opens Android Studio → Run ▶ on emulator/device
# …or headless build:
cd android && ./gradlew assembleDebug     # → app/build/outputs/apk/debug/app-debug.apk
```
**Play Store:** build a signed bundle (`./gradlew bundleRelease`) after creating
a keystore (Android Studio → *Build → Generate Signed App Bundle*), then upload
the `.aab` in [Play Console](https://play.google.com/console) (one-time $25 dev account).
Without `APP_URL`, users type the server URL into the app's start page once.

## 3. iOS

Prereqs: a **Mac** with Xcode (App Store) and a free Apple ID to run on your own
device; a paid Apple Developer membership ($99/yr) is required for TestFlight/App Store.
```bash
cd mobile
npm install
export APP_URL="https://<your-app>.streamlit.app"
npx cap add ios            # on the Mac
npx cap sync
npx cap open ios           # Xcode: pick your Team under Signing & Capabilities → Run ▶
```
The *Build iOS app* GitHub workflow produces an unsigned simulator build for
testing; signing for real devices/stores happens in Xcode (or with App Store
Connect certificates as repo secrets).

## 4. PWA shortcut (no stores, no Xcode/Android Studio)
Serve/deploy the service, open its URL in **Chrome (Android)** or **Safari (iOS)** →
*Add to Home Screen*. The `mobile/www` start page also works as an installable
PWA shell (`manifest.webmanifest` + icons + service worker) when hosted over HTTPS.

## 5. GitHub Actions in this repo
| Workflow | Trigger | Produces |
|---|---|---|
| `CI` | every push/PR | pytest (3.11/3.12) + headless UI smoke test |
| `Build desktop apps` | manual or tag `v*` | Windows/macOS/Linux app zips → Release on tags |
| `Build Android APK` | manual or tag `v*` | debug APK artifact → Release on tags |
| `Build iOS app` | manual | unsigned simulator `.app` (zip) |

Set the repo variable **Settings → Secrets and variables → Actions → Variables →
`APP_URL`** to your Streamlit URL so CI-built mobile apps open it directly.

## Notes & honest limits
- The mobile shells load the **deployed service over the internet** (or your LAN).
  There is no offline football-model engine on the phone — the start page caches
  only itself. Deploying the service (Streamlit Cloud is free) is the intended path.
- `capacitor.config.ts` uses appId `com.footballintelligence.app` — **change it
  before publishing** (store IDs are permanent).
- Desktop builds are ~large (Streamlit bundles its web assets) — that is normal.
- Demo data is synthetic; see `README.md` before quoting any numbers.
