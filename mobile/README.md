# Football Intelligence — Mobile (Android / iOS)

Capacitor shell + installable PWA start page. One deployed Streamlit service
serves PC, Android and iOS.

## 1. Deploy the service first (free option)
Push the repo to GitHub, then deploy at <https://share.streamlit.io>
(main file: `app.py`) → you get `https://<your-app>.streamlit.app`.
Or run it on your own PC/VPS and use its LAN/public address.

## 2. Build the native shells
```bash
cd mobile
npm install
# optional but recommended: bake your server URL into the apps
#   PowerShell:  $env:APP_URL="https://<your-app>.streamlit.app"
#   macOS/Linux: APP_URL=https://<your-app>.streamlit.app
npm install -g @capacitor/cli   # or use npx cap ...
npx cap add android             # needs Android Studio/JDK 21 to *run*, not to scaffold
npx cap add ios                 # run this on a Mac (Xcode needed to build)
npx cap sync
```

- **Android**: `npx cap open android` → Android Studio → Run, or from CLI:
  `cd android && ./gradlew assembleDebug` → APK in `android/app/build/outputs/apk/debug/`.
  For Play Store: `assembleRelease`/`bundleRelease` with your signing keystore (see `../PLATFORMS.md`).
- **iOS**: `npx cap open ios` on a Mac → select your Apple Team under Signing → Run (Xcode).
- **PWA (no store needed)**: serve `www/` over HTTPS (or open the deployed URL in
  Chrome on Android / Safari on iOS) → “Add to Home Screen”.

Without `APP_URL` baked in, the start page asks the user for the server URL once
and remembers it on the device — ideal for personal installs/LAN use.

## Files
- `capacitor.config.ts` — appId `com.footballintelligence.app` (**change before publishing**), optional `server.url`
- `www/` — start page, PWA manifest, service worker, icons (regenerate: `python ../scripts/generate_app_icons.py`)
