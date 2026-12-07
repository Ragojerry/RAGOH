"""Admin screens: users, teams, campaigns, forms and imports."""

import json

from fastapi.testclient import TestClient

from app.seed_forms import household_survey
from tests.conftest import PASSWORD, auth

API = "/api/v1"


def test_users_list_includes_areas_and_teams(client: TestClient, world: dict) -> None:
    r = client.get(f"{API}/users", headers=auth(client, "admin"))
    assert r.status_code == 200
    by_name = {u["username"]: u for u in r.json()}
    assert by_name["manager_a"]["area_ids"] == [str(world["lga_a"].id)]
    assert by_name["col_a"]["team_ids"] == [str(world["team_a"].id)]


def test_manager_creates_collector_straight_into_team(client: TestClient, world: dict) -> None:
    h = auth(client, "manager_a")
    body = {
        "username": "col_team", "full_name": "In Team", "password": PASSWORD,
        "role": "collector", "team_id": str(world["team_a"].id),
    }  # fmt: skip
    r = client.post(f"{API}/users", json=body, headers=h)
    assert r.status_code == 201, r.text
    assert r.json()["team_ids"] == [str(world["team_a"].id)]
    # Still visible to the manager afterwards (via the team).
    assert "col_team" in {u["username"] for u in client.get(f"{API}/users", headers=h).json()}

    # A team in another area is refused.
    body = {**body, "username": "col_other", "team_id": str(world["team_b"].id)}
    assert client.post(f"{API}/users", json=body, headers=h).status_code == 404


def test_manager_cannot_pull_other_areas_staff_into_team(client: TestClient, world: dict) -> None:
    h = auth(client, "manager_a")
    r = client.post(
        f"{API}/teams/{world['team_a'].id}/members",
        json={"user_id": str(world["col_b"].id), "role_in_team": "collector"},
        headers=h,
    )
    assert r.status_code == 404
    # Admins can move anyone.
    r = client.post(
        f"{API}/teams/{world['team_a'].id}/members",
        json={"user_id": str(world["col_b"].id), "role_in_team": "collector"},
        headers=auth(client, "admin"),
    )
    assert r.status_code == 201


def test_password_reset_rules(client: TestClient, world: dict) -> None:
    h = auth(client, "manager_a")
    body = {"new_password": "AnotherPass123"}
    r = client.post(f"{API}/users/{world['col_a'].id}/reset-password", json=body, headers=h)
    assert r.status_code == 204
    # Not for staff outside the manager's area, nor for other managers/admins.
    r = client.post(f"{API}/users/{world['col_b'].id}/reset-password", json=body, headers=h)
    assert r.status_code == 404
    r = client.post(f"{API}/users/{world['manager_a'].id}/reset-password", json=body, headers=h)
    assert r.status_code == 403
    # Supervisors cannot reset passwords.
    r = client.post(
        f"{API}/users/{world['col_a'].id}/reset-password", json=body, headers=auth(client, "sup_a")
    )
    assert r.status_code == 403


def test_admin_cannot_disable_self(client: TestClient, world: dict) -> None:
    h = auth(client, "admin")
    r = client.patch(f"{API}/users/{world['admin'].id}", json={"status": "disabled"}, headers=h)
    assert r.status_code == 422


def test_team_rename_and_move(client: TestClient, world: dict) -> None:
    h = auth(client, "manager_a")
    tid = world["team_a"].id
    r = client.patch(
        f"{API}/teams/{tid}",
        json={"name": "Team Alpha", "admin_area_id": str(world["ward_a1"].id)},
        headers=h,
    )
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Team Alpha"
    assert r.json()["admin_area_id"] == str(world["ward_a1"].id)
    # Cannot move it out of their area.
    r = client.patch(
        f"{API}/teams/{tid}", json={"admin_area_id": str(world["lga_b"].id)}, headers=h
    )
    assert r.status_code == 404
    # Cannot edit a team in another area.
    r = client.patch(f"{API}/teams/{world['team_b'].id}", json={"name": "X"}, headers=h)
    assert r.status_code == 404


