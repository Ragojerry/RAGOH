"""Form data dashboard: summary, table, downloads, KPIs, API tokens and feeds."""

import base64
import csv
import io
import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.api.v1.forms import publish_form
from app.db.models import FormKind, Submission
from app.seed_forms import household_survey
from app.services.geo import point_wkt
from tests.conftest import auth

API = "/api/v1"
T0 = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


@pytest.fixture
def survey(world: dict, db: Session) -> dict:  # type: ignore[type-arg]
    """6 household submissions: 4 by col_a (team A), 2 by col_b (team B)."""
    form, fv, _ = publish_form(
        db, world["campaign"], FormKind.survey, household_survey(), "h.xlsx", None
    )
    answers = [
        ("col_a", {"consent": "yes", "respondent_sex": "female", "hh_size": 4, "under5": 1, "has_net": "yes"}),
        ("col_a", {"consent": "yes", "respondent_sex": "male", "hh_size": 6, "under5": 2, "has_net": "no"}),
        ("col_a", {"consent": "yes", "respondent_sex": "female", "hh_size": 2, "under5": 0, "has_net": "yes"}),
        ("col_a", {"consent": "no"}),
        ("col_b", {"consent": "yes", "respondent_sex": "female", "hh_size": 8, "under5": 3, "has_net": "yes"}),
        ("col_b", {"consent": "yes", "respondent_sex": "male", "hh_size": 5, "under5": 1, "has_net": "no"}),
    ]  # fmt: skip
    for i, (who, data) in enumerate(answers):
        t = T0 + timedelta(days=i % 2, minutes=i * 20)
        db.add(Submission(
            id=uuid.uuid4(), form_version_id=fv.id, user_id=world[who].id, started_at=t - timedelta(minutes=12),
            ended_at=t, duration_s=720, data=data, end_geom=point_wkt(7.1 + i / 100, 8.2),
        ))  # fmt: skip
    db.flush()
    return {**world, "form": form}


def test_summary_counts_and_question_breakdowns(client: TestClient, survey: dict) -> None:
    r = client.get(f"{API}/form-data/{survey['form'].id}/summary", headers=auth(client, "admin"))
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["total"] == 6 and s["collectors"] == 2 and len(s["by_day"]) == 2
    q = {x["name"]: x for x in s["questions"]}
    assert {c["value"]: c["count"] for c in q["consent"]["counts"]} == {"yes": 5, "no": 1}
    assert q["hh_size"]["stats"]["sum"] == 25 and q["hh_size"]["answered"] == 5
    assert {t["name"]: t["count"] for t in s["by_team"]} == {"Team A": 4, "Team B": 2}


def test_scope_and_filters(client: TestClient, survey: dict) -> None:
    fid = survey["form"].id
    sup = client.get(f"{API}/form-data/{fid}/summary", headers=auth(client, "sup_a")).json()
    assert sup["total"] == 4  # only team A
    flt = json.dumps([{"field": "hh_size", "op": "gte", "value": 5}])
    r = client.get(
        f"{API}/form-data/{fid}/submissions", params={"filters": flt}, headers=auth(client, "admin")
    )
    assert r.json()["total"] == 3
    r2 = client.get(f"{API}/form-data/{fid}/submissions", params={"q": "male", "limit": 2},
                    headers=auth(client, "admin")).json()  # fmt: skip
    assert r2["total"] == 5 and len(r2["items"]) == 2  # "female" contains "male"
    assert (
        client.get(f"{API}/form-data/{fid}/summary", headers=auth(client, "col_a")).status_code
        == 403
    )


def test_export_xlsx_with_labels_and_geojson(client: TestClient, survey: dict) -> None:
    fid = survey["form"].id
    r = client.get(f"{API}/form-data/{fid}/export", params={"format": "xlsx", "labels": "true"},
                   headers=auth(client, "admin"))  # fmt: skip
    assert r.status_code == 200
    ws = load_workbook(io.BytesIO(r.content)).active
    rows = list(ws.values)
    assert "Does the household agree to take part?" in rows[0] and len(rows) == 7
    assert "Yes" in rows[1] or "No" in rows[1]
    g = client.get(
        f"{API}/form-data/{fid}/export", params={"format": "geojson"}, headers=auth(client, "admin")
    )
    assert len(g.json()["features"]) == 6


