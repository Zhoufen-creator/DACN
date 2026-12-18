"""Run against an isolated copy of a demo database using migration 0002."""

import json
from http.client import HTTPConnection
import os
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

import jwt
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import engine
from app.core.errors import AppError
from app.integrations.ml import ModelOutput, load_verified
from app.models import Decision, ModelVersion, PolicyConfig, PolicyMethod, Prediction, ReviewStatus, TestRun, TestStatus, Transaction, User
from app.repositories.runs import next_scheduled_at
from app.schemas.registry import Artifact
from app.schemas.demo import ReplayControl
from app.schemas.runs import RunInput
from app.services import demo, registry, runs
from tests.smoke import PORT, request, running_api


def login(username, password, expected=200):
    return request("/api/auth/login", expected, data={
        "username": username, "password": password,
    }).get("access_token")


def csv_request(path, access, expected, body=None):
    options = {"Authorization": f"Bearer {access}", "Content-Type": "text/csv"}
    try:
        response = urlopen(Request(f"http://127.0.0.1:{PORT}{path}", data=body, headers=options), timeout=10)
    except HTTPError as error:
        response = error
    with response:
        contents = response.read()
        assert response.status == expected, (path, response.status, contents[:500])
        return json.loads(contents) if "application/json" in response.headers["Content-Type"] else contents


def seed(db, transaction_id, policy_id):
    from app.models.demo import DemoConfig

    # Registry and prediction fixtures exist only in this dedicated test database.
    model = ModelVersion(
        name="fixture", version="software-test", artifact_path="unused", calibrator_path="unused",
        feature_schema_json=["TransactionDT", "TransactionAmt", "V1"], metadata_json={"threshold": 0.5}, is_active=True,
    )
    db.add(model)
    db.flush()
    db.get(DemoConfig, 1).primary_model_id = model.id
    prediction = Prediction(
        transaction_id=transaction_id, model_version_id=model.id, policy_id=policy_id,
        calibrated_prob=0.6, predicted_prob=0.8, review_benefit=7, system_decision=Decision.REVIEW,
        review_status=ReviewStatus.PENDING_REVIEW,
    )
    db.add(prediction)
    db.commit()
    return model.id, prediction.id


