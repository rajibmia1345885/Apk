"""
GOJO SQUAD OS — Android app entrypoint.

What this does:
  1. Starts the existing FastAPI dashboard (web_server:app) with uvicorn,
     bound to 127.0.0.1 only (never exposed outside the phone).
  2. Opens a native Android WebView pointing at that local server, so the
     phone shows the exact same dashboard (static/index.html + all the
     /api/* routes) that used to run on a remote host.
  3. On anything other than Android (desktop test run), it just prints the
     local URL instead of opening a WebView, since there is nothing to embed
     a WebView into outside the Android runtime.

Nothing about web_server.py / db.py / squad_runner.py / br_engine.py was
changed for this — they already do `os.chdir(ROOT)` relative to their own
file location, so they work unmodified from inside the packaged app.
"""

import os
import sys
import threading
import time
import traceback

from pathlib import Path

os.environ.setdefault('PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION', 'python')
try:
    from _android_safe_import import install_import_guard as _install_safe_import
    _install_safe_import()
except Exception:
    pass

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from kivy.app import App
from kivy.utils import platform
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.clock import Clock

HOST = "127.0.0.1"
PORT = 8765
BASE_URL = f"http://{HOST}:{PORT}/"

_server_started = threading.Event()
_server_error = {"exc": None}


def _run_server():
    """Runs the existing FastAPI app in-process with uvicorn (asyncio loop,
    no uvloop/httptools — those don't build on Android)."""
    try:
        import uvicorn

        # web_server.py does `import db` / `import squad_runner` at module
        # load time, which is exactly what used to happen when this ran as
        # a normal server — unchanged here.
        import web_server

        config = uvicorn.Config(
            app=web_server.app,
            host=HOST,
            port=PORT,
            loop="asyncio",
            http="h11",
            lifespan="on",
            log_level="info",
        )
        server = uvicorn.Server(config)
        _server_started.set()
        server.run()
    except Exception as exc:  # noqa: BLE001
        _server_error["exc"] = exc
        traceback.print_exc()
        _server_started.set()


class StatusLabel(Label):
    pass


class GojoApp(App):
    title = "GOJO SQUAD OS"
    webview_shown = False

    def build(self):
        root = BoxLayout(orientation="vertical", padding=24, spacing=12)
        self.status = StatusLabel(text="Starting GOJO SQUAD OS...")
        root.add_widget(self.status)

        t = threading.Thread(target=_run_server, daemon=True)
        t.start()

        Clock.schedule_interval(self._poll_server, 0.3)
        return root

    def _poll_server(self, dt):
        if not _server_started.is_set():
            return

        if _server_error["exc"] is not None:
            self.status.text = (
                "Failed to start local server:\n"
                f"{_server_error['exc']}\n\n"
                "Check adb logcat for the full traceback."
            )
            return False

        if self.webview_shown:
            return False

        self.webview_shown = True
        self.status.text = f"Running at {BASE_URL}\nOpening dashboard..."

        if platform == "android":
            Clock.schedule_once(lambda *_: self._open_android_webview(), 0.5)
        else:
            self.status.text = (
                f"Local server running at {BASE_URL}\n"
                "(Desktop test run — open that URL in a browser;\n"
                "the native WebView only opens inside the Android app.)"
            )
        return False

    def _open_android_webview(self):
        from jnius import autoclass, cast

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        WebView = autoclass("android.webkit.WebView")
        WebViewClient = autoclass("android.webkit.WebViewClient")
        WebChromeClient = autoclass("android.webkit.WebChromeClient")
        LayoutParams = autoclass("android.view.ViewGroup$LayoutParams")

        activity = PythonActivity.mActivity

        def _create_and_load(*_):
            webview = WebView(activity)
            settings = webview.getSettings()
            settings.setJavaScriptEnabled(True)
            settings.setDomStorageEnabled(True)
            settings.setDatabaseEnabled(True)
            settings.setAllowFileAccess(True)
            settings.setMediaPlaybackRequiresUserGesture(False)
            webview.setWebViewClient(WebViewClient())
            webview.setWebChromeClient(WebChromeClient())
            webview.loadUrl(BASE_URL)
            activity.setContentView(
                webview,
                LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT),
            )

        activity.runOnUiThread(_create_and_load)

    def on_stop(self):
        # uvicorn's server thread is a daemon thread; it dies with the process.
        return True


if __name__ == "__main__":
    GojoApp().run()
