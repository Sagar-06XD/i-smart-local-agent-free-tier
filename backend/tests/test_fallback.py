"""
Isolated production-behaviour test for Gemini failure fallback, security
headers, consistent errors and per-process rate limiting.

It starts a second, temporary backend process on a free port with an invalid
Gemini key and a throwaway SQLite database. It never touches the live database
and never prints credentials or connection strings.

Run from backend/:
    .venv/bin/python tests/test_fallback.py
    PYTHON_BIN=/path/to/python .venv/bin/python tests/test_fallback.py
"""

import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
PYTHON_BIN = os.getenv("PYTHON_BIN") or str(BACKEND_DIR / ".venv" / "bin" / "python")
RESULTS = []


def check(name: str, condition: bool, detail: str = "") -> bool:
    mark = "PASS" if condition else "FAIL"
    print("[{}] {}{}".format(mark, name, (" — " + detail) if detail and not condition else ""))
    RESULTS.append(bool(condition))
    return bool(condition)


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def wait_for_health(client: httpx.Client, deadline: float) -> bool:
    while time.monotonic() < deadline:
        try:
            if client.get("/api/health").status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        time.sleep(0.4)
    return False


def main() -> int:
    if not Path(PYTHON_BIN).is_file():
        print("[FAIL] Python interpreter not found at " + PYTHON_BIN)
        return 1

    port = free_port()
    with tempfile.TemporaryDirectory(prefix="smartagent-fallback-") as workdir:
        env = os.environ.copy()
        env.update(
            {
                "APP_ENV": "development",
                "DEBUG": "false",
                "GEMINI_API_KEY": "invalid-test-key-not-a-real-credential",
                "SQL_DATABASE_URL": "sqlite+aiosqlite:///" + str(Path(workdir) / "test.db"),
                "SEED_DEMO_DATA": "false",
                "RATE_LIMIT_ENABLED": "true",
                "AUTH_RATE_LIMIT_PER_MINUTE": "3",
                "CHAT_RATE_LIMIT_PER_MINUTE": "5",
                "ALLOWED_ORIGINS": "http://127.0.0.1:{}".format(port),
            }
        )
        command = [
            PYTHON_BIN, "-m", "uvicorn", "app.main:app",
            "--host", "127.0.0.1", "--port", str(port), "--no-access-log",
        ]
        process = subprocess.Popen(
            command,
            cwd=str(BACKEND_DIR),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        client = httpx.Client(
            base_url="http://127.0.0.1:{}".format(port),
            timeout=15.0,
            headers={"Origin": "http://127.0.0.1:{}".format(port)},
        )
        try:
            if not check("fallback server started", wait_for_health(client, time.monotonic() + 30)):
                return 1

            response = client.get("/api/health")
            health = response.json() if response.status_code == 200 else {}
            check(
                "health reports Gemini state without key",
                isinstance(health.get("gemini_configured"), bool)
                and "GEMINI_API_KEY" not in response.text
                and "invalid-test-key" not in response.text,
                response.text[:200],
            )
            check("health includes request ID", bool(response.headers.get("X-Request-ID")))
            check(
                "security headers present",
                response.headers.get("X-Content-Type-Options") == "nosniff"
                and response.headers.get("X-Frame-Options") == "DENY",
            )
            check(
                "CORS header present",
                response.headers.get("Access-Control-Allow-Origin")
                == "http://127.0.0.1:{}".format(port),
            )

            for lang, message, expected_category in (
                ("en", "There is a big pothole on the main road.", "potholes"),
                ("hi", "मुख्य सड़क पर बड़ा गड्ढा है, कृपया देखें।", "potholes"),
            ):
                response = client.post(
                    "/api/chat", json={"message": message, "lang": lang, "history": []}
                )
                payload = response.json() if response.status_code == 200 else {}
                ok = (
                    response.status_code == 200
                    and payload.get("source") == "local"
                    and bool(payload.get("reply"))
                    and payload.get("category") == expected_category
                )
                check("local fallback chat ({})".format(lang), ok, response.text[:200])

            response = client.post("/api/ai/classify", json={"text": "garbage piling up near the market"})
            payload = response.json() if response.status_code == 200 else {}
            check(
                "local fallback classify",
                response.status_code == 200
                and payload.get("source") == "local_nlp"
                and payload.get("category") in CATEGORIES,
                response.text[:200],
            )

            response = client.get("/api/does-not-exist")
            payload = response.json() if response.status_code != 200 else {}
            check(
                "404 uses consistent error shape",
                response.status_code == 404 and isinstance(payload.get("detail"), str),
                response.text[:200],
            )

            statuses = []
            for _ in range(4):
                response = client.post(
                    "/api/auth/login",
                    json={"email": "nobody@example.invalid", "password": "not-a-real-password"},
                )
                statuses.append(response.status_code)
            last = client.post(
                "/api/auth/login",
                json={"email": "nobody@example.invalid", "password": "not-a-real-password"},
            )
            check(
                "auth rate limit returns 429",
                statuses[:3] == [401, 401, 401] and statuses[3] == 429,
                str(statuses),
            )
            check(
                "rate-limit response includes CORS header",
                last.status_code == 429
                and last.headers.get("Access-Control-Allow-Origin")
                == "http://127.0.0.1:{}".format(port),
                str(last.status_code),
            )
        except httpx.HTTPError as exc:
            check("fallback test client", False, type(exc).__name__)
        finally:
            client.close()
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)

    passed = sum(RESULTS)
    print("\n{}/{} checks passed".format(passed, len(RESULTS)))
    return 0 if RESULTS and all(RESULTS) else 1


CATEGORIES = {
    "potholes", "garbage", "water_leakage", "drainage", "broken_streetlights"
}

if __name__ == "__main__":
    sys.exit(main())