def workflows(admin, analyst, dataset_name):
    admin_id = request("/api/auth/me", 200, admin)["id"]
    request("/api/users", 403, analyst)
    request("/api/manage/audit", 403, analyst)
    origin_check = Request(
        f"http://127.0.0.1:{PORT}/api/auth/me",
        headers={"Origin": "https://example.test", "Authorization": f"Bearer {analyst}"},
    )
    with urlopen(origin_check, timeout=8) as response:
        assert "Access-Control-Allow-Origin" not in response.headers
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Cache-Control"] == "no-store"
    request("/api/users/" + str(admin_id), 409, admin, {"is_active": False}, method="PATCH")
    request("/api/users/" + str(admin_id), 409, admin, {"role": "ANALYST"}, method="PATCH")

    temp_password = secrets.token_urlsafe(18)
    employee = request("/api/users", 201, admin, {
        "username": "checks-" + secrets.token_hex(6), "full_name": "Software test", "password": temp_password,
    })
    assert "password_hash" not in employee
    employee_token = login(employee["username"], temp_password)
    employee_path = "/api/users/" + str(employee["id"])
    request(employee_path, 200, admin, {"full_name": "Updated"}, method="PATCH")
    request(employee_path, 200, admin, {"is_active": False}, method="PATCH")
    request("/api/auth/me", 401, employee_token)
    request(employee_path, 200, admin, {"is_active": True}, method="PATCH")
    request("/api/auth/me", 401, employee_token)
    text_password = secrets.token_urlsafe(18)
    request(employee_path + "/password", 204, admin, {"password": text_password})
    login(employee["username"], temp_password, 401)
    assert login(employee["username"], text_password)
    request(employee_path, 200, admin, {"role": "ADMIN"}, method="PATCH")
    request(employee_path, 200, admin, {"role": "ANALYST"}, method="PATCH")

    csv_path = "/api/transactions/csv?name=" + dataset_name
    csv_request(csv_path, admin, 422, b"")
    csv_request(csv_path, admin, 422, b"TransactionDT,TransactionAmt,V1\n")
    csv_request(csv_path, admin, 422, b"Invalid,isFraud\n1,0\n")
    csv_request(csv_path, admin, 422, b"TransactionDT,TransactionAmt\xff")
    csv_request(csv_path, admin, 422, b'TransactionDT,TransactionAmt\n1,"unfinished')
    all_invalid = csv_request(csv_path + "&validate_only=true", admin, 200, b"TransactionDT,TransactionAmt,V1\n1,inf,1\n2,word,1\n3,,1\n")
    assert all_invalid["rejected"] == 3 and all_invalid["inserted"] == 0
    connection = HTTPConnection("127.0.0.1", PORT, timeout=8)
    connection.request("POST", csv_path, headers={"Authorization": f"Bearer {admin}",
                       "Content-Type": "text/csv", "Content-Length": str(256 * 1024 * 1024 + 1),
                       "Expect": "100-continue"})
    response = connection.getresponse()
    assert response.status == 413
    connection.close()
    csv_request(csv_path, analyst, 403, b"TransactionDT,TransactionAmt\n1,100\n")
    raw = b"TransactionAmt,V1,TransactionDT,isFraud,TransactionID\n100,1,8,1,A1\n200,1,9,0,A2\n-1,1,10,1,A3\n"
    preview = csv_request(csv_path + "&validate_only=true", admin, 200, raw)
    assert preview["valid"] == 2 and preview["inserted"] == 0 and preview["rejected"] == 1
    first = csv_request(csv_path, admin, 200, raw)
    assert first["inserted"] == 2 and first["rejected"] == 1
    assert csv_request(csv_path, admin, 200, raw)["duplicates"] == 2
    assert request("/api/transactions/datasets", 200, admin)[0]["row_count"] == 2
    request("/api/transactions?include_evaluation=true", 403, analyst)
    data = request("/api/transactions?include_evaluation=true&q=A1&amount_min=50", 200, admin)
    assert len(data) == 1 and data[0]["source_transaction_time"] == 8 and "ground_truth_class" not in data[0]
    request("/api/transactions/" + str(data[0]["id"]), 403, analyst)
    assert request("/api/transactions/" + str(data[0]["id"]) + "/evaluation", 200, admin)["ground_truth_class"] == 1
    request("/api/transactions/" + str(data[0]["id"]) + "/evaluation", 403, analyst)

    new_policy = {"name": "Test-" + dataset_name, "review_cost": 5, "false_block_cost": 40, "detect_rate": 0.8}
    request("/api/manage/policies", 403, analyst, new_policy)
    request("/api/manage/policies", 422, admin, {**new_policy, "review_cost": -1})
    request("/api/manage/policies", 422, admin, {**new_policy, "detect_rate": 1.01})
    p1 = request("/api/manage/policies", 201, admin, new_policy)
    p2 = request("/api/manage/policies", 201, admin, {**new_policy, "review_cost": 6})
    assert p2["version"] == p1["version"] + 1 and request("/api/manage/policies/" + str(p1["id"]), 200, admin)["review_cost"] == 5
    assert request("/api/manage/models/approved", 200, admin) == []
    request("/api/manage/models/register/arbitrary", 404, admin, {})
    operational = request("/api/transactions", 201, analyst, {
        "source_type": "MANUAL", "source_reference": dataset_name, "amount": 75, "features_json": {"V1": 1},
    })
    txid = operational["id"]
    request("/api/predict", 503, analyst, {"transaction_id": txid})
    assert request(f"/api/transactions/{txid}/predictions", 200, analyst) == []
    search_reference = dataset_name + " %_' <em>text</em>"
    search_row = request("/api/transactions", 201, analyst, {
        "source_type": "MANUAL", "source_reference": search_reference, "amount": 75, "features_json": {},
    })
    path = "/api/transactions?" + urlencode({"q": search_reference, "limit": 1})
    rows = request(path, 200, analyst)
    assert [row["id"] for row in rows] == [search_row["id"]]
    assert rows[0]["source_reference"] == search_reference
    assert request(path + "&offset=1", 200, analyst) == []

    with Session(engine()) as db:
        threshold = db.scalar(select(PolicyConfig.id).where(PolicyConfig.decision_method == PolicyMethod.ARTIFACT_THRESHOLD))
        model_id, review_id = seed(db, txid, threshold)
    request(f"/api/manage/models/{model_id}/activate", 503, admin, {})
    request("/api/runs", 503, admin, {
        "name": "Unavailable", "test_type": "BATCH", "dataset_key": first["dataset_key"],
        "model_version_id": model_id, "policy_id": threshold,
    })

    def claim(token):
        from urllib.error import HTTPError
        call = Request(f"http://127.0.0.1:{PORT}/api/reviews/{review_id}/claim",
                       headers={"Authorization": f"Bearer {token}"}, data=b"{}")
        try:
            with urlopen(call, timeout=8) as response:
                return response.status, token
        except HTTPError as error:
            return error.code, token

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = list(pool.map(claim, [admin, analyst]))
    assert sorted(status for status, _ in attempts) == [200, 409]
    holder = next(access for status, access in attempts if status == 200)
    request(f"/api/reviews/{review_id}/decision", 422, holder, {"decision": "ESCALATE", "note": ""})
    request(f"/api/reviews/{review_id}/decision", 200, holder, {"decision": "ESCALATE", "note": "Software test"})
    request(f"/api/reviews/{review_id}/claim", 409, analyst, {})
    request(f"/api/reviews/{review_id}/claim", 200, admin, {})
    def complete():
        call = Request(
            f"http://127.0.0.1:{PORT}/api/reviews/{review_id}/decision",
            headers={"Authorization": f"Bearer {admin}", "Content-Type": "application/json"},
            data=json.dumps({"decision": "APPROVE_LEGIT", "note": "Software test"}).encode(),
        )
        try:
            with urlopen(call, timeout=8) as response:
                return response.status
        except HTTPError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        completions = [pool.submit(complete), pool.submit(complete)]
        assert sorted(item.result() for item in completions) == [200, 409]
    history = request("/api/reviews/history?transaction_id=" + str(txid), 200, analyst)
    assert [r["to_status"] for r in history] == ["RESOLVED", "IN_PROGRESS", "ESCALATED", "IN_PROGRESS"]
    visible = request("/api/reviews", 200, analyst)[0]
    assert not {"ground_truth_class", "model_name", "model_version_id", "policy_id"} & visible.keys()
    summary = request("/api/dashboard", 200, analyst)
    with Session(engine()) as db:
        count = db.scalar(select(func.count()).select_from(Transaction).where(Transaction.evaluation_only.is_(False)))
        assert summary["total"] == count and summary["decisions"]["REVIEW"] >= 1
    assert request("/api/manage/audit", 200, admin)
    with Session(engine()) as db:
        previous = db.get(Prediction, review_id)
        db.add(Prediction(
            transaction_id=txid, model_version_id=model_id, policy_id=threshold,
            system_decision=Decision.APPROVE, review_status=ReviewStatus.NOT_REQUIRED,
            predicted_at=previous.predicted_at,
        ))
        db.commit()
    latest = request("/api/dashboard", 200, analyst)
    assert latest["total"] == summary["total"] and latest["evaluated"] == summary["evaluated"]
    assert latest["prediction_count"] == summary["prediction_count"] + 1
    assert latest["decisions"]["APPROVE"] == summary["decisions"]["APPROVE"] + 1
    assert latest["review_states"]["RESOLVED"] == summary["review_states"]["RESOLVED"]
    return first["dataset_key"], admin_id, model_id, p1["id"], threshold


