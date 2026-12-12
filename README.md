# GOJO SQUAD OS — Android APK

This folder turns the `web_server.py` dashboard (GOJO SQUAD OS) into a real
Android app: when you open the app, it starts the same FastAPI backend
(auth, client panel, admin panel, coupons, squad launch — everything that
was already in `web_server.py` / `squad_runner.py` / `db.py`) **inside the
phone**, then shows it in a full-screen WebView. No separate server needed.

## Why this can't be built right here

Building a real APK needs the Android SDK + NDK (Google's own toolchain),
which this chat's own sandbox cannot download (that network is blocked for
it). GitHub Actions runners have full internet access, so the included
workflow (`.github/workflows/build-apk.yml`) does the actual build there,
automatically, every time you push.

## How to get the APK (one-time setup)

1. Create a **new, empty GitHub repository** (public or private, either is
   fine — Actions works on both for a personal account).
2. Push everything in this folder to that repo's `main` branch:
   ```
   git init
   git add .
   git commit -m "Initial GOJO SQUAD OS Android app"
   git branch -M main
   git remote add origin https://github.com/<your-username>/<your-repo>.git
   git push -u origin main
   ```
3. Go to your repo on GitHub → the **Actions** tab. A workflow run called
   "Build GOJO SQUAD OS APK" starts automatically. First run takes roughly
   20–40 minutes (it downloads the Android SDK/NDK and compiles every
   Python dependency from scratch — later runs are faster because of
   caching).
4. When it finishes (green check), click into that run → under
   **Artifacts**, download `gojo-squad-os-apk`. Unzip it — that's your
   `.apk`. Copy it to your phone and install it (enable "install unknown
   apps" for whichever app you use to open the file).

## If the build fails (red X)

Open the failed run → the `Build debug APK` step → copy the error text near
the bottom (same way you've been sharing Railway/Render error logs) and
send it to me. This dependency stack (FastAPI + aiohttp + pycryptodome +
psutil, cross-compiled for Android) is complex enough that the **first**
build commonly needs one or two small `buildozer.spec` fixes — that's
normal, not a sign that something is broken beyond repair.

## What's inside

- `app_src/` — your original project, unchanged, **plus** one new file:
  `app_src/main.py`. That's the only new code. It:
  1. Starts `web_server:app` with `uvicorn`, bound to `127.0.0.1:8765`
     (not reachable from outside the phone).
  2. Opens a native Android `WebView` pointed at that local address.
- `buildozer.spec` — tells `python-for-android` which Python packages to
  cross-compile/bundle, and the Android permissions (just `INTERNET`,
  `ACCESS_NETWORK_STATE`, `WAKE_LOCK` — no camera/contacts/storage access).
- `.github/workflows/build-apk.yml` — the GitHub Actions build pipeline.

## Known risk areas (honest heads-up)

- **`br_worker.py`** spawns a separate Python *process* (stdin/JSON pipe)
  for isolated match workers. Spawning subprocesses from inside an Android
  app's own bundled Python usually works but is less reliable than on a
  normal Linux server — if squad launches fail specifically at that step,
  this is the first place to look.
- **aiohttp** is forced into pure-Python mode in the workflow (no
  `multidict`/`yarl`/`frozenlist` C accelerators) to avoid needing an NDK
  C-extension cross-compile for them. Functionally identical, just a bit
  slower — not noticeable for this use case.
- The debug APK this workflow produces is **unsigned for release** (fine
  for installing directly on your own phone via "unknown sources"; it is
  not what you'd upload to the Play Store without a few extra signing
  steps, which we can add later if you ever need that).
