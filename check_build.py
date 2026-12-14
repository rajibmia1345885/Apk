#!/usr/bin/env python3
import os, sys, zipfile

ZIP_PATH = "GOJO_SQUAD_OS_APK_FIXED.zip"

def main():
    if not os.path.exists(ZIP_PATH):
        print(f"[FAIL] {ZIP_PATH} not found")
        sys.exit(1)

    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        names = set(zf.namelist())

        for r in [
            ".github/workflows/build-apk.yml",
            "buildozer.spec",
            "app_src/IMG_1228.jpeg",
            "app_src/main.py",
            "app_src/_pydantic_fallback.py",
            "app_src/_android_safe_import.py",
        ]:
            assert r in names, f"Missing required file: {r}"
        print("[OK] Required project files & RAJIBXGLORY icon present")

        spec = zf.read("buildozer.spec").decode("utf-8")
        assert "icon.filename = %(source.dir)s/icon.png" in spec, "icon.filename not configured"
        assert "android.ndk = 25c" in spec, "android.ndk not pinned to 25c"
        assert "python3==3.11.9" in spec and "hostpython3==3.11.9" in spec, "Python 3.11.9 not pinned"
        print("[OK] buildozer.spec icon, NDK 25c, and Python 3.11.9 verified")

        wf = zf.read(".github/workflows/build-apk.yml").decode("utf-8")
        assert "JAVA_HOME=/usr/lib/jvm/temurin-17-jdk-amd64" in wf, "JAVA_HOME JDK 17 missing"
        assert 'echo "PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python" >> "$GITHUB_ENV"' in wf, "Unclosed quote or missing flag in workflow"
        assert "rm -rf .buildozer ~/.buildozer" in wf, "Clean build step missing"
        print("[OK] GitHub Actions workflow syntax, JDK 17, and clean build verified")

    print("[DONE] All pre-push checks passed!")

if __name__ == "__main__":
    main()
