# How to Install — All Platforms

**Download page (all versions):** https://github.com/Revis17/football-intelligence/releases/latest

---

## 🖥️ Windows
1. Download **`FootballIntelligence-windows-x64.zip`** from the link above.
2. Right-click the zip → **Extract All** → open the `FootballIntelligence` folder.
3. Double-click **`FootballIntelligence.exe`**.
4. If Windows SmartScreen appears (unsigned build): **More info → Run anyway**.
5. The app opens in its own window. No Python needed.

## 🍎 macOS
1. Download **`FootballIntelligence-macos.zip`** (from v1.0.1) → double-click to unzip.
   You get **`FootballIntelligence.app`**.
2. Drag `FootballIntelligence.app` into your **Applications** folder.
3. **First run only** (unsigned build, Gatekeeper warning): right-click the app →
   **Open** → **Open** again. Or in Terminal:
   `xattr -dr com.apple.quarantine /Applications/FootballIntelligence.app`
4. Double-click the app any time after that. No Python needed.
   (Older release: v1.0.0 macOS zip contains the raw binary folder instead of the .app.)

## 🐧 Linux
1. Download **`FootballIntelligence-linux-x64.tar.gz`**.
2. `tar -xzf FootballIntelligence-linux-x64.tar.gz`
3. `cd FootballIntelligence && chmod +x FootballIntelligence && ./FootballIntelligence`

## 📱 Android
1. On your phone open the [release page](https://github.com/Revis17/football-intelligence/releases/tag/v1.0.0).
2. Tap **`FootballIntelligence-debug.apk`** under Assets → wait for download.
3. Tap the file → **Settings → Allow installs from this source** → **Install**.
4. Open the app. It first asks for a server address: run the app on your PC
   (same Wi-Fi, `python -m streamlit run app.py`) and enter `http://<PC-IP>:8501`,
   or deploy free on share.streamlit.io and enter that https URL.

## 🍏 iPhone / iPad
Apple blocks installing iPhone apps from download links, so pick one:
- **Today, no Mac:** open the web version in Safari (deploy free at
  share.streamlit.io, or `http://<PC-IP>:8501` on your Wi-Fi) → **Share → Add to Home Screen**.
- **Real app:** on a Mac open Xcode → `mobile/ios` → sign in with Apple ID → Run on your iPhone.
  (The `-iOS-simulator.zip` release file is for the Mac simulator only.)

## 🐍 From source (any platform)
```bash
pip install -r requirements.txt
python -m streamlit run app.py     # macOS/Linux: python3 ...
```
Optional native window: `pip install pywebview` then `python desktop/launcher.py`.
