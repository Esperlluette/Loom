from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel

_HERE = Path(__file__).parent
_INDEX_HTML_PATH = _HERE / "templates" / "index.html"

MOTOR_PATH = Path(os.getenv("MOTOR_YAML", "motor.yaml"))
_VALID_SUBDIRS = {"sources", "mappings", "schemas", "computations"}

app = FastAPI(title="Loom UI", docs_url="/api/docs")

# ---------------------------------------------------------------------------
# Run state
# ---------------------------------------------------------------------------

_run_state: dict[str, Any] = {
    "status": "idle",
    "started_at": None,
    "finished_at": None,
    "logs": [],
    "exit_code": None,
}


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def _startup() -> None:
    try:
        motor = _read_motor()
        from ontology import configure_neo4j
        configure_neo4j(motor["neo4j"])
    except Exception as exc:
        print(f"[loom] Neo4j non configuré au démarrage : {exc}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Helpers — motor.yaml
# ---------------------------------------------------------------------------

def _read_motor() -> dict:
    if not MOTOR_PATH.exists():
        raise HTTPException(404, f"motor.yaml introuvable : {MOTOR_PATH}")
    return yaml.safe_load(MOTOR_PATH.read_text()) or {}


def _write_motor(data: dict) -> None:
    with open(MOTOR_PATH, "w") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True)


def _list_files(pkg: Path, subdir: str) -> list[str]:
    d = pkg / subdir
    return [f.name for f in sorted(d.glob("*.yaml"))] if d.exists() else []


def _read_package(package_str: str) -> dict:
    pkg = Path(package_str)

    def _yamls(subdir: str) -> list[tuple[str, dict]]:
        d = pkg / subdir
        if not d.exists():
            return []
        return [
            (f.name, data)
            for f in sorted(d.glob("*.yaml"))
            if (data := yaml.safe_load(f.read_text()))
        ]

    sources = [
        {
            "id": s.get("id"),
            "type": s.get("type"),
            "endpoint": s.get("url") or s.get("path"),
            "one_shot": s.get("one_shot", s.get("type") == "static"),
            "interval_seconds": s.get("interval_seconds"),
            "_file": fname,
        }
        for fname, s in _yamls("sources")
    ]

    schemas = [
        {
            "type": s.get("type"),
            "unique_key": s.get("unique_key"),
            "field_count": len(s.get("fields", {})),
            "link_count": len(s.get("links", [])),
            "_file": fname,
        }
        for fname, s in _yamls("schemas")
    ]

    computations = [
        {
            "id": c.get("id"),
            "left": c["match"]["left"],
            "right": c["match"]["right"],
            "rel": c["creates"]["rel"],
            "threshold": c["match"]["threshold"],
            "runs_after": c.get("runs_after") or [],
            "signals": [
                {
                    "type": sig["type"],
                    "left_field": sig["left_field"],
                    "right_field": sig["right_field"],
                    "weight": sig["weight"],
                }
                for sig in c["match"].get("signals", [])
            ],
            "_file": fname,
        }
        for fname, c in _yamls("computations")
    ]

    return {
        "name": pkg.name,
        "path": str(pkg),
        "exists": pkg.exists(),
        "sources": sources,
        "schemas": schemas,
        "computations": computations,
        "files": {s: _list_files(pkg, s) for s in _VALID_SUBDIRS},
    }


# ---------------------------------------------------------------------------
# Helpers — file resolution
# ---------------------------------------------------------------------------

def _resolve_file(name: str, subdir: str, filename: str) -> Path:
    if subdir not in _VALID_SUBDIRS:
        raise HTTPException(400, f"Sous-dossier invalide : {subdir}")
    if not filename.endswith(".yaml"):
        raise HTTPException(400, "Seuls les fichiers .yaml sont acceptés")
    motor = _read_motor()
    pkg_path = next(
        (Path(p) for p in motor.get("packages", []) if Path(p).name == name), None
    )
    if pkg_path is None:
        raise HTTPException(404, f"Package '{name}' non trouvé dans motor.yaml")
    return pkg_path / subdir / filename


