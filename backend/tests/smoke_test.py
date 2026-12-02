"""
End-to-end smoke test for AI SMART LOCAL AGENT.

Start the backend first:
    cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

Then run:
    cd backend && .venv/bin/python tests/smoke_test.py

Optional admin coverage:
    ADMIN_TEST_EMAIL=admin@example.com ADMIN_TEST_PASSWORD='strong-pass' \
        .venv/bin/python tests/smoke_test.py

This script never prints secrets, uses a unique synthetic account each run, and
checks auth, complaint workflows, GIS, AI, RBAC, error handling, persistence and
logout revocation.
"""

import os
from pathlib import Path
import re
import sqlite3
import sys
import time
from typing import Dict, Optional

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings, sqlite_file_path  # noqa: E402

BASE_URL = os.getenv("SMOKE_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
CATEGORIES = {
    "potholes", "garbage", "water_leakage", "drainage", "broken_streetlights", "other_civic"
}
STATUSES = {"submitted", "under_review", "verified", "in_progress", "resolved", "rejected"}
TRACKING_ID_PATTERN = re.compile(r"^BPL-\d{8}-[0-9A-F]{6}$")


def check(name: str, condition: bool, detail: str = "") -> bool:
    mark = "PASS" if condition else "FAIL"
    print("[{}] {}{}".format(mark, name, (" — " + detail) if detail and not condition else ""))
    return bool(condition)


def auth_headers(token: str) -> Dict[str, str]:
    return {"Authorization": "Bearer " + token}


def sqlite_path() -> Optional[Path]:
    """Return the configured SQLite file path, or None on non-SQLite setups."""
    return sqlite_file_path(settings.sql_database_url, BACKEND_DIR)


def main() -> int:
    results = []
    client = httpx.Client(base_url=BASE_URL, timeout=30.0)
    stamp = str(int(time.time()))
    email = "smoke+{}@example.invalid".format(stamp)
    password = "SmokeTest#{}".format(stamp)

    try:
        response = client.get("/api/health")
        health_ok = response.status_code == 200
        data = response.json() if health_ok else {}
        results.append(check("health endpoint", health_ok, str(response.status_code)))
        results.append(check("health reports complaint store", bool(data.get("complaint_store")), str(data)))
        results.append(check("health reports version", bool(data.get("version")), str(data)))
        results.append(check(
            "health reports municipal integration indicator",
            data.get("municipal_integration") in ("local_only", "awaiting_municipal_authorization", "connected"),
            str(data.get("municipal_integration")),
        ))
        print("   store={} mongo={} gemini_configured={}".format(
            data.get("complaint_store"), data.get("mongo_connected"), data.get("gemini_configured")
        ))

        response = client.get("/api/health/ready")
        results.append(check(
            "readiness probe",
            response.status_code == 200 and response.json().get("database") is True,
            response.text[:200],
        ))

        response = client.get("/api/municipal/status")
        municipal_ok = (
            response.status_code == 200
            and response.json().get("status") in ("local_only", "awaiting_municipal_authorization", "connected")
        )
        results.append(check("municipal status endpoint", municipal_ok, response.text[:200]))

        response = client.get("/api/municipal/categories")
        categories_ok = response.status_code == 200 and response.json().get("total") == 6
        results.append(check("six municipal categories exposed", categories_ok, response.text[:200]))

        response = client.get("/api/admin/stats")
        results.append(check("admin stats requires auth", response.status_code == 401, response.text[:200]))

        payload = {
            "email": email,
            "password": password,
            "full_name": "Smoke Test Citizen",
            "phone": "9000000000",
            "city": "Bhopal",
            "ward": "MP Nagar",
        }
        response = client.post("/api/auth/register", json=payload)
        registered = response.status_code in (200, 201)
        token = response.json().get("access_token") if registered else None
        results.append(check("citizen registration", registered and bool(token), response.text[:300]))

        if not token:
            return 1

        headers = auth_headers(token)

        response = client.post("/api/auth/register", json=payload)
        results.append(check("duplicate registration rejected", response.status_code == 400, response.text[:200]))

        response = client.post(
            "/api/auth/register",
            json={"email": "bad-email", "password": "short", "full_name": "X"},
        )
        body = response.json() if response.status_code != 200 else {}
        validation_ok = (
            response.status_code == 422
            and isinstance(body.get("detail"), str)
            and isinstance(body.get("errors"), list)
        )
        results.append(check("consistent validation errors", validation_ok, response.text[:250]))

        response = client.post(
            "/api/auth/login", json={"email": email, "password": "definitely-wrong"}
        )
        results.append(check("wrong password rejected", response.status_code == 401, response.text[:200]))

        response = client.get("/api/auth/me", headers=headers)
        me_ok = response.status_code == 200 and response.json().get("email") == email
        results.append(check("authenticated profile", me_ok, response.text[:300]))
        user_id = response.json().get("id") if me_ok else None

        response = client.patch("/api/auth/me", headers=headers, json={"ward": "New Market"})
        results.append(check(
            "profile update", response.status_code == 200 and response.json().get("ward") == "New Market",
            response.text[:200],
        ))

        response = client.get("/api/admin/stats", headers=headers)
        results.append(check("citizen cannot read admin stats", response.status_code == 403, response.text[:200]))
        response = client.get("/api/admin/users", headers=headers)
        results.append(check("citizen cannot list users", response.status_code == 403, response.text[:200]))

        response = client.post(
            "/api/municipal/complaints/BPL-MUNICIPAL-SMOKE/submit", headers=headers
        )
        results.append(check(
            "citizen cannot submit to municipality",
            response.status_code == 403,
            response.text[:200],
        ))

        response = client.post(
            "/api/complaints",
            headers=headers,
            json={
                "title": "Smoke test pothole near MP Nagar",
                "description": "Automated smoke test complaint with a deep pothole on the road.",
                "category": "potholes",
                "lat": 23.2332,
                "lng": 77.4343,
                "address": "MP Nagar Zone-I",
                "city": "Bhopal",
            },
        )
        created = response.status_code in (200, 201)
        complaint = response.json() if created else {}
        tracking_id = complaint.get("id") if created else None
        results.append(check("complaint creation", created and bool(tracking_id), response.text[:300]))
        results.append(check(
            "unique tracking ID format",
            bool(tracking_id and TRACKING_ID_PATTERN.match(tracking_id)),
            str(tracking_id),
        ))

        if tracking_id:
            response = client.get("/api/complaints/{}".format(tracking_id))
            results.append(check("complaint detail", response.status_code == 200, response.text[:200]))
            response = client.get("/api/complaints/{}/timeline".format(tracking_id))
            timeline_ok = (
                response.status_code == 200
                and isinstance(response.json().get("items", response.json()), list)
            )
            results.append(check("complaint timeline", timeline_ok, response.text[:200]))

            if data.get("complaint_store") == "sql" and sqlite_path() is not None:
                try:
                    connection = sqlite3.connect(str(sqlite_path()))
                    row = connection.execute(
                        "SELECT title FROM complaints WHERE id = ?", (tracking_id,)
                    ).fetchone()
                    connection.close()
                    results.append(check("database persistence", row is not None and row[0] == complaint.get("title")))
                except sqlite3.Error as exc:
                    results.append(check("database persistence", False, type(exc).__name__))

        response = client.get("/api/complaints/mine", headers=headers)
        mine_ok = response.status_code == 200
        payload = response.json() if mine_ok else {}
        items = payload.get("items", payload) if isinstance(payload, (dict, list)) else []
        results.append(check("my complaints", mine_ok and len(items) >= 1, response.text[:200]))

        response = client.get("/api/complaints", params={"city": "Bhopal", "limit": 10})
        results.append(check("complaint listing", response.status_code == 200, response.text[:200]))

        response = client.get("/api/gis/complaints", params={"city": "Bhopal"})
        gis_ok = response.status_code == 200 and response.json().get("type") == "FeatureCollection"
        results.append(check("GIS GeoJSON", gis_ok, response.text[:200]))

        response = client.get("/api/gis/stats", params={"city": "Bhopal"})
        results.append(check("GIS stats", response.status_code == 200, response.text[:200]))

        for lang, message in (
            ("en", "How do I report a broken streetlight in Bhopal?"),
            ("hi", "भोपाल में गड्ढे की शिकायत कैसे दर्ज करूँ?"),
        ):
            response = client.post(
                "/api/chat", json={"message": message, "lang": lang, "history": []}
            )
            chat_ok = response.status_code == 200 and bool(response.json().get("reply"))
            source = response.json().get("source") if chat_ok else "?"
            results.append(check("chat {} ({})".format(lang, source), chat_ok, response.text[:200]))

        response = client.post("/api/ai/classify", json={"text": "There is a pothole on the main road"})
        classify_ok = (
            response.status_code == 200 and response.json().get("category") in CATEGORIES
        )
        results.append(check("AI classify", classify_ok, response.text[:200]))

        response = client.get("/api/ai/status")
        results.append(check("AI status", response.status_code == 200, response.text[:200]))

        response = client.post(
            "/api/ai/duplicates",
            json={
                "title": "Pothole test",
                "description": "Deep pothole near MP Nagar",
                "lat": 23.2332,
                "lng": 77.4343,
            },
        )
        results.append(check("AI duplicate check", response.status_code == 200, response.text[:200]))

        admin_email = os.getenv("ADMIN_TEST_EMAIL")
        admin_password = os.getenv("ADMIN_TEST_PASSWORD")
        if admin_email and admin_password and tracking_id:
            response = client.post(
                "/api/auth/login", json={"email": admin_email, "password": admin_password}
            )
            admin_token = response.json().get("access_token") if response.status_code == 200 else None
            results.append(check("admin login", bool(admin_token), response.text[:200]))
            if admin_token:
                admin = auth_headers(admin_token)
                response = client.get("/api/admin/stats", headers=admin)
                stats_ok = response.status_code == 200
                if stats_ok:
                    stats = response.json()
                    stats_ok = (
                        "pending" in stats
                        and "resolved" in stats
                        and "by_category" in stats
                        and isinstance(stats.get("recent_complaints"), list)
                    )
                results.append(check("admin stats", stats_ok, response.text[:200]))

                response = client.get("/api/admin/complaints", headers=admin)
                results.append(check("admin complaint queue", response.status_code == 200, response.text[:200]))
                response = client.get("/api/admin/recent", headers=admin)
                results.append(check("admin recent complaints", response.status_code == 200, response.text[:200]))

                response = client.post("/api/admin/complaints/{}/verify".format(tracking_id), headers=admin)
                results.append(check("admin verify", response.status_code == 200, response.text[:200]))

                response = client.patch(
                    "/api/admin/complaints/{}/priority".format(tracking_id),
                    headers=admin,
                    json={"priority": "high"},
                )
                results.append(check("admin priority", response.status_code == 200, response.text[:200]))

                for status_value in ("under_review", "in_progress", "rejected"):
                    response = client.patch(
                        "/api/admin/complaints/{}/status".format(tracking_id),
                        headers=admin,
                        json={"status": status_value, "note": "Smoke test note"},
                    )
                    status_ok = response.status_code == 200 and response.json().get("status") == status_value
                    results.append(check("admin status {}".format(status_value), status_ok, response.text[:200]))

                response = client.post(
                    "/api/municipal/complaints/{}/submit".format(tracking_id), headers=admin
                )
                results.append(check(
                    "admin municipal submit blocked while local only",
                    response.status_code == 403,
                    response.text[:200],
                ))
                response = client.post(
                    "/api/municipal/complaints/{}/sync".format(tracking_id), headers=admin
                )
                results.append(check(
                    "admin municipal sync blocked while local only",
                    response.status_code == 403,
                    response.text[:200],
                ))

                response = client.get("/api/admin/users", headers=admin, params={"q": email})
                users_ok = response.status_code == 200 and response.json().get("total") == 1
                if users_ok:
                    users_ok = "password_hash" not in response.text
                results.append(check("admin user list (no hashes)", users_ok, response.text[:200]))

                if user_id and users_ok:
                    for role in ("admin", "citizen"):
                        response = client.patch(
                            "/api/admin/users/{}/role".format(user_id), headers=admin, json={"role": role}
                        )
                        role_ok = response.status_code == 200 and response.json().get("role") == role
                        results.append(check("admin role change to {}".format(role), role_ok, response.text[:200]))

                    response = client.patch(
                        "/api/admin/users/{}/active".format(user_id),
                        headers=admin,
                        json={"is_active": False},
                    )
                    results.append(check("admin deactivate user", response.status_code == 200, response.text[:200]))
                    response = client.get("/api/auth/me", headers=headers)
                    results.append(check("inactive token rejected", response.status_code == 403, response.text[:200]))
                    response = client.patch(
                        "/api/admin/users/{}/active".format(user_id),
                        headers=admin,
                        json={"is_active": True},
                    )
                    results.append(check("admin reactivate user", response.status_code == 200, response.text[:200]))
        else:
            print("SKIP admin checks — set ADMIN_TEST_EMAIL and ADMIN_TEST_PASSWORD to include them")

        # Logout revocation: a logged-out JWT must stop working immediately.
        response = client.post(
            "/api/auth/login", json={"email": email, "password": password}
        )
        fresh_token = response.json().get("access_token") if response.status_code == 200 else None
        results.append(check("re-login for logout test", bool(fresh_token), response.text[:200]))
        if fresh_token:
            response = client.post("/api/auth/logout", headers=auth_headers(fresh_token))
            results.append(check("logout endpoint", response.status_code == 200, response.text[:200]))
            response = client.get("/api/auth/me", headers=auth_headers(fresh_token))
            results.append(check("revoked token rejected", response.status_code == 401, response.text[:200]))
        else:
            response = client.post("/api/auth/logout")
            results.append(check("logout endpoint", response.status_code == 200, response.text[:200]))
    except httpx.HTTPError as exc:
        results.append(check("backend reachable", False, str(exc)))
    finally:
        client.close()

    passed = sum(results)
    print("\n{}/{} checks passed".format(passed, len(results)))
    return 0 if results and all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