def worker_fixture(dataset, admin_id, model_id, cost_id, threshold):
    with Session(engine(), expire_on_commit=False) as db:
        admin = db.get(User, admin_id)
        cost = db.get(PolicyConfig, cost_id)
        cost.is_active = True
        db.commit()

        def sample_score(model, record, history=None):
            probability = 0.7 if record["TransactionAmt"] == 100 else 0.3
            return ModelOutput(threshold=0.5, predicted_prob=probability, calibrated_prob=probability)

        with patch("app.services.runs.assert_model_ready"), patch(
            "app.services.predictions.NotebookAdapter.predict", side_effect=sample_score
        ), patch("app.services.history.history_for", return_value=None), patch("app.services.runs.history_for", return_value=None):
            batch = RunInput(name="Software batch", test_type="BATCH", dataset_key=dataset,
                             model_version_id=model_id, policy_id=cost.id, limit=2, review_limit=1)
            run = runs.start(db, admin, batch)
            assert runs.next_step(db, datetime.now(timezone.utc))
            db.refresh(run)
            assert run.status == TestStatus.COMPLETED and run.metrics_json["success"] == 2
            assert run.metrics_json["classification"]["confusion_matrix"] == {"tn": 1, "fp": 0, "fn": 0, "tp": 1}
            assert run.metrics_json["policy"]["decision_counts"]["REVIEW"] == 1
            another = runs.start(db, admin, batch)
            assert runs.next_step(db, datetime.now(timezone.utc))
            replay = runs.start(db, admin, RunInput(name="Software replay", test_type="REPLAY",
                                dataset_key=dataset, model_version_id=model_id, policy_id=threshold, limit=2, rate=1))
            # An interrupted DB transaction leaves the cursor and predictions unchanged.
            class Interrupted(BaseException):
                pass

            with patch("app.services.runs.evaluate_transaction", side_effect=Interrupted):
                try:
                    runs.next_step(db, datetime.now(timezone.utc))
                except Interrupted:
                    db.rollback()
                else:
                    raise AssertionError("Expected interruption")
            db.refresh(replay)
            assert replay.status == TestStatus.PENDING and replay.metrics_json["remaining"] == 2
            assert runs.next_step(db, datetime.now(timezone.utc))
            db.refresh(replay)
            assert replay.status == TestStatus.RUNNING and replay.metrics_json["remaining"] == 1
            due = replay.next_step_at
            replay_id = replay.id
            assert not runs.next_step(db, due - timedelta(milliseconds=500))
            db.commit()
            # Resume from the persisted cursor with a fresh worker session.
            with Session(engine()) as restarted:
                assert runs.next_step(restarted, due)
                finished = restarted.get(TestRun, replay_id)
                assert finished.status == TestStatus.COMPLETED
                assert finished.metrics_json["success"] == 2 and finished.metrics_json["remaining"] == 0
                ids = restarted.scalars(select(Prediction.transaction_id).where(
                    Prediction.test_run_id == replay_id
                )).all()
                assert len(set(ids)) == len(ids) == 2
            stopped = runs.start(db, admin, RunInput(name="Cancellation fixture", test_type="REPLAY",
                                 dataset_key=dataset, model_version_id=model_id, policy_id=threshold, limit=2, rate=1))
            assert runs.cancel(db, admin, stopped.id).status == TestStatus.CANCELLED

        group_id = str(uuid4())
        model = db.get(ModelVersion, model_id)
        secondary = ModelVersion(name="secondary-fixture", version=model.version, artifact_path=model.artifact_path,
                                 feature_schema_json=model.feature_schema_json, metadata_json=model.metadata_json,
                                 is_active=True)
        db.add(secondary)
        db.flush()
        shared = {"group_id": group_id, "analyst_replay": True, "scenario": "Vừa",
                  "scenario_policy_id": cost.id}
        with patch("app.services.runs.assert_model_ready"), patch(
            "app.services.runs.NotebookAdapter.predict_many",
            side_effect=lambda model, records, history=None: [sample_score(model, record) for record in records],
        ), patch("app.services.runs.history_for", return_value=None):
            for version, policy_id in ((model, cost.id), (secondary, threshold)):
                runs.start(db, admin, RunInput(name="Software group", test_type="REPLAY", dataset_key=dataset,
                           model_version_id=version.id, policy_id=policy_id, limit=2), group_config=shared)
            db.commit()
            demo.control(db, group_id, ReplayControl(action="pause"), admin)
            assert not runs.next_step(db, datetime.now(timezone.utc))
            demo.control(db, group_id, ReplayControl(action="speed", rate=5), admin)
            demo.control(db, group_id, ReplayControl(action="resume"), admin)
            for _ in range(4):
                due = next_scheduled_at(db, runs.LIVE)
                assert runs.next_step(db, max(due, datetime.now(timezone.utc)))
            assert all(run.status == TestStatus.COMPLETED for run in demo.get_group(db, group_id))
        return run.id, another.id, group_id, secondary.id


