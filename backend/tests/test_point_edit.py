"""Adding, editing and removing single visit points from the dashboard."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Assignment, AssignmentStatus, VisitPoint
from tests.conftest import auth

API = "/api/v1"


def test_manager_adds_point_in_area_gets_auto_id_and_assigns(
    client: TestClient, world: dict, db: Session
) -> None:
    h = auth(client, "manager_a")
    body = {"campaign_id": str(world["campaign"].id), "name": "New house", "lat": 8.2, "lon": 7.1,
            "collector_id": str(world["col_a"].id)}  # fmt: skip
    r = client.post(f"{API}/visit-points", json=body, headers=h)
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["external_id"] == "PT-00001" and p["admin_area_id"] == str(world["ward_a1"].id)
    assert p["geofence_m"] > 0
    a = db.scalar(select(Assignment).where(Assignment.visit_point_id == p["id"]))
    assert a is not None and a.collector_id == world["col_a"].id
    # second point gets the next ID; duplicate explicit ID is refused
    r2 = client.post(f"{API}/visit-points", json={**body, "collector_id": None}, headers=h)
    assert r2.json()["external_id"] == "PT-00002"
    r3 = client.post(f"{API}/visit-points", json={**body, "external_id": "PT-00001"}, headers=h)
    assert r3.status_code == 409
    # outside the manager's area (LGA B) is refused
    r4 = client.post(f"{API}/visit-points", json={**body, "lon": 7.8}, headers=h)
    assert r4.status_code == 422


def test_supervisor_and_collector_cannot_add(client: TestClient, world: dict) -> None:
    body = {"campaign_id": str(world["campaign"].id), "name": "X", "lat": 8.2, "lon": 7.1}
    for who in ("sup_a", "col_a"):
        assert (
            client.post(f"{API}/visit-points", json=body, headers=auth(client, who)).status_code
            == 403
        )


def test_edit_and_move_point(client: TestClient, world: dict) -> None:
    h = auth(client, "admin")
    body = {"campaign_id": str(world["campaign"].id), "name": "Old", "lat": 8.2, "lon": 7.1}
    pid = client.post(f"{API}/visit-points", json=body, headers=h).json()["id"]
    r = client.patch(f"{API}/visit-points/{pid}",
                     json={"name": "Renamed", "type": "school", "lat": 8.6, "lon": 7.7}, headers=h)  # fmt: skip
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["name"] == "Renamed" and out["type"] == "school"
    assert out["admin_area_id"] == str(world["lga_b"].id) and abs(out["lon"] - 7.7) < 1e-9
    assert (
        client.patch(f"{API}/visit-points/{pid}", json={"lat": 8.1}, headers=h).status_code == 422
    )


def test_remove_points_keeps_ones_being_visited(
    client: TestClient, world: dict, db: Session
) -> None:
    h = auth(client, "admin")
    ids = []
    for i in range(3):
        body = {"campaign_id": str(world["campaign"].id), "name": f"P{i}", "lat": 8.2,
                "lon": 7.1 + i / 100, "collector_id": str(world["col_a"].id)}  # fmt: skip
        ids.append(client.post(f"{API}/visit-points", json=body, headers=h).json()["id"])
    busy = db.scalar(select(Assignment).where(Assignment.visit_point_id == ids[2]))
    assert busy is not None
    busy.status = AssignmentStatus.arrived
    db.flush()
    r = client.post(f"{API}/visit-points/delete", json={"visit_point_ids": ids}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["removed"] == 2 and len(r.json()["skipped"]) == 1
    gone = db.get(VisitPoint, ids[0])
    assert gone is not None and gone.deleted_at is not None
    assert db.scalar(select(Assignment).where(Assignment.visit_point_id == ids[0])) is None
    listed = client.get(f"{API}/visit-points", params={"campaign_id": str(world["campaign"].id)},
                        headers=h).json()["items"]  # fmt: skip
    assert {p["id"] for p in listed} == {ids[2]}
    # the phone no longer gets the removed points
    mine = client.get(f"{API}/me/assignments", headers=auth(client, "col_a")).json()
    assert {a["visit_point"]["id"] for a in mine} == {ids[2]}
    # an ID can be reused after removal
    again = {"campaign_id": str(world["campaign"].id), "name": "Back", "lat": 8.2, "lon": 7.1,
             "external_id": "PT-00001"}  # fmt: skip
    assert client.post(f"{API}/visit-points", json=again, headers=h).status_code == 201


def test_excel_template_round_trips(client: TestClient, world: dict) -> None:
    h = auth(client, "admin")
    r = client.get(f"{API}/visit-points/template.xlsx", headers=h)
    assert r.status_code == 200 and r.content[:2] == b"PK"
    files = {"file": ("points.xlsx", r.content, "application/octet-stream")}
    data = {"campaign_id": str(world["campaign"].id), "dry_run": "true"}
    rep = client.post(f"{API}/visit-points/import", files=files, data=data, headers=h)
    assert rep.status_code == 200, rep.text
    assert rep.json()["created"] == 1 and rep.json()["errors"] == []