def test_campaign_edit_and_defaults(client: TestClient, world: dict) -> None:
    h = auth(client, "admin")
    cid = world["campaign"].id
    r = client.patch(
        f"{API}/campaigns/{cid}",
        json={"name": "Renamed", "start_date": "2026-12-01", "end_date": "2026-12-31"},
        headers=h,
    )
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Renamed"
    r = client.patch(f"{API}/campaigns/{cid}", json={"start_date": "2027-01-15"}, headers=h)
    assert r.status_code == 422
    assert (
        client.patch(
            f"{API}/campaigns/{cid}", json={"is_active": False}, headers=auth(client, "manager_a")
        ).status_code
        == 403
    )

    d = client.get(f"{API}/campaigns/config/defaults", headers=h).json()
    assert d["tracking"]["moving_interval_s"] > 0 and "integrations" in d
    d = client.get(f"{API}/campaigns/config/defaults", headers=auth(client, "manager_a")).json()
    assert "integrations" not in d


def test_form_check_publish_history_and_switch_off(client: TestClient, world: dict) -> None:
    h = auth(client, "admin")
    cid = str(world["campaign"].id)
    files = {"file": ("survey.xlsx", household_survey())}

    r = client.post(f"{API}/forms/check", data={"campaign_id": cid}, files=files, headers=h)
    assert r.status_code == 200, r.text
    check = r.json()
    assert check["ok"] and not check["exists"] and check["schema"]["fields"]
    assert client.get(f"{API}/forms/all", headers=h).json() == []  # nothing saved

    r = client.post(
        f"{API}/forms", data={"campaign_id": cid, "kind": "survey"}, files=files, headers=h
    )
    assert r.status_code == 201, r.text
    version_id = r.json()["version_id"]

    r = client.post(f"{API}/forms/check", data={"campaign_id": cid}, files=files, headers=h)
    assert r.json()["ok"] and r.json()["version_exists"]

    forms = client.get(f"{API}/forms/all", headers=h).json()
    assert len(forms) == 1 and forms[0]["is_active"] and len(forms[0]["versions"]) == 1
    v = client.get(f"{API}/forms/versions/{version_id}", headers=h).json()
    assert v["schema"]["id_string"] == forms[0]["id_string"]

    r = client.patch(f"{API}/forms/{forms[0]['form_id']}", json={"is_active": False}, headers=h)
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert client.get(f"{API}/forms", headers=h).json() == []  # phones no longer get it

    bad = {"file": ("bad.xlsx", b"not a workbook")}
    r = client.post(f"{API}/forms/check", data={"campaign_id": cid}, files=bad, headers=h)
    assert r.status_code == 200 and r.json()["ok"] is False and r.json()["error"]


def test_area_import_dry_run(client: TestClient, world: dict) -> None:
    h = auth(client, "admin")
    fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"code": "WARD-A2", "name": "Ward A2", "level": "ward",
                               "parent_code": "LGA-A"},
                "geometry": {"type": "Polygon", "coordinates": [[[7.25, 8.0], [7.5, 8.0],
                             [7.5, 8.5], [7.25, 8.5], [7.25, 8.0]]]},
            }
        ],
    }  # fmt: skip
    files = {"file": ("areas.geojson", json.dumps(fc).encode())}
    r = client.post(f"{API}/admin-areas/import", data={"dry_run": "true"}, files=files, headers=h)
    assert r.status_code == 200 and r.json()["created"] == 1
    codes = {a["code"] for a in client.get(f"{API}/admin-areas", headers=h).json()}
    assert "WARD-A2" not in codes
    r = client.post(f"{API}/admin-areas/import", files=files, headers=h)
    assert r.json()["created"] == 1
    codes = {a["code"] for a in client.get(f"{API}/admin-areas", headers=h).json()}
    assert "WARD-A2" in codes
