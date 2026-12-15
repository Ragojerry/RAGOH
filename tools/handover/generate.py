"""Generate the handover reference files from the code itself (not from prose).

Writes into docs/handover/reference/:
  openapi.yaml                OpenAPI 3 spec exported from the FastAPI app
  api_inventory.csv           one row per endpoint: method, path, module, function, auth, roles…
  data_dictionary.csv / .md   every table and column (types, keys, defaults, code comments)
  database_objects.csv        indexes, foreign keys, unique/check constraints, triggers, views
  erd.md                      Mermaid entity-relationship diagram (keys and relations)
  dependencies.csv            Python (uv.lock), JavaScript (pnpm-lock), container images, CI actions
  configuration.csv           env vars (RAGOH_*), Parameter Store names, GitHub vars/secrets used
  campaign_config_defaults.csv every per-project tunable with its default

Run from the repo root, with a PostgreSQL database migrated to head (schema only is enough):
  cd backend && uv sync && cd ..
  RAGOH_DATABASE_URL=postgresql+psycopg://ragoh:ragoh@localhost:5432/ragoh \
    backend/.venv/bin/python tools/handover/generate.py
Optional: RAGOH_HANDOVER_SAMPLE_DB=<url of a DEMO database> adds an example value per column
(columns that look secret — hashes, tokens, keys, passwords — are never sampled).
Read-only: it never writes to any database.
"""

from __future__ import annotations

import ast
import csv
import importlib
import inspect
import json
import os
import pkgutil
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "handover" / "reference"
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("RAGOH_DATABASE_URL", "postgresql+psycopg://ragoh:ragoh@localhost:5432/ragoh")

SECRET_LIKE = re.compile(r"hash|token|secret|password|passwd|key|salt|private", re.IGNORECASE)


def write_csv(name: str, header: list[str], rows: list[list[Any]]) -> None:
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {name}: {len(rows)} rows")