def rejected_artifacts():
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "candidate.joblib").write_bytes(b"untrusted and never sent to Joblib")
        for name in ("../outside.joblib", "candidate.joblib"):
            try:
                load_verified(root, name, "0" * 64)
            except ValueError:
                continue
            raise AssertionError("Artifact should be rejected before deserialization.")


def registry_lifecycle():
    # Stub artifact checks only; all registry operations below use real PostgreSQL rows.
    with Session(engine(), expire_on_commit=False) as db, patch(
        "app.services.registry.inspect_version", return_value=(0.5, ["TransactionDT", "TransactionAmt", "V1"]),
    ):
        admin = db.scalar(select(User).where(User.username == "admin"))
        model_kind = "ieee"
        old = registry.register(db, model_kind, Artifact(version="fixture-before", sha256="a" * 64), actor=admin)
        newest = registry.register(db, model_kind, Artifact(version="fixture-after", sha256="b" * 64), actor=admin, activate=True)
        assert newest.is_active and not old.is_active
        again = registry.register(db, model_kind, Artifact(version="fixture-before", sha256="a" * 64), actor=admin, activate=True)
        assert again.id == old.id and old.is_active and not newest.is_active
        try:
            registry.register(db, model_kind, Artifact(version="fixture-before", sha256="c" * 64), actor=admin)
        except AppError as error:
            assert error.status_code == 409
        else:
            raise AssertionError("Expected immutable model version")
        db.rollback()


