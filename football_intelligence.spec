# PyInstaller spec — builds the PC desktop app (Windows .exe / macOS .app / Linux folder).
# Build:  pyinstaller football_intelligence.spec --noconfirm
# Output: dist/FootballIntelligence/  (onedir mode is used because Streamlit
# ships many static files; onefile builds are unreliable for Streamlit.)
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = []
binaries = []
hiddenimports = []

for pkg in ["streamlit", "plotly", "matplotlib"]:
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

# our own packages (imported dynamically by the Streamlit app)
for pkg in ["models", "prediction", "data_collection", "analysis",
            "evaluation", "database", "dashboard"]:
    hiddenimports += collect_submodules(pkg)

# data the app may look for next to the executable / in the bundle
datas += [("app.py", ".")]
datas += [("data/raw/sample_synthetic_matches.csv", "data/raw")]
datas += [(".streamlit/config.toml", ".streamlit")]

a = Analysis(
    ["desktop/launcher.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports + ["webview"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FootballIntelligence",
    debug=False,
    strip=False,
    upx=False,
    console=True,          # keep console so users see the local URL / logs
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="FootballIntelligence",
)

# macOS: also wrap the onedir build into a proper FootballIntelligence.app
# bundle (drag to Applications, double-click to open). Windows/Linux ignore this.
import sys

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="FootballIntelligence.app",
        icon=None,
        bundle_identifier="com.footballintelligence.app",
        info_plist={
            "CFBundleDisplayName": "Football Intelligence",
            "CFBundleName": "FootballIntelligence",
            "NSHighResolutionCapable": "True",
            "NSPrincipalClass": "NSApplication",
        },
    )