# ---------------------------------------------------------------------------
# Routes — UI
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    return HTMLResponse(_INDEX_HTML_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Routes — Packages
# ---------------------------------------------------------------------------

@app.get("/api/packages")
async def list_packages() -> list[dict]:
    motor = _read_motor()
    return [_read_package(p) for p in motor.get("packages", [])]


class _AddBody(BaseModel):
    path: str


@app.post("/api/packages", status_code=201)
async def add_package(body: _AddBody) -> dict:
    path = body.path.strip().rstrip("/")
    # Auto-préfixe packages/ si l'utilisateur tape un nom simple
    if "/" not in path:
        path = f"packages/{path}"

    motor = _read_motor()
    packages = motor.get("packages", [])
    if path in packages:
        raise HTTPException(409, "Package déjà présent dans motor.yaml")

    pkg_path = Path(path)
    for subdir in _VALID_SUBDIRS:
        (pkg_path / subdir).mkdir(parents=True, exist_ok=True)

    packages.append(path)
    motor["packages"] = packages
    _write_motor(motor)
    return _read_package(path)


@app.delete("/api/packages/{package_name}", status_code=204)
async def remove_package(package_name: str) -> None:
    motor = _read_motor()
    packages = motor.get("packages", [])
    filtered = [p for p in packages if Path(p).name != package_name]
    if len(filtered) == len(packages):
        raise HTTPException(404, "Package non trouvé")
    motor["packages"] = filtered
    _write_motor(motor)


# ---------------------------------------------------------------------------
# Routes — Fichiers YAML
# ---------------------------------------------------------------------------

@app.get("/api/packages/{name}/files/{subdir}/{filename}")
async def get_file(name: str, subdir: str, filename: str) -> dict:
    path = _resolve_file(name, subdir, filename)
    if not path.exists():
        raise HTTPException(404, "Fichier non trouvé")
    return {"content": path.read_text(encoding="utf-8")}


class _FileBody(BaseModel):
    content: str


@app.put("/api/packages/{name}/files/{subdir}/{filename}", status_code=204)
async def save_file(name: str, subdir: str, filename: str, body: _FileBody) -> None:
    path = _resolve_file(name, subdir, filename)
    try:
        yaml.safe_load(body.content)
    except yaml.YAMLError as exc:
        raise HTTPException(422, f"YAML invalide : {exc}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body.content, encoding="utf-8")


@app.post("/api/packages/{name}/files/{subdir}/{filename}", status_code=201)
async def create_file(name: str, subdir: str, filename: str) -> dict:
    path = _resolve_file(name, subdir, filename)
    if path.exists():
        raise HTTPException(409, "Fichier déjà existant")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")
    return {"content": ""}


# ---------------------------------------------------------------------------
# Routes — Graph
# ---------------------------------------------------------------------------

def _cypher(query: str, params: dict | None = None):
    from neomodel import db
    return db.cypher_query(query, params or {})


@app.get("/api/graph/stats")
async def graph_stats() -> dict:
    try:
        nodes, _ = _cypher(
            "MATCH (n) UNWIND labels(n) AS lbl RETURN lbl, count(*) AS cnt ORDER BY cnt DESC"
        )
        rels, _ = _cypher(
            "MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS cnt ORDER BY cnt DESC"
        )
        return {
            "nodes": [{"label": r[0], "count": r[1]} for r in nodes],
            "relationships": [{"type": r[0], "count": r[1]} for r in rels],
        }
    except Exception as exc:
        raise HTTPException(503, str(exc))


@app.get("/api/graph/relationships")
async def recent_relationships() -> list[dict]:
    try:
        results, _ = _cypher(
            "MATCH (a)-[r]->(b) WHERE r.confidence IS NOT NULL "
            "RETURN head(labels(a)), coalesce(a.title, a.name, a.article_id), "
            "type(r), r.confidence, "
            "head(labels(b)), coalesce(b.title, b.name, b.description) "
            "ORDER BY r.confidence DESC LIMIT 50"
        )
        return [
            {
                "left_label": row[0],
                "left_name": row[1],
                "rel": row[2],
                "confidence": round(row[3], 3),
                "right_label": row[4],
                "right_name": row[5],
            }
            for row in results
        ]
    except Exception as exc:
        raise HTTPException(503, str(exc))


# ---------------------------------------------------------------------------
# Routes — Run
# ---------------------------------------------------------------------------

async def _do_run() -> None:
    _run_state.update({
        "status": "running",
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "finished_at": None,
        "logs": [],
        "exit_code": None,
    })

    env = os.environ.copy()
    env["PYTHONPATH"] = str((MOTOR_PATH.parent / "platform-core").resolve())

    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        "import logging; logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s'); "
        f"from orchestrator.runner import main; main('{MOTOR_PATH.resolve()}')",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=env,
        cwd=str(MOTOR_PATH.parent.resolve()),
    )

    async for line in proc.stdout:
        _run_state["logs"].append(line.decode().rstrip())

    exit_code = await proc.wait()
    _run_state.update({
        "status": "done" if exit_code == 0 else "error",
        "finished_at": datetime.now().isoformat(timespec="seconds"),
        "exit_code": exit_code,
    })


@app.post("/api/run")
async def trigger_run() -> dict:
    if _run_state["status"] == "running":
        raise HTTPException(409, "Un run est déjà en cours")
    asyncio.create_task(_do_run())
    return {"status": "started"}


@app.get("/api/run/status")
async def run_status() -> dict:
    return _run_state


@app.get("/api/run/logs")
async def stream_logs() -> StreamingResponse:
    async def _gen():
        last = 0
        while True:
            logs = _run_state["logs"]
            while last < len(logs):
                yield f"data: {logs[last]}\n\n"
                last += 1
            if _run_state["status"] not in ("idle", "running"):
                yield f"event: done\ndata: {_run_state['status']}\n\n"
                break
            await asyncio.sleep(0.25)

    return StreamingResponse(_gen(), media_type="text/event-stream")
