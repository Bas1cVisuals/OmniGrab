# Contributing to OmniGrab

Thanks for helping make **OmniGrab** better, faster, and safer!

## Ways to Contribute
- **Report bugs** or **request new features / site fixes** via [GitHub Issues](https://github.com/Bas1cVisuals/OmniGrab/issues).
- **Submit pull requests** for bug fixes, UI polish, documentation, or security hardening.
- **Star the repo** or **[support on Patreon](https://www.patreon.com/RiteshBera)** to keep development active.

## Local Setup

### Windows Desktop (`main.py` / `omnigrab/`)
```powershell
pip install -r requirements.txt
python main.py
```

### Android App (`android/`)
Open `android/` in **Android Studio** (JDK 17, Android SDK 35+), sync Gradle, and run the `app` configuration.

### Website (`docs/`)
Pure static HTML, CSS, and vanilla JavaScript — open `docs/index.html` locally or run any static server.

## Pull Request Guidelines
- Keep changes focused and minimal.
- Never bypass `security.py` / `SecurityGuard.kt` validation or reintroduce raw shell strings (`shell=True`).
- Avoid adding ads or telemetry inside the Windows or Android apps.
- Test syntax and UI rendering before opening a PR.