# --- API -------------------------------------------------------------------------------------
def api() -> None:
    import yaml
    from app.main import app
    from fastapi.routing import APIRoute

    spec = app.openapi()
    (OUT / "openapi.yaml").write_text(
        "# Generated from the FastAPI app by tools/handover/generate.py. Do not edit by hand.\n"
        + yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=100),
        encoding="utf-8",
    )
    print(f"  openapi.yaml: {sum(len(v) for v in spec['paths'].values())} operations")

    import app.api.v1 as pkg

    def roles_of(route: APIRoute) -> tuple[str, list[str]]:
        names: list[str] = []
        roles: set[str] = set()

        def walk(dep: Any) -> None:
            for d in dep.dependencies:
                call = d.call
                qn = getattr(call, "__qualname__", "")
                names.append(qn)
                if qn.startswith("require_roles") and getattr(call, "__closure__", None):
                    for cell in call.__closure__:
                        val = cell.cell_contents
                        if isinstance(val, tuple):
                            roles.update(str(r.value if hasattr(r, "value") else r) for r in val)
                walk(d)

        walk(route.dependant)
        if any(n == "token_user" for n in names):
            return "Data token (rgh_…) via ?token=, Basic or Bearer", sorted(roles) or [
                "admin",
                "manager",
                "supervisor",
            ]
        if any(n == "get_current_user" for n in names):
            return "Bearer access token (JWT)", sorted(roles) or ["any signed-in user"]
        return "none (public)", []

    rows = []
    for mod in pkgutil.iter_modules(pkg.__path__):
        m = importlib.import_module(f"app.api.v1.{mod.name}")
        router = getattr(m, "router", None)
        if router is None:
            continue
        for r in router.routes:
            if not isinstance(r, APIRoute):
                continue
            auth, roles = roles_of(r)
            src = inspect.getsource(r.endpoint)
            extra = []
            if (
                re.search(r"HTTP_403_FORBIDDEN|HTTPException\(\s*403", src)
                or "_require_planner" in src
            ):
                extra.append("can also return 403 from checks inside the function")
            if (
                "visible_team_ids" in src
                or "area_filter" in src
                or "_scoped" in src
                or "scope" in src
            ):
                extra.append("geographic/team scope applied")
            params = r.dependant
            path_p = [p.name for p in params.path_params]
            query_p = [p.name for p in params.query_params]

            def flat(dep: Any, acc: list[str]) -> list[str]:
                for d in dep.dependencies:
                    acc.extend(p.name for p in d.query_params)
                    flat(d, acc)
                return acc

            query_p += [q for q in flat(params, []) if q not in query_p and q != "token"]
            body = [p.name for p in params.body_params]
            body_t = ", ".join(
                getattr(p.field_info.annotation, "__name__", str(p.field_info.annotation))
                if hasattr(p, "field_info")
                else p.name
                for p in params.body_params
            )
            resp = (
                getattr(r.response_model, "__name__", str(r.response_model))
                if r.response_model
                else ""
            )
            doc = (inspect.getdoc(r.endpoint) or "").split("\n")[0]
            line = inspect.getsourcelines(r.endpoint)[1]
            for method in sorted(r.methods - {"HEAD", "OPTIONS"}):
                rows.append(
                    [
                        (r.tags or [""])[0],
                        method,
                        "/api/v1" + r.path if not r.path.startswith("/api/v1") else r.path,
                        f"backend/app/api/v1/{mod.name}.py:{line}",
                        r.endpoint.__name__,
                        doc,
                        auth,
                        ", ".join(roles),
                        "; ".join(extra),
                        ", ".join(path_p),
                        ", ".join(query_p),
                        body_t or ", ".join(body),
                        resp,
                        r.status_code or 200,
                    ]
                )
    for path, fn in (("/health", "health"), ("/version", "version")):
        rows.append(
            [
                "system",
                "GET",
                path,
                "backend/app/main.py",
                fn,
                "Liveness (DB ping) / build version",
                "none (public)",
                "",
                "",
                "",
                "",
                "",
                "",
                200,
            ]
        )
    rows.sort(key=lambda x: (x[0], x[2], x[1]))
    api_reference(spec, {(r[1], r[2]): r for r in rows})
    write_csv(
        "api_inventory.csv",
        [
            "module",
            "method",
            "path",
            "source",
            "function",
            "summary",
            "authentication",
            "roles",
            "notes",
            "path_params",
            "query_params",
            "request_body",
            "response_model",
            "success_status",
        ],
        rows,
    )


