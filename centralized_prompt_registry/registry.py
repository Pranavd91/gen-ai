"""Central prompt registry reference service (FastAPI + SQLite)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from string import Formatter
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, model_validator

NAME = re.compile(r"[a-z][a-z0-9_-]{0,79}")
VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
Role = Literal["editor", "reviewer", "deployer", "reader", "admin"]
Alias = Literal["staging", "production"]
bearer = HTTPBearer(auto_error=False)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)


def template_variables(*templates: str) -> list[str]:
    """Only simple named placeholders are allowed: no attribute/item lookups."""
    names = set()
    for template in templates:
        for _, name, spec, conversion in Formatter().parse(template):
            if name is None:
                continue
            if not VARIABLE.fullmatch(name) or spec or conversion is not None:
                raise ValueError("Use simple placeholders such as {question}; escape literal braces.")
            names.add(name)
    return sorted(names)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelSettings(StrictModel):
    model_id: str = Field(min_length=1, max_length=200)
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_output_tokens: int | None = Field(default=None, ge=1, le=128000)


class CreateVersion(StrictModel):
    description: str = Field(default="", max_length=1000)
    system_template: str = Field(min_length=1, max_length=30000)
    user_template: str = Field(min_length=1, max_length=30000)
    model_settings: ModelSettings

    @model_validator(mode="after")
    def validate_templates(self):
        template_variables(self.system_template, self.user_template)
        return self


class Approval(StrictModel):
    evaluation_score: float = Field(ge=0, le=1)
    evaluation_run_id: str = Field(min_length=1, max_length=200)
    notes: str = Field(min_length=1, max_length=2000)


class AliasUpdate(StrictModel):
    version: int = Field(ge=1)
    # Required, including explicit null if alias does not yet exist.
    expected_version: int | None = Field(ge=1)
    reason: str = Field(min_length=1, max_length=1000)


class Principal(StrictModel):
    actor: str = Field(min_length=1, max_length=200)
    role: Role


SCHEMA = """
CREATE TABLE IF NOT EXISTS prompt_versions (
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (name, version)
);
CREATE TABLE IF NOT EXISTS approvals (
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    evidence TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TEXT NOT NULL,
    PRIMARY KEY (name, version),
    FOREIGN KEY (name, version) REFERENCES prompt_versions(name, version)
);
CREATE TABLE IF NOT EXISTS aliases (
    name TEXT NOT NULL,
    alias TEXT NOT NULL CHECK (alias IN ('staging','production')),
    version INTEGER NOT NULL,
    updated_by TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (name, alias),
    FOREIGN KEY (name, version) REFERENCES prompt_versions(name, version)
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    happened_at TEXT NOT NULL,
    details TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS no_version_update
BEFORE UPDATE ON prompt_versions
BEGIN SELECT RAISE(ABORT, 'prompt versions are immutable'); END;
CREATE TRIGGER IF NOT EXISTS no_version_delete
BEFORE DELETE ON prompt_versions
BEGIN SELECT RAISE(ABORT, 'prompt versions are immutable'); END;
"""


def connect(db_path: str) -> sqlite3.Connection:
    db = sqlite3.connect(db_path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 10000")
    return db


@contextmanager
def transaction(db_path: str, write: bool = False):
    db = connect(db_path)
    try:
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def audit(db, name, action, actor, details):
    db.execute(
        "INSERT INTO audit_log(name, action, actor, happened_at, details) VALUES(?,?,?,?,?)",
        (name, action, actor, now(), canonical(details)),
    )


def get_version(db, name, version):
    row = db.execute(
        """SELECT v.*, a.evidence, a.approved_by, a.approved_at
           FROM prompt_versions v LEFT JOIN approvals a USING (name, version)
           WHERE v.name=? AND v.version=?""",
        (name, version),
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Prompt version not found")
    content = json.loads(row["content"])
    return {
        "name": name,
        "version": version,
        **content,
        "content_hash": row["content_hash"],
        "created_by": row["created_by"],
        "created_at": row["created_at"],
        "status": "approved" if row["approved_at"] else "draft",
        "approval": (
            {**json.loads(row["evidence"]), "approved_by": row["approved_by"],
             "approved_at": row["approved_at"]} if row["approved_at"] else None
        ),
    }


def validate_name(name):
    if not NAME.fullmatch(name):
        raise HTTPException(422, "Invalid prompt name (use lowercase letters, digits, _ or -)")


def create_app(db_path: str | None = None, tokens: dict | None = None) -> FastAPI:
    db_path = str(db_path or os.environ.get("PROMPT_REGISTRY_DB", "registry.db"))
    if db_path == ":memory:":
        raise ValueError("Use a file-backed SQLite database for per-request connections")
    if tokens is None:
        tokens = json.loads(os.environ.get("PROMPT_REGISTRY_TOKENS_JSON", "{}"))
    if not isinstance(tokens, dict) or not tokens:
        raise ValueError("Configure PROMPT_REGISTRY_TOKENS_JSON before starting the registry")
    if any(not isinstance(key, str) or len(key) < 16 for key in tokens):
        raise ValueError("Each API token must be at least 16 characters")
    principals = [(key.encode(), Principal.model_validate(value)) for key, value in tokens.items()]

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    db = connect(db_path)
    try:
        db.execute("PRAGMA journal_mode = WAL")
        db.executescript(SCHEMA)
    finally:
        db.close()

    app = FastAPI(title="Central Prompt Registry", version="1.0.0")

    def authenticated(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
        if credentials:
            supplied = credentials.credentials.encode()
            for key, principal in principals:
                if secrets.compare_digest(supplied, key):
                    return principal
        raise HTTPException(401, "Invalid or missing API token",
                            headers={"WWW-Authenticate": "Bearer"})

    def require(*roles):
        def check(principal: Principal = Depends(authenticated)):
            if principal.role not in (*roles, "admin"):
                raise HTTPException(403, "Role not permitted")
            return principal
        return check

    @app.get("/health")
    def health():
        with transaction(db_path) as db:
            db.execute("SELECT 1").fetchone()
        return {"status": "ok"}

    @app.post("/v1/prompts/{name}/versions", status_code=201)
    def create_version(name: str, body: CreateVersion,
                       actor: Principal = Depends(require("editor"))):
        validate_name(name)
        content = body.model_dump()
        content["input_variables"] = template_variables(
            body.system_template, body.user_template
        )
        encoded = canonical(content)
        digest = hashlib.sha256(encoded.encode()).hexdigest()
        with transaction(db_path, write=True) as db:
            version = db.execute(
                "SELECT COALESCE(MAX(version),0)+1 FROM prompt_versions WHERE name=?",
                (name,),
            ).fetchone()[0]
            db.execute("INSERT INTO prompt_versions VALUES(?,?,?,?,?,?)",
                       (name, version, encoded, digest, actor.actor, now()))
            audit(db, name, "version_created", actor.actor, {"version": version, "hash": digest})
            return get_version(db, name, version)

    @app.get("/v1/prompts/{name}/versions")
    def list_versions(name: str,
                      actor: Principal = Depends(require("editor", "reviewer", "deployer"))):
        validate_name(name)
        with transaction(db_path) as db:
            rows = db.execute(
                "SELECT version FROM prompt_versions WHERE name=? ORDER BY version", (name,)
            ).fetchall()
            return [get_version(db, name, row["version"]) for row in rows]

    @app.get("/v1/prompts/{name}/versions/{version}")
    def read_version(name: str, version: int,
                     actor: Principal = Depends(authenticated)):
        validate_name(name)
        with transaction(db_path) as db:
            record = get_version(db, name, version)
            if actor.role == "reader" and record["status"] != "approved":
                raise HTTPException(404, "Prompt version not found")
            return record

    @app.post("/v1/prompts/{name}/versions/{version}/approve")
    def approve(name: str, version: int, body: Approval,
                actor: Principal = Depends(require("reviewer"))):
        validate_name(name)
        with transaction(db_path, write=True) as db:
            record = get_version(db, name, version)
            if record["created_by"] == actor.actor:
                raise HTTPException(403, "Authors cannot approve their own versions")
            if record["status"] == "approved":
                raise HTTPException(409, "This version has already been approved")
            db.execute("INSERT INTO approvals VALUES(?,?,?,?,?)",
                       (name, version, canonical(body.model_dump()), actor.actor, now()))
            audit(db, name, "version_approved", actor.actor,
                  {"version": version, "evaluation_run_id": body.evaluation_run_id,
                   "evaluation_score": body.evaluation_score})
            return get_version(db, name, version)

    @app.put("/v1/prompts/{name}/aliases/{alias}")
    def set_alias(name: str, alias: Alias, body: AliasUpdate,
                  actor: Principal = Depends(require("deployer"))):
        validate_name(name)
        with transaction(db_path, write=True) as db:
            record = get_version(db, name, body.version)
            if record["status"] != "approved":
                raise HTTPException(409, "Only approved versions can be deployed")
            existing = db.execute("SELECT version FROM aliases WHERE name=? AND alias=?",
                                  (name, alias)).fetchone()
            previous = existing["version"] if existing else None
            if previous != body.expected_version:
                raise HTTPException(409, {"message": "Alias changed concurrently",
                                          "current_version": previous})
            db.execute(
                """INSERT INTO aliases VALUES(?,?,?,?,?)
                   ON CONFLICT(name,alias) DO UPDATE SET
                     version=excluded.version, updated_by=excluded.updated_by,
                     updated_at=excluded.updated_at""",
                (name, alias, body.version, actor.actor, now()),
            )
            audit(db, name, "alias_updated", actor.actor,
                  {"alias": alias, "old_version": previous, "new_version": body.version,
                   "reason": body.reason})
            return {"name": name, "alias": alias, "version": body.version,
                    "previous_version": previous}

    @app.get("/v1/prompts/{name}/aliases/{alias}")
    def resolve_alias(name: str, alias: Alias,
                      actor: Principal = Depends(authenticated)):
        validate_name(name)
        with transaction(db_path) as db:
            row = db.execute("SELECT version FROM aliases WHERE name=? AND alias=?",
                             (name, alias)).fetchone()
            if row is None:
                raise HTTPException(404, "Alias not found")
            return {**get_version(db, name, row["version"]), "resolved_alias": alias}

    @app.get("/v1/prompts/{name}/audit")
    def audit_history(name: str,
                      actor: Principal = Depends(require("editor", "reviewer", "deployer"))):
        validate_name(name)
        with transaction(db_path) as db:
            rows = db.execute(
                """SELECT id, name, action, actor, happened_at, details FROM audit_log
                   WHERE name=? ORDER BY id""", (name,)
            ).fetchall()
            return [{**dict(row), "details": json.loads(row["details"])} for row in rows]
    return app