def main():
    rejected_artifacts()
    assert settings().demo_enabled
    assert settings().postgres_db.startswith(("dacn_phase3_", "dacn_p4_")), "Use an isolated demo copy."
    subprocess.run([sys.executable, "-B", "-m", "alembic", "upgrade", "head"], check=True)
    config = settings()
    admin_password = config.demo_admin_password.get_secret_value()
    analyst_password = config.demo_analyst_password.get_secret_value()
    with running_api():
        admin = login("admin", admin_password)
        analyst = login("analyst", analyst_password)
        expired = jwt.encode(
            {"sub": "1", "iss": "dacn-web-demo", "iat": 1, "exp": 2, "ver": 0},
            config.jwt_secret.get_secret_value(), algorithm="HS256",
        )
        request("/api/auth/me", 401, expired)
        inputs = workflows(admin, analyst, "software-" + secrets.token_hex(5))
    registry_lifecycle()
    one, two, group_id, secondary_id = worker_fixture(*inputs)
    with running_api():
        assert request(f"/api/runs/compare?ids={one}&ids={two}", 200, admin)["comparable"]
        rows = request(f"/api/runs/{one}/results", 200, admin)
        assert len(rows) == 2 and "ground_truth_class" in rows[0]
        request(f"/api/runs/{one}/results", 403, analyst)
        contents = csv_request(f"/api/runs/{one}/export", admin, 200)
        assert b"model_version_id" in contents and b"ground_truth_class" in contents
        group_path = f"/api/demo/groups/{group_id}"
        assert any(row["group_id"] == group_id for row in request("/api/demo/groups", 200, admin))
        hidden = request(group_path + "/results?newest=true", 200, admin)
        assert len(hidden) == 2 and all(len(row["predictions"]) == 2 and "ground_truth_class" not in row for row in hidden)
        revealed = request(group_path + "/results?reveal=true&differences=true", 200, admin)
        assert revealed and all("ground_truth_class" in row for row in revealed)
        request(group_path + "/results?reveal=true", 403, analyst)
        first_feed = request("/api/reviews/feed", 200, analyst)
        assert first_feed and all("model_version_id" not in item for item in first_feed)
        with Session(engine()) as db:
            from app.models.demo import DemoConfig

            db.get(DemoConfig, 1).primary_model_id = secondary_id
            db.commit()
        second_feed = request("/api/reviews/feed", 200, analyst)
        assert {item["transaction_id"] for item in first_feed} == {item["transaction_id"] for item in second_feed}
        assert {item["id"] for item in first_feed}.isdisjoint(item["id"] for item in second_feed)
    for secret in ("DEMO_ADMIN_PASSWORD", "DEMO_ANALYST_PASSWORD"):
        os.environ.pop(secret)
    os.environ["APP_ENV"] = "production"
    with running_api():
        login("admin", admin_password, 401)
        request("/api/auth/me", 401, analyst)
    print("PASS: accounts, roles, CSV, reviews, registry, fixture worker and grouped results, export and production isolation.")


if __name__ == "__main__":
    main()
