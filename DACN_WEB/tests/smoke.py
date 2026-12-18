"""Run from the Web root against an empty, disposable PostgreSQL database."""

import json
import os
import secrets
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import engine
from app.integrations.decision import decide
from app.integrations.ml import ModelOutput
from app.models import Decision, PolicyConfig, PolicyMethod, Role, User
from app.core.security import passwords


PORT = int(os.getenv("SMOKE_API_PORT", "58081"))
TABLES = {
    "users", "transactions", "predictions", "review_logs",
    "policy_configs", "model_versions", "test_runs", "audit_logs", "demo_config",
}


def request(path, expected, token=None, data=None, method=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    payload = json.dumps(data).encode() if data is not None else None
    req = Request(f"http://127.0.0.1:{PORT}{path}", headers=headers, data=payload, method=method)
    try:
        response = urlopen(req, timeout=3)
    except HTTPError as error:
        response = error
    with response:
        body = None if response.status == 204 else json.load(response)
        assert response.status == expected, (path, response.status, body)
        return body


@contextmanager
def running_api():
    command = [sys.executable, "-B", "-m", "uvicorn", "app.main:app", "--port", str(PORT)]
    with subprocess.Popen(command) as process:
        try:
            for _ in range(60):
                if process.poll() is not None:
                    raise RuntimeError("Uvicorn stopped before becoming healthy.")
                try:
                    assert request("/api/health", 200)["database"] == "ok"
                    break
                except URLError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("Uvicorn did not become healthy.")
            yield
        finally:
            process.terminate()
            process.wait(timeout=10)


def rejects(sql, state):
    with engine().connect() as connection:
        try:
            connection.execute(text(sql))
        except IntegrityError as error:
            assert error.orig.sqlstate == state
        else:
            raise AssertionError("Expected database constraint violation.")


def migrate_and_check_schema():
    assert not inspect(engine()).get_table_names(), "Use an empty disposable test database."
    subprocess.run([sys.executable, "-B", "-m", "alembic", "upgrade", "head"], check=True)
    subprocess.run([sys.executable, "-B", "-m", "alembic", "check"], check=True)
    schema = inspect(engine())
    assert set(schema.get_table_names()) == TABLES | {"alembic_version"}
    assert all(schema.get_pk_constraint(table)["constrained_columns"] == ["id"] for table in TABLES)
    assert {key["referred_table"] for key in schema.get_foreign_keys("predictions")} == {
        "transactions", "model_versions", "policy_configs", "test_runs", "users",
    }
    rejects("INSERT INTO transactions (source_type, amount, features_json) VALUES ('TEST', -1, '{}')", "23514")
    rejects(
        "INSERT INTO review_logs (prediction_id, analyst_id, analyst_decision)"
        " VALUES (99999, 99999, 'ESCALATE')", "23503",
    )


def main():
    assert Path("alembic.ini").is_file(), "Run from the Web project root."
    config = settings()
    assert config.bootstrap_admin_username and config.bootstrap_admin_password
    migrate_and_check_schema()
    analyst_password = secrets.token_urlsafe(24)
    with running_api():
        with Session(engine()) as db:
            admin = db.scalar(select(User).where(User.role == Role.ADMIN))
            assert admin.password_hash.startswith("$argon2id$")
            db.add(User(
                username="smoke-analyst", full_name="Analyst kiểm thử",
                password_hash=passwords.hash(analyst_password), role=Role.ANALYST,
            ))
            db.commit()

        admin_login = {
            "username": config.bootstrap_admin_username,
            "password": config.bootstrap_admin_password.get_secret_value(),
        }
        admin_token = request("/api/auth/login", 200, data=admin_login)["access_token"]
        request("/api/auth/login", 401, data={**admin_login, "password": "incorrect"})
        request("/api/auth/login", 401, data={**admin_login, "username": "unknown-user"})
        analyst_token = request("/api/auth/login", 200, data={
            "username": "smoke-analyst", "password": analyst_password,
        })["access_token"]
        request("/api/auth/me", 401)
        request("/api/auth/me", 401, "invalid-token")
        assert request("/api/auth/me", 200, analyst_token)["role"] == "ANALYST"
        assert request("/api/auth/me", 200, admin_token)["role"] == "ADMIN"

        sample = {"source_type": "MANUAL", "amount": 10.25, "features_json": {"V1": 0.2}}
        labeled = {**sample, "ground_truth_class": 1, "source_transaction_time": 20}
        transaction = request("/api/transactions", 201, admin_token, labeled)
        assert "ground_truth_class" not in transaction
        assert transaction["source_transaction_time"] == 20 and transaction["created_at"]
        tx_id = transaction["id"]
        assert "ground_truth_class" not in request("/api/transactions", 201, analyst_token, sample)
        request("/api/transactions", 403, analyst_token, labeled)
        assert "ground_truth_class" not in request(f"/api/transactions/{tx_id}", 200, admin_token)
        assert request(f"/api/transactions/{tx_id}/evaluation", 200, admin_token)["ground_truth_class"] == 1
        request(f"/api/transactions/{tx_id}/evaluation", 403, analyst_token)
        assert "ground_truth_class" not in request(f"/api/transactions/{tx_id}", 200, analyst_token)
        assert all("ground_truth_class" not in row for row in request("/api/transactions", 200, analyst_token))
        request("/api/transactions", 401)
        for invalid in (
            {"amount": -1}, {"amount": "10.25"}, {"features_json": {"V1": True}},
            {"features_json": {"isFraud": 1}}, {"features_json": {"V1": None}},
            {"source_transaction_time": -1}, {"ground_truth_class": 2},
        ):
            request("/api/transactions", 422, admin_token, {**sample, **invalid})

        assert request("/api/models", 200, admin_token) == []
        request("/api/models", 403, analyst_token)
        request("/api/policies", 403, analyst_token)
        request("/api/demo/config", 403, analyst_token)
        assert len(request("/api/policies", 200, admin_token)) == 4
        assert request("/api/predict", 503, analyst_token, {"transaction_id": tx_id})["error"]["code"] == "version_unavailable"
        request("/api/predictions/1", 404, analyst_token)
        with Session(engine()) as db:
            assert db.scalar(text("SELECT count(*) FROM predictions")) == 0

        policy = PolicyConfig(
            decision_method=PolicyMethod.EXPECTED_COST, review_cost=10,
            false_block_cost=50, detect_rate=1,
        )
        result = decide(ModelOutput(threshold=0.5, calibrated_prob=0.5), 100, policy)
        assert result.action == Decision.REVIEW
        assert result.costs == {"APPROVE": 50, "RECOMMEND_BLOCK": 25, "REVIEW": 10}
        assert result.review_benefit == 15

    with running_api():
        assert request(f"/api/transactions/{tx_id}", 200, admin_token) == transaction
        assert len(request("/api/policies", 200, admin_token)) == 4
    print("PASS: PostgreSQL migration, constraints, HTTP, RBAC, validation, missing-artifact path and API restart.")


if __name__ == "__main__":
    main()
