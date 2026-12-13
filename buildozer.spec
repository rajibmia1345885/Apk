[app]

title = GOJO SQUAD OS
package.name = gojosquados
package.domain = org.gojo

source.dir = app_src
source.include_exts = py,png,jpg,jpeg,kv,atlas,json,html,js,css,ttf,txt,pb2
source.exclude_dirs = tests,bin,.buildozer,__pycache__,.git
source.exclude_patterns = license,*.pyc,*.pyo,*.spec,*.db,*.db-journal

version = 1.0
icon.filename = %(source.dir)s/IMG_1228.jpeg

# Pin python3==3.11.9 & hostpython3==3.11.9 so p4a does NOT pull Python 3.14.2
# (Python 3.12+ removed PyLongObject.ob_digit, breaking Cython/aiohttp C builds).
# psutil is omitted because web_server.py uses a native /proc/meminfo fallback.
requirements =
    python3==3.11.9,
    hostpython3==3.11.9,
    kivy,
    pyjnius,
    android,
    openssl,
    sqlite3,
    pycryptodome,
    colorama,
    protobuf==4.25.3,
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
    aiohttp==3.9.5,
    httpcore,
    httpx,
    requests,
    urllib3

orientation = portrait
fullscreen = 0

android.permissions = INTERNET,ACCESS_NETWORK_STATE,WAKE_LOCK

android.api = 33
android.minapi = 24
android.ndk = 25c
android.ndk_api = 24
android.accept_sdk_license = True

android.archs = arm64-v8a, armeabi-v7a

android.logcat_filters = *:S python:D

p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
