"""Capture the web dashboard and API documentation screenshots used in docs/handover.

Needs a local RAGOH stack with DEMO data only (never point this at a live system with real
people's data): API on :8000 (uvicorn) and the dashboard on :5173 (vite dev server), seeded
with `python -m app.seed --demo`, plus a manager `mgr1` (created through the Users screen).
All demo accounts share the password given in RAGOH_DEMO_PASSWORD.

  RAGOH_DEMO_PASSWORD=... python tools/handover/screenshots.py

Writes docs/handover/screenshots/web/W##-*.jpg and api/A##-*.jpg and a captions.csv index.
Map tiles are replaced by a plain tile (no internet needed).
"""

from __future__ import annotations

import csv
import os
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "handover" / "screenshots"
WEB = "http://localhost:5173"
API = "http://localhost:8000"
PW = os.environ["RAGOH_DEMO_PASSWORD"]
DAY = os.environ.get("RAGOH_DEMO_DAY", "2026-12-08")
CAPTIONS: list[list[str]] = []
TILE = (
    (Path(__file__).with_name("blank_tile.png")).read_bytes()
    if (Path(__file__).with_name("blank_tile.png")).exists()
    else b""
)


def shot(
    page: Page, ref: str, name: str, caption: str, full: bool = False, folder: str = "web"
) -> None:
    (OUT / folder).mkdir(parents=True, exist_ok=True)
    fn = f"{ref}-{name}.jpg"
    page.screenshot(path=str(OUT / folder / fn), full_page=full, type="jpeg", quality=78)
    CAPTIONS.append([ref, f"{folder}/{fn}", caption])
    print(ref, caption)


def login(page: Page, user: str, password: str = PW) -> None:
    page.goto(WEB + "/")
    page.wait_for_timeout(600)
    if page.locator(".topbar").count():
        page.click("button:has-text('Sign out')")
        page.wait_for_timeout(600)
    page.fill("input:not([type=password])", user)
    page.fill("input[type=password]", password)
    page.click("form button")
    page.wait_for_timeout(1500)


def go(page: Page, path: str, wait: int = 2500) -> None:
    page.goto(WEB + path)
    page.wait_for_timeout(wait)