def test_kpis_percent_and_sum_with_breakdown(client: TestClient, survey: dict) -> None:
    h = auth(client, "manager_a")
    pct = {"form_id": str(survey["form"].id), "name": "Households with a net", "agg": "percent",
           "filters": [{"field": "consent", "op": "eq", "value": "yes"}],
           "numerator": [{"field": "has_net", "op": "eq", "value": "yes"}], "target": 80, "unit": "%"}  # fmt: skip
    r = client.post(f"{API}/kpis", json=pct, headers=h)
    assert r.status_code == 201, r.text
    client.post(f"{API}/kpis", json={"form_id": str(survey["form"].id), "name": "Children under 5",
                                     "agg": "sum", "field": "under5", "breakdown": "collector"}, headers=h)  # fmt: skip
    vals = {
        v["name"]: v for v in client.get(f"{API}/kpis/values", headers=auth(client, "admin")).json()
    }
    net = vals["Households with a net"]
    assert net["value"] == 60.0 and net["n"] == 5 and net["status"] == "off_track"
    assert {b["group"]: b["value"] for b in net["breakdown"]} == {"Team A": 66.7, "Team B": 50.0}
    assert vals["Children under 5"]["value"] == 7
    # supervisor sees values for their team only but cannot change KPIs
    sv = {
        v["name"]: v for v in client.get(f"{API}/kpis/values", headers=auth(client, "sup_a")).json()
    }
    assert sv["Children under 5"]["value"] == 3
    assert client.post(f"{API}/kpis", json=pct, headers=auth(client, "sup_a")).status_code == 403
    bad = {**pct, "numerator": []}
    assert client.post(f"{API}/kpis", json=bad, headers=h).status_code == 422


def test_api_token_feeds_for_power_bi(client: TestClient, survey: dict) -> None:
    h = auth(client, "sup_a")
    made = client.post(f"{API}/api-tokens", json={"name": "Power BI"}, headers=h).json()
    tok = made["token"]
    assert (
        tok.startswith("rgh_")
        and "token" not in client.get(f"{API}/api-tokens", headers=h).json()[0]
    )
    fid = survey["form"].id
    # query parameter (Excel / Google Sheets)
    r = client.get(f"{API}/feeds/forms/{fid}.csv", params={"token": tok})
    assert r.status_code == 200
    assert len(list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))) == 5  # header + team A
    # Basic auth with the token as password (Power BI Web connector)
    basic = base64.b64encode(f"any:{tok}".encode()).decode()
    j = client.get(f"{API}/feeds/forms/{fid}.json", headers={"Authorization": f"Basic {basic}"})
    assert j.status_code == 200 and len(j.json()) == 4 and "collector" in j.json()[0]
    assert client.get(f"{API}/feeds/kpis.json", params={"token": tok}).status_code == 200
    # wrong / missing / revoked tokens
    assert (
        client.get(f"{API}/feeds/forms/{fid}.csv", params={"token": "rgh_nope"}).status_code == 401
    )
    assert client.get(f"{API}/feeds/forms/{fid}.csv").status_code == 401
    assert client.delete(f"{API}/api-tokens/{made['id']}", headers=h).status_code == 204
    assert client.get(f"{API}/feeds/forms/{fid}.csv", params={"token": tok}).status_code == 401
    # a session token is not a data token
    assert client.get(f"{API}/feeds/forms", headers=h).status_code == 401


def test_access_log_hides_tokens() -> None:
    import logging

    from app.core.logging import RedactTokens

    rec = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        '%s - "%s %s"',
        ("1.2.3.4", "GET", "/api/v1/feeds/kpis.csv?campaign_id=x&token=rgh_secret"),
        None,
    )  # noqa: E501
    RedactTokens().filter(rec)
    assert "rgh_secret" not in rec.getMessage() and "token=***" in rec.getMessage()