def api_reference(spec: dict[str, Any], inv: dict[tuple[str, str], list[Any]]) -> None:
    """Markdown reference of every operation: parameters, body fields, responses (from OpenAPI)."""
    schemas = spec.get("components", {}).get("schemas", {})

    def resolve(sch: dict[str, Any]) -> dict[str, Any]:
        while "$ref" in sch:
            sch = schemas[sch["$ref"].split("/")[-1]]
        return sch

    def typ(sch: dict[str, Any]) -> str:
        if "$ref" in sch:
            return sch["$ref"].split("/")[-1]
        if "anyOf" in sch:
            return " or ".join(typ(x) for x in sch["anyOf"])
        t = sch.get("type", "object")
        if t == "array":
            return f"array of {typ(sch.get('items', {}))}"
        if "enum" in sch:
            return f"{t} ({'/'.join(map(str, sch['enum']))})"
        fmt = sch.get("format")
        return f"{t}" + (f" ({fmt})" if fmt else "")

    def rules(sch: dict[str, Any]) -> str:
        keys = [
            "minLength",
            "maxLength",
            "minimum",
            "maximum",
            "exclusiveMinimum",
            "pattern",
            "maxItems",
            "minItems",
            "default",
        ]
        out = [f"{k}={sch[k]}" for k in keys if k in sch]
        for alt in sch.get("anyOf", []):
            out += [f"{k}={alt[k]}" for k in keys if k in alt]
        return ", ".join(out)

    def fields(sch: dict[str, Any], depth: int = 0) -> list[str]:
        sch = resolve(sch)
        if sch.get("type") == "array":
            return fields(sch.get("items", {}), depth)
        req = set(sch.get("required", []))
        lines = []
        for name, prop in (sch.get("properties") or {}).items():
            desc = (
                (prop.get("description") or resolve(prop).get("description") or "")
                .replace("\n", " ")
                .replace("|", "/")
            )
            lines.append(
                f"| {'&nbsp;&nbsp;' * depth}`{name}` | {typ(prop)} | {'yes' if name in req else 'no'} | {rules(prop)} | {desc[:120]} |"
            )
        return lines

    md = [
        "# API reference (generated)",
        "",
        "Generated from the running FastAPI application by `tools/handover/generate.py`. "
        "For every operation: authentication, roles, parameters, request fields (type, required, validation) "
        "and response fields per status code. Schemas named here are defined in `openapi.yaml` (components/schemas). "
        'Errors use the body `{"detail": "message"}` (or a list of field errors for 422). '
        "See Document 06 for conventions, examples, database operations and related screens.",
        "",
    ]
    by_tag: dict[str, list[tuple[str, str, dict[str, Any]]]] = {}
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            by_tag.setdefault((op.get("tags") or ["other"])[0], []).append(
                (method.upper(), path, op)
            )
    for tag in sorted(by_tag):
        md += [f"## {tag}", ""]
        for method, path, op in sorted(by_tag[tag], key=lambda x: (x[1], x[0])):
            row = inv.get((method, path))
            md += [f"### {method} `{path}`", ""]
            if op.get("summary"):
                md.append(
                    f"**{op['summary']}**"
                    + (f" — {' '.join(op['description'].split())}" if op.get("description") else "")
                )
                md.append("")
            if row:
                md.append(f"- Source: `{row[3]}` (`{row[4]}`)")
                md.append(f"- Authentication: {row[6]}" + (f" · Roles: {row[7]}" if row[7] else ""))
                if row[8]:
                    md.append(f"- Notes: {row[8]}")
            params = op.get("parameters", [])
            if params:
                md += [
                    "",
                    "| Parameter | In | Type | Required | Rules | Description |",
                    "|---|---|---|---|---|---|",
                ]
                for prm in params:
                    sch = prm.get("schema", {})
                    md.append(
                        f"| `{prm['name']}` | {prm['in']} | {typ(sch)} | {'yes' if prm.get('required') else 'no'} | {rules(sch)} | {(prm.get('description') or '').replace('|', '/')} |"
                    )
            body = op.get("requestBody")
            if body:
                for ctype, c in body.get("content", {}).items():
                    sch = c.get("schema", {})
                    md += [
                        "",
                        f"Request body (`{ctype}`, {'required' if body.get('required') else 'optional'}): **{typ(sch)}**",
                        "",
                    ]
                    fl = fields(sch)
                    if fl:
                        md += [
                            "| Field | Type | Required | Rules | Description |",
                            "|---|---|---|---|---|",
                            *fl,
                        ]
            md += ["", "| Status | Meaning | Body |", "|---|---|---|"]
            for code, resp in op.get("responses", {}).items():
                c = resp.get("content", {})
                sch = next(iter(c.values()), {}).get("schema", {}) if c else {}
                md.append(
                    f"| {code} | {resp.get('description', '')} | {typ(sch) if sch else '—'} |"
                )
            if row and row[6] != "none (public)":
                md.append("| 401 | Not authenticated / invalid token | `{detail}` |")
            if row and row[7] and row[7] != "any signed-in user":
                md.append("| 403 | Not allowed for your role | `{detail}` |")
            md.append("")
    md += ["## Schemas", "", "Fields of every request/response schema:", ""]
    for name in sorted(schemas):
        fl = fields({"$ref": f"#/components/schemas/{name}"})
        if fl:
            md += [
                f"### {name}",
                "",
                "| Field | Type | Required | Rules | Description |",
                "|---|---|---|---|---|",
                *fl,
                "",
            ]
    (OUT / "api_reference.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(
        f"  api_reference.md: {sum(len(v) for v in by_tag.values())} operations, {len(schemas)} schemas"
    )


