[app]

title = GOJO SQUAD OS
package.name = gojosquados
package.domain = org.gojo

source.dir = app_src
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,html,js,css,ttf,txt,pb2
source.exclude_dirs = tests,bin,.buildozer,__pycache__,.git
source.exclude_patterns = license,*.pyc,*.pyo,*.spec,*.db,*.db-journal

version = 1.0

# Keep this list explicit (rather than relying on automatic dependency
# resolution) because several of these pull in C-extension sub-dependencies
# (multidict, yarl, frozenlist for aiohttp; pydantic-core for pydantic) that
# either need a matching recipe or must be forced into their pure-Python
# fallback mode (done via env vars in the GitHub Actions workflow).
requirements =
    python3==3.11.9,
    hostpython3==3.11.9,
    kivy,
    pyjnius,
    android,
    openssl,
    sqlite3,
    pycryptodome,
    psutil,
    protobuf,
    protobuf-decoder,
    google-play-scraper,
    fastapi==0.95.2,
    starlette==0.27.0,
    pydantic==1.10.13,
    uvicorn==0.22.0,
    h11,
    click,
    anyio,
    sniffio,
    typing_extensions,
    certifi,
    idna,
    charset_normalizer,
    attrs,
    multidict,
    yarl,
    frozenlist,
    aiosignal,
    async_timeout,
    aiohttp,
    httpcore,
    httpx,
    requests,
    urllib3

orientation = portrait
fullscreen = 0

android.permissions = INTERNET,ACCESS_NETWORK_STATE,WAKE_LOCK

# API 33 is current at time of writing; bump if Play requires a newer target
# later — this only changes which Android version the app *targets*, not
# which versions it can install on (minapi still governs that).
android.api = 33
android.minapi = 24
android.ndk_api = 24

android.archs = arm64-v8a, armeabi-v7a

# uvicorn/fastapi print a lot at startup; keep logcat usable
android.logcat_filters = *:S python:D

p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