def main() -> None:
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path="/usr/bin/google-chrome",
            args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"],
        )
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        if TILE:
            page.route(
                "https://tile.openstreetmap.org/**",
                lambda r: r.fulfill(status=200, body=TILE, content_type="image/png"),
            )
        page.on("dialog", lambda d: d.dismiss())
        # /docs and /redoc load their scripts from cdn.jsdelivr.net. Without internet, point
        # RAGOH_HANDOVER_SWAGGER_DIR at unpacked `npm pack swagger-ui-dist@5 redoc@2` folders.
        assets = os.environ.get("RAGOH_HANDOVER_SWAGGER_DIR")
        if assets:

            def cdn(route):  # type: ignore[no-untyped-def]
                url = route.request.url
                if "swagger-ui-dist" in url:
                    f = Path(assets) / "swagger-ui-dist" / url.split("/")[-1]
                elif "redoc" in url:
                    f = Path(assets) / "redoc" / "bundles" / url.split("/")[-1]
                else:
                    return route.abort()
                ctype = "text/css" if f.suffix == ".css" else "application/javascript"
                return (
                    route.fulfill(status=200, body=f.read_bytes(), content_type=ctype)
                    if f.exists()
                    else route.abort()
                )

            page.route("https://cdn.jsdelivr.net/**", cdn)
            page.route("https://fastapi.tiangolo.com/**", lambda r: r.abort())

        # --- sign in ---------------------------------------------------------------------
        page.goto(WEB + "/")
        page.wait_for_timeout(1200)
        shot(page, "W01", "login", "Sign-in page (empty)")
        page.fill("input:not([type=password])", "admin")
        page.fill("input[type=password]", "wrong-password")
        page.click("form button")
        page.wait_for_timeout(1200)
        shot(page, "W02", "login-error", "Sign-in page after a wrong password")
        page.fill("input:not([type=password])", "col1")
        page.fill("input[type=password]", PW)
        page.click("form button")
        page.wait_for_timeout(2000)
        shot(
            page,
            "W03",
            "collector-on-web",
            "What a collector sees when signing in to the web dashboard",
        )

        # --- admin -----------------------------------------------------------------------
        login(page, "admin")
        go(page, "/live", 4000)
        shot(page, "W04", "live-map", "Live map (admin): collectors, points, status list")
        rows = page.locator("table.data tbody tr, .collector-row, aside li")
        if rows.count():
            rows.first.click()
            page.wait_for_timeout(1200)
            shot(page, "W05", "live-map-collector", "Live map with a collector selected")
        go(page, "/replay", 2500)
        shot(page, "W06", "replay-empty", "Route replay before choosing a collector")
        selects = page.locator("select")
        if selects.count():
            try:
                selects.first.select_option(index=1)
                dates = page.locator("input[type=date]")
                if dates.count():
                    dates.first.fill(DAY)
                page.wait_for_timeout(3500)
            except Exception as e:  # noqa: BLE001
                print("replay select failed", e)
        shot(page, "W07", "replay-day", f"Route replay of a collector's day ({DAY})", full=True)
        go(page, "/team", 3500)
        shot(
            page,
            "W08",
            "team-overview",
            "Team overview (date range, tiles, charts, collector table)",
            full=True,
        )
        go(page, "/assign", 4000)
        shot(page, "W09", "assign-points", "Assignments → Points tab")
        page.click("a:has-text('Work areas')")
        page.wait_for_timeout(1200)
        shot(page, "W10", "assign-work-areas", "Assignments → Work areas tab")
        go(page, "/data", 3500)
        shot(page, "W11", "data-summary", "Form data → Summary", full=True)
        page.click("a:has-text('Submissions')")
        page.wait_for_timeout(2000)
        shot(page, "W12", "data-submissions", "Form data → Submissions table and downloads")
        page.locator("table.data tbody tr").first.click()
        page.wait_for_timeout(600)
        shot(page, "W13", "data-submission-detail", "Form data → one submission opened")
        page.click(".drawer button:has-text('Close')")
        page.click("a:has-text('KPIs')")
        page.wait_for_timeout(1500)
        shot(page, "W14", "data-kpis", "Form data → KPIs")
        page.click("button:has-text('+ New KPI')")
        page.wait_for_timeout(1200)
        shot(page, "W15", "data-kpi-editor", "Form data → New KPI editor")
        page.click(".drawer button:has-text('Close')")
        page.click("a:has-text('Connect BI tools')")
        page.wait_for_timeout(1200)
        shot(
            page, "W16", "data-connect", "Form data → Connect BI tools (no token shown)", full=True
        )
        go(page, "/coverage", 3500)
        shot(page, "W17", "coverage", "Coverage by area and supervision coverage", full=True)
        go(page, "/flags", 3000)
        shot(page, "W18", "flags-list", "Flags inbox")
        first = page.locator("table.data tbody tr")
        if first.count():
            first.first.click()
            page.wait_for_timeout(1800)
            shot(page, "W19", "flag-detail", "A flag opened: evidence, history and actions")
        go(page, "/exports", 2000)
        shot(page, "W20", "exports", "Exports page")
        go(page, "/phones", 2500)
        shot(page, "W21", "phones", "Phones (devices): status, battery, block/erase")
        go(page, "/audit", 2500)
        shot(page, "W22", "audit-log", "Audit log")
        go(page, "/privacy", 1500)
        shot(page, "W23", "privacy", "Privacy notice page")
        go(page, "/integrations", 2500)
        shot(
            page,
            "W24",
            "integrations",
            "Integrations (admins): Elasticsearch, DHIS2, DIGIT HCM",
            full=True,
        )
        for i, (tab, cap) in enumerate(
            [
                ("projects", "Admin → Projects"),
                ("users", "Admin → Users"),
                ("teams", "Admin → Teams"),
                ("forms", "Admin → Forms"),
                ("places", "Admin → Areas & points"),
            ]
        ):
            go(page, f"/admin/{tab}", 3000)
            shot(page, f"W{25 + i * 2}", f"admin-{tab}", cap)
            opened = False
            for label in (
                "+ New project",
                "+ New user",
                "+ New team",
                "Upload",
                "+ New area",
                "Settings",
            ):
                btn = page.locator(f"button:has-text('{label}')")
                if btn.count():
                    try:
                        btn.first.click()
                        page.wait_for_timeout(1200)
                        opened = True
                        break
                    except Exception:  # noqa: BLE001
                        pass
            if not opened:
                row = page.locator("table.data tbody tr")
                if row.count():
                    row.first.click()
                    page.wait_for_timeout(1200)
            # Never show a password, even a suggested one that is not saved.
            page.evaluate("""() => document.querySelectorAll('.drawer label').forEach(l => {
                if (/password/i.test(l.textContent || '')) l.querySelectorAll('input').forEach(i => { i.value = '(hidden)'; });
            })""")
            shot(page, f"W{26 + i * 2}", f"admin-{tab}-detail", f"{cap}: form / details panel")
            page.keyboard.press("Escape")

        # --- other roles -----------------------------------------------------------------
        login(page, "sup1")
        go(page, "/live", 3500)
        shot(
            page,
            "W35",
            "supervisor-nav",
            "Supervisor view: no Audit log, Admin or Integrations in the menu",
        )
        go(page, "/admin/users", 2000)
        shot(
            page,
            "W36",
            "supervisor-admin-redirect",
            "Supervisor opening /admin is sent back to the live map",
        )
        login(page, "mgr1")
        go(page, "/admin/users", 3000)
        shot(page, "W37", "manager-users", "Manager view of Admin → Users (only their areas)")

        # --- API documentation (Swagger UI and ReDoc) --------------------------------------
        page.goto(API + "/docs")
        page.wait_for_timeout(3000)
        shot(
            page, "A01", "swagger-overview", "Swagger UI: endpoint groups", full=True, folder="api"
        )
        tags = page.locator(".opblock-tag-section")
        n = tags.count()
        for i in range(n):
            sec = tags.nth(i)
            name = sec.locator(".opblock-tag").inner_text().split("\n")[0].strip()
            ops = sec.locator(".opblock")
            if ops.count():
                ops.first.locator(".opblock-summary").click()
                page.wait_for_timeout(500)
                sec.scroll_into_view_if_needed()
                safe = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-")
                el = sec
                (OUT / "api").mkdir(parents=True, exist_ok=True)
                fn = f"A{i + 2:02d}-{safe}.jpg"
                el.screenshot(path=str(OUT / "api" / fn), type="jpeg", quality=78)
                CAPTIONS.append(
                    [
                        f"A{i + 2:02d}",
                        f"api/{fn}",
                        f"Swagger UI: '{name}' endpoints, first one expanded (parameters, body schema, responses)",
                    ]
                )
                print(fn)
                ops.first.locator(".opblock-summary").click()
        page.goto(API + "/docs#/default")
        page.wait_for_timeout(500)
        page.locator("section.models, .models").first.scroll_into_view_if_needed() if page.locator(
            "section.models"
        ).count() else None
        if page.locator("section.models").count():
            page.locator("section.models").first.screenshot(
                path=str(OUT / "api" / "A90-schemas.jpg"), type="jpeg", quality=78
            )
            CAPTIONS.append(
                ["A90", "api/A90-schemas.jpg", "Swagger UI: data schemas (models) list"]
            )
        page.goto(API + "/redoc")
        page.wait_for_timeout(4000)
        shot(page, "A91", "redoc", "ReDoc view of the same API", folder="api")
        b.close()

    with open(OUT / "captions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ref", "file", "caption"])
        w.writerows(CAPTIONS)


if __name__ == "__main__":
    main()