# --- database --------------------------------------------------------------------------------
def column_comments() -> dict[tuple[str, str], str]:
    """Trailing `# comment` (or the comment line just above) on each mapped column in models.py."""
    src = (ROOT / "backend/app/db/models.py").read_text(encoding="utf-8")
    lines = src.splitlines()
    tree = ast.parse(src)
    out: dict[tuple[str, str], str] = {}
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        table = None
        for st in cls.body:
            if isinstance(st, ast.Assign) and getattr(st.targets[0], "id", "") == "__tablename__":
                table = ast.literal_eval(st.value)
        if not table:
            continue
        doc = ast.get_docstring(cls)
        if doc:
            out[(table, "")] = " ".join(doc.split())
        for st in cls.body:
            if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                text = lines[st.lineno - 1]
                note = ""
                if "#" in text:
                    note = text.split("#", 1)[1].strip()
                elif st.lineno >= 2 and lines[st.lineno - 2].strip().startswith("#"):
                    note = lines[st.lineno - 2].strip().lstrip("# ").strip()
                if note:
                    out[(table, st.target.id)] = note
    return out


def database() -> None:
    import sqlalchemy as sa
    from app.db.models import Base

    eng = sa.create_engine(os.environ["RAGOH_DATABASE_URL"])
    insp = sa.inspect(eng)
    notes = column_comments()
    import yaml

    extra = yaml.safe_load(
        (Path(__file__).with_name("column_descriptions.yaml")).read_text(encoding="utf-8")
    )
    for tbl, text in (extra.pop("_tables", {}) or {}).items():
        notes[(tbl, "")] = text
    for tbl, cols in extra.items():
        for col, text in (cols or {}).items():
            notes[(tbl, col)] = str(text)
    sample_url = os.environ.get("RAGOH_HANDOVER_SAMPLE_DB")
    sample_eng = sa.create_engine(sample_url) if sample_url else None

    def example(table: str, col: str, typ: str) -> str:
        if (
            sample_eng is None
            or SECRET_LIKE.search(col)
            or col in ("phone", "email", "ip", "data", "details", "payload", "body")
        ):
            return ""
        expr = (
            f'ST_AsText("{col}")'
            if "geometry" in typ.lower() or "geography" in typ.lower()
            else f'"{col}"::text'
        )
        try:
            with sample_eng.connect() as c:
                v = c.execute(
                    sa.text(f'SELECT {expr} FROM "{table}" WHERE "{col}" IS NOT NULL LIMIT 1')
                ).scalar()
        except Exception:  # noqa: BLE001 — table may be empty or differ; examples are optional
            return ""
        if v is None:
            return ""
        v = str(v)
        return v if len(v) <= 60 else v[:57] + "…"

    rows = []
    md = [
        "# Data dictionary",
        "",
        "Generated by `tools/handover/generate.py` from the SQLAlchemy models and the migrated database. "
        "Descriptions come from comments in `backend/app/db/models.py`; empty means the code has none. "
        "Examples (where shown) come from the **demo** database; secret-like columns are never sampled.",
        "",
    ]
    for table in sorted(Base.metadata.tables):
        t = Base.metadata.tables[table]
        pk = {c["name"] for c in []} | set(
            insp.get_pk_constraint(table).get("constrained_columns", [])
        )
        fks = {}
        for fk in insp.get_foreign_keys(table):
            for c, rc in zip(fk["constrained_columns"], fk["referred_columns"], strict=False):
                fks[c] = f"→ {fk['referred_table']}.{rc}" + (
                    f" (on delete {fk['options']['ondelete']})"
                    if fk.get("options", {}).get("ondelete")
                    else ""
                )
        idx_cols = {c for i in insp.get_indexes(table) for c in i["column_names"] if c}
        uniq = {c for u in insp.get_unique_constraints(table) for c in u["column_names"]}
        md += [f"## `{table}`", ""]
        if notes.get((table, "")):
            md += [notes[(table, "")], ""]
        md += [
            "| Field | Data type | Required | Default | Keys / relationships | Description | Example |",
            "|---|---|---|---|---|---|---|",
        ]
        for col in insp.get_columns(table):
            name = col["name"]
            typ = str(col["type"])
            req = "yes" if not col["nullable"] else "no"
            default = str(
                col.get("default")
                or (
                    t.c[name].server_default.arg
                    if name in t.c
                    and t.c[name].server_default is not None
                    and hasattr(t.c[name].server_default, "arg")
                    else ""
                )
                or ""
            )
            keys = ", ".join(
                x
                for x in [
                    "PK" if name in pk else "",
                    fks.get(name, ""),
                    "unique" if name in uniq else "",
                    "indexed" if name in idx_cols and name not in pk else "",
                ]
                if x
            )
            desc = notes.get((table, name), "")
            if not desc:
                if name == "id":
                    desc = "Primary key (UUID)."
                elif name == "created_at":
                    desc = "When the row was created (server time)."
                elif name == "updated_at":
                    desc = "When the row was last changed (server time)."
                elif name in fks:
                    desc = f"Reference to {fks[name].split()[1].split('.')[0]}."
            ex = example(table, name, typ)
            rows.append([table, name, typ, req, default, keys, desc, ex])
            md.append(
                f"| `{name}` | {typ} | {req} | {default.replace('|', '/')} | {keys} | {desc.replace('|', '/')} | {ex.replace('|', '/')} |"
            )
        md.append("")
    write_csv(
        "data_dictionary.csv",
        [
            "table",
            "column",
            "type",
            "required",
            "default",
            "keys_relationships",
            "description",
            "example_demo_value",
        ],
        rows,
    )
    (OUT / "data_dictionary.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    objs = []
    for table in sorted(Base.metadata.tables):
        for i in insp.get_indexes(table):
            kind = (
                "GIST index"
                if "gist" in json.dumps(i.get("dialect_options", {})).lower()
                else "index"
            )
            objs.append(
                [
                    table,
                    kind,
                    i["name"],
                    ", ".join(c or "(expression)" for c in i["column_names"]),
                    "unique" if i["unique"] else "",
                ]
            )
        for fk in insp.get_foreign_keys(table):
            objs.append(
                [
                    table,
                    "foreign key",
                    fk["name"],
                    ", ".join(fk["constrained_columns"]),
                    f"→ {fk['referred_table']}({', '.join(fk['referred_columns'])}) {fk.get('options', {})}",
                ]
            )
        for u in insp.get_unique_constraints(table):
            objs.append([table, "unique constraint", u["name"], ", ".join(u["column_names"]), ""])
        for c in insp.get_check_constraints(table):
            objs.append([table, "check constraint", c["name"], "", c["sqltext"]])
    with eng.connect() as c:
        for name, tbl in c.execute(
            sa.text("SELECT tgname, tgrelid::regclass::text FROM pg_trigger WHERE NOT tgisinternal")
        ):
            objs.append([tbl, "trigger", name, "", ""])
        for (v,) in c.execute(
            sa.text("SELECT table_name FROM information_schema.views WHERE table_schema='public'")
        ):
            objs.append([v, "view", v, "", ""])
        for (fn,) in c.execute(
            sa.text(
                "SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public' AND p.prokind IN ('f','p') AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid=p.oid AND d.deptype='e')"
            )
        ):
            objs.append(["", "function/procedure", fn, "", ""])
        for ext, ver in c.execute(sa.text("SELECT extname, extversion FROM pg_extension")):
            objs.append(["", "extension", ext, "", ver])
        objs.append(
            ["", "server version", c.execute(sa.text("SHOW server_version")).scalar(), "", ""]
        )
    write_csv("database_objects.csv", ["table", "object_type", "name", "columns", "details"], objs)

    erd = [
        "# Entity-relationship diagram",
        "",
        "Generated from the database by `tools/handover/generate.py`. Only keys are shown; see `data_dictionary.md` for every column.",
        "",
        "```mermaid",
        "erDiagram",
    ]
    rels = []
    for table in sorted(Base.metadata.tables):
        pkc = set(insp.get_pk_constraint(table).get("constrained_columns", []))
        fkc = {}
        for fk in insp.get_foreign_keys(table):
            for col in fk["constrained_columns"]:
                fkc[col] = fk["referred_table"]
            nullable = all(
                next(c for c in insp.get_columns(table) if c["name"] == col)["nullable"]
                for col in fk["constrained_columns"]
            )
            rels.append(
                f'    {fk["referred_table"]} ||--o{{ {table} : "{",".join(fk["constrained_columns"])}"'
                if not nullable
                else f'    {fk["referred_table"]} |o--o{{ {table} : "{",".join(fk["constrained_columns"])}"'
            )
        erd.append(f"    {table} {{")
        for col in insp.get_columns(table):
            if col["name"] in pkc or col["name"] in fkc:
                typ = re.sub(r"[^A-Za-z0-9_]", "_", str(col["type"]).split("(")[0])
                tag = " PK" if col["name"] in pkc else ""
                tag += (
                    (" FK" if col["name"] in fkc else "")
                    if not tag
                    else (",FK" if col["name"] in fkc else "")
                )
                erd.append(f"        {typ} {col['name']}{tag}")
        erd.append("    }")
    erd += rels + ["```", ""]
    (OUT / "erd.md").write_text("\n".join(erd), encoding="utf-8")
    print(f"  erd.md: {len(Base.metadata.tables)} tables, {len(rels)} relations")


# --- dependencies ----------------------------------------------------------------------------
def dependencies() -> None:
    import yaml

    rows = []
    py = tomllib.loads((ROOT / "backend/pyproject.toml").read_text())
    direct = {re.split(r"[<>=\[ ~!]", d)[0].lower(): d for d in py["project"]["dependencies"]}
    dev = {
        re.split(r"[<>=\[ ~!]", d)[0].lower(): d
        for d in py.get("dependency-groups", {}).get("dev", [])
    }
    lock = tomllib.loads((ROOT / "backend/uv.lock").read_text())
    for p in lock.get("package", []):
        n = p["name"].lower()
        if n == "ragoh-backend":
            continue
        kind = "direct" if n in direct else "dev" if n in dev else "transitive"
        rows.append(
            [
                "python (backend)",
                p["name"],
                p.get("version", ""),
                kind,
                direct.get(n) or dev.get(n) or "",
                "backend/uv.lock",
            ]
        )
    plock = yaml.safe_load((ROOT / "pnpm-lock.yaml").read_text())
    for importer, info in (plock.get("importers") or {}).items():
        for group in ("dependencies", "devDependencies"):
            for name, spec in (info.get(group) or {}).items():
                ver = spec.get("version", "") if isinstance(spec, dict) else str(spec)
                rng = spec.get("specifier", "") if isinstance(spec, dict) else ""
                rows.append(
                    [
                        f"javascript ({importer})",
                        name,
                        ver.split("(")[0],
                        "direct" if group == "dependencies" else "dev",
                        rng,
                        "pnpm-lock.yaml",
                    ]
                )
    for f in [ROOT / "deploy/staging/docker-compose.yml", ROOT / "docker-compose.yml"]:
        comp = yaml.safe_load(f.read_text())
        for svc, cfg in comp.get("services", {}).items():
            if cfg.get("image"):
                img = cfg["image"]
                rows.append(
                    ["container image", f"{svc}", img, "runtime", "", str(f.relative_to(ROOT))]
                )
    df = (ROOT / "backend/Dockerfile").read_text()
    for m in re.finditer(r"^FROM\s+(\S+)", df, re.MULTILINE):
        rows.append(
            ["container image", "api build base", m.group(1), "build", "", "backend/Dockerfile"]
        )
    for wf in sorted((ROOT / ".github/workflows").glob("*.yml")):
        for m in sorted(set(re.findall(r"uses:\s*(\S+)", wf.read_text()))):
            rows.append(
                [
                    "github action",
                    m.split("@")[0],
                    m.split("@")[1] if "@" in m else "",
                    "ci",
                    "",
                    str(wf.relative_to(ROOT)),
                ]
            )
    write_csv(
        "dependencies.csv",
        ["ecosystem", "name", "version", "kind", "declared_range", "source"],
        rows,
    )


# --- configuration ---------------------------------------------------------------------------
def configuration() -> None:
    from app.core.config import Settings
    from app.core.defaults import DEFAULT_CAMPAIGN_CONFIG

    src = (ROOT / "backend/app/core/config.py").read_text().splitlines()
    rows = []
    for name, field in Settings.model_fields.items():
        comment = ""
        for i, line in enumerate(src):
            if re.match(rf"\s+{name}\s*:", line):
                if "#" in line:
                    comment = line.split("#", 1)[1].strip()
                j = i - 1
                while not comment and j >= 0 and src[j].strip().startswith("#"):
                    comment = src[j].strip().lstrip("# ") + (" " + comment if comment else "")
                    j -= 1
                break
        default = field.default
        shown = (
            "(secret — not shown)"
            if SECRET_LIKE.search(name) and default not in (None, "")
            else repr(default)
        )
        rows.append(
            [
                "backend env var",
                f"RAGOH_{name.upper()}",
                shown,
                "backend/app/core/config.py",
                comment,
            ]
        )
    comp = (ROOT / "deploy/staging/docker-compose.yml").read_text()
    for var in sorted(set(re.findall(r"\$\{([A-Z_]+)", comp))):
        rows.append(
            [
                "staging compose variable (.env written by deploy.sh)",
                var,
                "",
                "deploy/staging/docker-compose.yml",
                "",
            ]
        )
    dep = (ROOT / "deploy/staging/deploy.sh").read_text()
    for p in sorted(set(re.findall(r"param\s+([A-Z_]+)", dep))):
        rows.append(
            [
                "AWS SSM Parameter Store (SecureString)",
                f"/ragoh/staging/{p}",
                "",
                "deploy/staging/deploy.sh",
                "read at deploy; never in the repo",
            ]
        )
    for wf in sorted((ROOT / ".github/workflows").glob("*.yml")):
        t = wf.read_text()
        for v in sorted(set(re.findall(r"vars\.([A-Z0-9_]+)", t))):
            rows.append(["GitHub repository variable", v, "", str(wf.relative_to(ROOT)), ""])
        for s in sorted(set(re.findall(r"secrets\.([A-Z0-9_]+)", t))):
            rows.append(
                [
                    "GitHub repository secret",
                    s,
                    "",
                    str(wf.relative_to(ROOT)),
                    "value not visible from code",
                ]
            )
    tf = (ROOT / "infra/terraform/envs/staging/variables.tf").read_text()
    for m in re.finditer(r'variable "(\w+)" \{(.*?)\n\}', tf, re.DOTALL):
        d = re.search(r"default\s*=\s*(.+)", m.group(2))
        desc = re.search(r'description\s*=\s*"([^"]*)"', m.group(2))
        rows.append(
            [
                "Terraform variable",
                m.group(1),
                d.group(1).strip() if d else "",
                "infra/terraform/envs/staging/variables.tf",
                desc.group(1) if desc else "",
            ]
        )
    write_csv("configuration.csv", ["kind", "name", "default", "defined_in", "notes"], rows)

    def flat(prefix: str, v: Any, acc: list[list[Any]]) -> None:
        if isinstance(v, dict):
            for k, x in v.items():
                flat(f"{prefix}.{k}" if prefix else k, x, acc)
        else:
            acc.append([prefix, json.dumps(v)])

    acc: list[list[Any]] = []
    flat("", DEFAULT_CAMPAIGN_CONFIG, acc)
    write_csv("campaign_config_defaults.csv", ["key", "default"], acc)


# --- components ------------------------------------------------------------------------------
def components() -> None:
    """Every source file: lines, first line of its header comment, public functions/exports."""
    rows = []
    py_roots = ["backend/app", "backend/alembic/versions", "tools"]
    for root in py_roots:
        for f in sorted((ROOT / root).rglob("*.py")):
            if "__pycache__" in f.parts:
                continue
            src = f.read_text(encoding="utf-8")
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            doc = (ast.get_docstring(tree) or "").strip().split("\n")[0]
            names = [
                n.name
                for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and not n.name.startswith("_")
            ]
            rows.append(
                [
                    _area(f),
                    str(f.relative_to(ROOT)),
                    "python",
                    src.count("\n"),
                    doc,
                    ", ".join(names),
                ]
            )
    ts_roots = ["apps/web/src", "apps/mobile/src", "packages", "apps/mobile/scripts"]
    for root in ts_roots:
        for f in sorted((ROOT / root).rglob("*")):
            if (
                f.suffix not in (".ts", ".tsx", ".mjs", ".js")
                or "node_modules" in f.parts
                or "dist" in f.parts
            ):
                continue
            src = f.read_text(encoding="utf-8")
            m = re.search(r"/\*\*?\s*\n?\s*\*?\s*(.+?)(\n|\*/)", src[:600])
            doc = m.group(1).strip() if m and src.lstrip().startswith("/*") else ""
            exports = re.findall(
                r"export\s+(?:default\s+)?(?:async\s+)?(?:function|const|class|interface|type)\s+(\w+)",
                src,
            )
            rows.append(
                [
                    _area(f),
                    str(f.relative_to(ROOT)),
                    "typescript",
                    src.count("\n"),
                    doc,
                    ", ".join(exports),
                ]
            )
    for f in [
        *sorted((ROOT / "infra").rglob("*.tf")),
        *sorted((ROOT / "infra").rglob("*.yaml")),
        *sorted((ROOT / "infra").rglob("*.sh")),
        *sorted((ROOT / "deploy").rglob("*")),
        *sorted((ROOT / ".github/workflows").glob("*.yml")),
        ROOT / "backend/Dockerfile",
        ROOT / "backend/docker-entrypoint.sh",
        ROOT / "docker-compose.yml",
    ]:
        if f.is_file():
            src = f.read_text(encoding="utf-8")
            first = next(
                (
                    ln.lstrip("#/ ").strip()
                    for ln in src.splitlines()
                    if ln.strip().startswith("#")
                    and len(ln.strip()) > 2
                    and not ln.startswith("#!")
                ),
                "",
            )
            rows.append(
                [
                    _area(f),
                    str(f.relative_to(ROOT)),
                    f.suffix.lstrip(".") or f.name,
                    src.count("\n"),
                    first,
                    "",
                ]
            )
    write_csv(
        "components.csv",
        [
            "area",
            "path",
            "language",
            "lines",
            "purpose (from header comment)",
            "public functions / classes / exports",
        ],
        rows,
    )


def _area(f: Path) -> str:
    p = str(f.relative_to(ROOT))
    for prefix, name in [
        ("backend/app/api", "backend: API routes"),
        ("backend/app/services", "backend: services"),
        ("backend/app/integrations", "backend: integrations"),
        ("backend/app/core", "backend: core"),
        ("backend/app/db", "backend: database models"),
        ("backend/alembic", "backend: migrations"),
        ("backend/app", "backend: app"),
        ("backend", "backend: build"),
        ("apps/web/src/pages/admin", "web: admin pages"),
        ("apps/web/src/pages", "web: pages"),
        ("apps/web/src/components", "web: components"),
        ("apps/web/src/lib", "web: lib"),
        ("apps/web", "web"),
        ("apps/mobile/src/app", "mobile: screens"),
        ("apps/mobile/src/components", "mobile: components"),
        ("apps/mobile/src/lib", "mobile: lib"),
        ("apps/mobile", "mobile"),
        ("packages/form-engine", "shared: form engine"),
        ("packages/sync-core", "shared: sync core"),
        ("packages/routing", "shared: routing"),
        ("infra", "infrastructure"),
        ("deploy", "deployment"),
        (".github", "CI/CD"),
        ("tools", "tools"),
    ]:
        if p.startswith(prefix):
            return name
    return "root"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    print("API…")
    api()
    print("Database…")
    database()
    print("Dependencies…")
    dependencies()
    print("Configuration…")
    configuration()
    print("Components…")
    components()
