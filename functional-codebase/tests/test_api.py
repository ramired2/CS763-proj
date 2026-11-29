# Tool: Luna-6 GPT
#
# Prompt summary:   Create a FastAPI app given the requirements outlined in
#                   projectPortalDomain which was edited to only have the
#                   Domain 3 information with 9 test cases. Security testing was
#                   added.
#
# AI Contribution: 99%
#
# Human Modifications: Added quick comments describing the purpose of each def
#                       moved import for TestClient bc of lint error
#

import base64
import os
from copy import deepcopy
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.main import (
    API_PREFIX,
    app,
    create_store,
    load_database_state,
    rate_limit_buckets,
)
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient

client = TestClient(app)
ISSUER = "https://tests.example"
AUDIENCE = "evaluation-gateway-tests"
PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PRIVATE_PEM = PRIVATE_KEY.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption(),
)
EC_PRIVATE_KEY = ec.generate_private_key(ec.SECP256R1())
EC_PRIVATE_PEM = EC_PRIVATE_KEY.private_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PrivateFormat.PKCS8,
    encryption_algorithm=serialization.NoEncryption(),
)
EC_PUBLIC_PEM = (
    EC_PRIVATE_KEY.public_key()
    .public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    .decode("ascii")
)
PUBLIC_PEM = (
    PRIVATE_KEY.public_key()
    .public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    .decode("ascii")
)


def auth_headers(
    user_id: str = "faculty-501",
    *,
    role: str | None = None,
    algorithm: str = "RS256",
    issuer: str = ISSUER,
    audience: str = AUDIENCE,
    expires_delta: timedelta = timedelta(minutes=5),
) -> dict[str, str]:
    token_role = role or {
        "faculty-501": "faculty_instructor",
        "faculty-unused": "faculty_instructor",
        "student-001": "student_peer",
        "student-002": "student_peer",
        "admin-001": "admin",
        "faculty-lab": "faculty_instructor",
    }.get(user_id, "student_peer")
    token = jwt.encode(
        {
            "sub": user_id,
            "iss": issuer,
            "aud": audience,
            "exp": datetime.now(UTC) + expires_delta,
            "roles": [token_role],
        },
        PRIVATE_PEM,
        algorithm=algorithm,
    )
    return {"Authorization": f"Bearer {token}"}


# reset the store before ea test
@pytest.fixture(autouse=True)
def reset_store(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_JWT_PUBLIC_KEY", PUBLIC_PEM)
    monkeypatch.setenv("AUTH_JWT_ISSUER", ISSUER)
    monkeypatch.setenv("AUTH_JWT_AUDIENCE", AUDIENCE)
    monkeypatch.setenv(
        "REVIEW_ENCRYPTION_KEY", base64.b64encode(os.urandom(32)).decode()
    )
    rate_limit_buckets.clear()
    app.state.store = deepcopy(create_store())


# retrieve a submitted evaluation for a project
def test_retrieving_a_submitted_evaluation() -> None:
    response = client.get(
        f"{API_PREFIX}/projects/project-101/reviews",
        headers=auth_headers(),
    )

    assert response.status_code == 200
    reviews = response.json()
    assert {review["review_id"] for review in reviews} == {"review-101", "review-102"}
    assert all(review["scores"] for review in reviews)
    assert "reviewer_sub" not in next(
        review for review in reviews if review["review_id"] == "review-102"
    )


# submit an individual evaluation
def test_submitting_an_individual_evaluation() -> None:
    response = client.post(
        f"{API_PREFIX}/projects/project-101/reviews",
        json={
            "scores": [
                {
                    "criterion_id": "criterion-analysis",
                    "score": 4,
                    "feedback": "Reasoning is clear.",
                },
                {
                    "criterion_id": "criterion-design",
                    "score": 4,
                    "feedback": "The design is complete.",
                },
            ],
        },
        headers=auth_headers("student-001"),
    )

    assert response.status_code == 201
    review = response.json()
    assert review["project_id"] == "project-101"
    assert review["reviewer_role"] == "student_peer"
    assert review["scores"][0]["feedback"] == "Reasoning is clear."
    assert review["reviewer_sub"] == "student-001"
    assert app.state.store["reviews"][review["review_id"]]["scores"][0][
        "feedback"
    ].startswith("enc:v1:")


# edit a rubric that is not in use
def test_editing_a_rubric_that_is_not_in_use() -> None:
    response = client.put(
        f"{API_PREFIX}/rubrics/rubric-102",
        json={"name": "Updated rubric", "description": "Updated description."},
        headers=auth_headers("faculty-unused"),
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated rubric"
    assert response.json()["description"] == "Updated description."


# delete a rubric that is not in use
def test_deleting_a_rubric_that_is_not_in_use() -> None:
    response = client.delete(
        f"{API_PREFIX}/rubrics/rubric-102",
        headers=auth_headers("faculty-unused"),
    )

    assert response.status_code == 204
    assert "rubric-102" not in app.state.store["rubrics"]


# create a new evaluation schema
def test_creating_an_evaluation_schema() -> None:
    response = client.post(
        f"{API_PREFIX}/rubrics",
        json={
            "name": "CS503 rubric",
            "description": "Rubric for the CS503 course.",
            "scope_type": "course",
            "scope_id": "CS503",
            "criteria": [
                {
                    "name": "Research",
                    "description": "Research quality.",
                    "weight": 0.7,
                    "max_points": 5,
                },
                {
                    "name": "Communication",
                    "description": "Communication quality.",
                    "weight": 0.3,
                    "max_points": 5,
                },
            ],
        },
        headers=auth_headers(),
    )
    assert response.status_code == 201
    rubric = response.json()
    assert rubric["scope_type"] == "course"
    assert rubric["scope_id"] == "CS503"
    assert len(rubric["criteria"]) == 2


# retrieve an aggregated summary report for a project
def test_retrieving_an_aggregated_summary_report_for_a_project() -> None:
    response = client.get(
        f"{API_PREFIX}/projects/project-101/summary",
        headers=auth_headers(),
    )

    assert response.status_code == 200
    summary = response.json()
    assert summary["project_id"] == "project-101"
    for role in ("faculty_instructor", "student_peer"):
        assert set(summary[role]) == {
            "statistics",
            "mean_scores",
            "grade_distribution",
        }
        assert summary[role]["statistics"]["review_count"] == 1
        assert summary[role]["mean_scores"]["overall_weighted_grade"] > 0
        assert sum(summary[role]["grade_distribution"].values()) == 1


def test_student_can_read_aggregate_summary_but_not_other_raw_reviews() -> None:
    headers = auth_headers("student-001")
    summary = client.get(
        f"{API_PREFIX}/projects/project-101/summary",
        headers=headers,
    )
    assert summary.status_code == 200
    assert set(summary.json()) == {
        "project_id",
        "faculty_instructor",
        "student_peer",
    }
    assert all(
        "weighted_grade_trend" not in summary.json()[role]["statistics"]
        for role in ("faculty_instructor", "student_peer")
    )

    listed_reviews = client.get(
        f"{API_PREFIX}/projects/project-101/reviews",
        headers=headers,
    )
    assert listed_reviews.status_code == 200
    assert [item["review_id"] for item in listed_reviews.json()] == ["review-102"]
    assert listed_reviews.json()[0]["reviewer_sub"] == "student-001"

    own_review = client.get(
        f"{API_PREFIX}/projects/project-101/reviews/review-102",
        headers=headers,
    )
    assert own_review.status_code == 200
    assert own_review.json()["reviewer_sub"] == "student-001"

    other_review = client.get(
        f"{API_PREFIX}/projects/project-101/reviews/review-101",
        headers=headers,
    )
    assert other_review.status_code == 404


def test_review_role_is_taken_from_token_not_request_body() -> None:
    response = client.post(
        f"{API_PREFIX}/projects/project-101/reviews",
        json={
            "scores": [
                {
                    "criterion_id": "criterion-analysis",
                    "score": 3,
                    "feedback": "Good work.",
                },
                {
                    "criterion_id": "criterion-design",
                    "score": 3,
                    "feedback": "Good work.",
                },
            ]
        },
        headers=auth_headers("student-001"),
    )
    assert response.status_code == 201
    assert response.json()["reviewer_role"] == "student_peer"
    assert response.json()["reviewer_sub"] == "student-001"

    spoofed_body = {
        "reviewer_role": "faculty_instructor",
        "scores": [
            {
                "criterion_id": "criterion-analysis",
                "score": 3,
                "feedback": "Good work.",
            },
            {
                "criterion_id": "criterion-design",
                "score": 3,
                "feedback": "Good work.",
            },
        ],
    }
    response = client.post(
        f"{API_PREFIX}/projects/project-101/reviews",
        json=spoofed_body,
        headers=auth_headers("student-001"),
    )
    assert response.status_code == 422

    role_mismatch = client.get(
        f"{API_PREFIX}/projects/project-101/reviews",
        headers=auth_headers("student-001", role="faculty_instructor"),
    )
    assert role_mismatch.status_code == 401

    faculty_review = client.post(
        f"{API_PREFIX}/projects/project-101/reviews",
        json={
            "scores": [
                {
                    "criterion_id": "criterion-analysis",
                    "score": 3,
                    "feedback": "Faculty feedback.",
                },
                {
                    "criterion_id": "criterion-design",
                    "score": 3,
                    "feedback": "Faculty feedback.",
                },
            ]
        },
        headers=auth_headers("faculty-501"),
    )
    assert faculty_review.status_code == 201
    assert faculty_review.json()["reviewer_role"] == "faculty_instructor"


def test_faculty_scopes_and_admin_authorization() -> None:
    reviews_url = f"{API_PREFIX}/projects/project-101/reviews"
    faculty_reviews = client.get(reviews_url, headers=auth_headers("faculty-lab"))
    assert faculty_reviews.status_code == 200
    assert {review["review_id"] for review in faculty_reviews.json()} == {
        "review-101",
        "review-102",
    }
    assert "reviewer_sub" not in next(
        review
        for review in faculty_reviews.json()
        if review["review_id"] == "review-102"
    )
    faculty_detail = client.get(
        f"{API_PREFIX}/projects/project-101/reviews/review-102",
        headers=auth_headers("faculty-lab"),
    )
    assert faculty_detail.status_code == 200
    assert "reviewer_sub" not in faculty_detail.json()

    lab_report = client.get(
        f"{API_PREFIX}/reports?lab_id=lab-cybersec",
        headers=auth_headers("faculty-lab"),
    )
    assert lab_report.status_code == 200
    assert {project["project_id"] for project in lab_report.json()["projects"]} == {
        "project-101",
        "project-102",
    }
    course_report = client.get(
        f"{API_PREFIX}/reports?course_id=CS501",
        headers=auth_headers("faculty-501"),
    )
    assert course_report.status_code == 200
    assert {project["project_id"] for project in course_report.json()["projects"]} == {
        "project-101",
        "project-102",
    }

    out_of_scope_reviews = client.get(
        reviews_url,
        headers=auth_headers("faculty-unused"),
    )
    assert out_of_scope_reviews.status_code == 404

    admin_review = client.get(
        f"{API_PREFIX}/projects/project-101/reviews/review-102",
        headers=auth_headers("admin-001"),
    )
    assert admin_review.status_code == 200
    assert admin_review.json()["reviewer_sub"] == "student-001"

    rubric_body = {
        "name": "Admin rubric",
        "description": "Created by admin.",
        "scope_type": "course",
        "scope_id": "CS502",
        "criteria": [
            {
                "name": "Research",
                "description": "Research quality.",
                "weight": 1.0,
                "max_points": 5,
            }
        ],
    }
    student_rubric_create = client.post(
        f"{API_PREFIX}/rubrics",
        json=rubric_body,
        headers=auth_headers("student-001"),
    )
    assert student_rubric_create.status_code == 403
    create_rubric = client.post(
        f"{API_PREFIX}/rubrics",
        json=rubric_body,
        headers=auth_headers("admin-001"),
    )
    assert create_rubric.status_code == 201
    rubric_id = create_rubric.json()["rubric_id"]
    update_rubric = client.put(
        f"{API_PREFIX}/rubrics/{rubric_id}",
        json={"name": "Updated by admin"},
        headers=auth_headers("admin-001"),
    )
    assert update_rubric.status_code == 200
    delete_rubric = client.delete(
        f"{API_PREFIX}/rubrics/{rubric_id}",
        headers=auth_headers("admin-001"),
    )
    assert delete_rubric.status_code == 204

    student_rubric = client.put(
        f"{API_PREFIX}/rubrics/rubric-102",
        json={"name": "Student change"},
        headers=auth_headers("student-001"),
    )
    assert student_rubric.status_code == 403
    student_rubric_delete = client.delete(
        f"{API_PREFIX}/rubrics/rubric-102",
        headers=auth_headers("student-001"),
    )
    assert student_rubric_delete.status_code == 403


# retrieve a specific review for a project
def test_retrieving_a_specific_review_for_a_project() -> None:
    response = client.get(
        f"{API_PREFIX}/projects/project-101/reviews/review-101",
        headers=auth_headers(),
    )

    assert response.status_code == 200
    review = response.json()
    assert review["review_id"] == "review-101"
    assert review["reviewer_role"] == "faculty_instructor"
    assert review["reviewer_sub"] == "faculty-501"


# edit a specific review for a project
def test_editing_a_specific_review_for_a_project() -> None:
    response = client.put(
        f"{API_PREFIX}/projects/project-101/reviews/review-101",
        json={
            "scores": [
                {
                    "criterion_id": "criterion-analysis",
                    "score": 3,
                    "feedback": "Updated analysis feedback.",
                },
                {
                    "criterion_id": "criterion-design",
                    "score": 4,
                    "feedback": "Updated design feedback.",
                },
            ]
        },
        headers=auth_headers(),
    )

    assert response.status_code == 200
    review = response.json()
    assert review["scores"][0]["score"] == 3
    assert review["scores"][0]["feedback"] == "Updated analysis feedback."


# remove a specific review for a project
def test_removing_a_specific_review_for_a_project() -> None:
    response = client.delete(
        f"{API_PREFIX}/projects/project-101/reviews/review-101",
        headers=auth_headers(),
    )

    assert response.status_code == 204
    assert "review-101" not in app.state.store["reviews"]


def test_api_requires_valid_asymmetric_jwt_claims() -> None:
    url = f"{API_PREFIX}/projects/project-101/reviews"
    assert client.get(url).status_code == 401
    assert (
        client.get(url, headers=auth_headers(issuer="wrong-issuer")).status_code == 401
    )
    assert (
        client.get(url, headers=auth_headers(audience="wrong-audience")).status_code
        == 401
    )
    assert (
        client.get(
            url,
            headers=auth_headers(expires_delta=timedelta(seconds=-1)),
        ).status_code
        == 401
    )

    hmac_token = jwt.encode(
        {
            "sub": "faculty-501",
            "iss": ISSUER,
            "aud": AUDIENCE,
            "exp": datetime.now(UTC) + timedelta(minutes=5),
            "roles": ["faculty_instructor"],
        },
        "not-a-public-key-that-is-at-least-32-bytes",
        algorithm="HS256",
    )
    response = client.get(url, headers={"Authorization": f"Bearer {hmac_token}"})
    assert response.status_code == 401
    none_token = jwt.encode(
        {
            "sub": "faculty-501",
            "iss": ISSUER,
            "aud": AUDIENCE,
            "exp": datetime.now(UTC) + timedelta(minutes=5),
            "roles": ["faculty_instructor"],
        },
        key="",
        algorithm="none",
    )
    response = client.get(url, headers={"Authorization": f"Bearer {none_token}"})
    assert response.status_code == 401

    missing_exp_token = jwt.encode(
        {"sub": "faculty-501", "iss": ISSUER, "aud": AUDIENCE},
        PRIVATE_PEM,
        algorithm="RS256",
    )
    response = client.get(url, headers={"Authorization": f"Bearer {missing_exp_token}"})
    assert response.status_code == 401
    missing_role_token = jwt.encode(
        {
            "sub": "faculty-501",
            "iss": ISSUER,
            "aud": AUDIENCE,
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        PRIVATE_PEM,
        algorithm="RS256",
    )
    response = client.get(
        url, headers={"Authorization": f"Bearer {missing_role_token}"}
    )
    assert response.status_code == 401


def test_es256_tokens_are_supported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_JWT_PUBLIC_KEY", EC_PUBLIC_PEM)
    token = jwt.encode(
        {
            "sub": "faculty-501",
            "iss": ISSUER,
            "aud": AUDIENCE,
            "exp": datetime.now(UTC) + timedelta(minutes=5),
            "roles": ["faculty_instructor"],
        },
        EC_PRIVATE_PEM,
        algorithm="ES256",
    )
    response = client.get(
        f"{API_PREFIX}/projects/project-101/reviews",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200


def test_base64_encoded_pem_public_key_is_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    encoded_public_key = base64.b64encode(PUBLIC_PEM.encode()).decode()
    monkeypatch.setenv("AUTH_JWT_PUBLIC_KEY", f"base64:{encoded_public_key}")
    response = client.get(
        f"{API_PREFIX}/projects/project-101/reviews",
        headers=auth_headers(),
    )
    assert response.status_code == 200


def test_existing_users_roles_and_row_ownership_are_enforced() -> None:
    url = f"{API_PREFIX}/projects/project-101/reviews/review-102"
    assert client.get(url, headers=auth_headers("unknown-user")).status_code == 401
    assert client.get(url, headers=auth_headers("student-002")).status_code == 404

    response = client.put(
        url,
        json={
            "scores": [
                {
                    "criterion_id": "criterion-analysis",
                    "score": 3,
                    "feedback": "New feedback.",
                },
                {
                    "criterion_id": "criterion-design",
                    "score": 3,
                    "feedback": "New feedback.",
                },
            ]
        },
        headers=auth_headers("student-002"),
    )
    assert response.status_code == 403
    response = client.delete(url, headers=auth_headers("student-002"))
    assert response.status_code == 403

    response = client.get(
        f"{API_PREFIX}/projects/project-101/summary",
        headers=auth_headers("student-001"),
    )
    assert response.status_code == 200
    report_response = client.get(
        f"{API_PREFIX}/reports",
        headers=auth_headers("student-001"),
    )
    assert report_response.status_code == 403


def test_invalid_review_ids_are_rejected() -> None:
    response = client.post(
        f"{API_PREFIX}/projects/project-101/reviews",
        json={
            "scores": [
                {
                    "criterion_id": "criterion-analysis",
                    "score": 3,
                    "feedback": "Good work.",
                },
                {
                    "criterion_id": "criterion-design",
                    "score": 3,
                    "feedback": "Good work.",
                },
            ],
        },
        headers=auth_headers("student-001"),
    )
    assert response.status_code == 201
    assert response.json()["reviewer_role"] == "student_peer"

    response = client.get(
        f"{API_PREFIX}/projects/project-101/reviews/does-not-exist",
        headers=auth_headers(),
    )
    assert response.status_code == 404
    response = client.get(
        f"{API_PREFIX}/projects/project-102/reviews/review-102",
        headers=auth_headers(),
    )
    assert response.status_code == 404


def test_rubric_weights_cannot_exceed_one() -> None:
    response = client.post(
        f"{API_PREFIX}/rubrics",
        json={
            "name": "Invalid rubric",
            "description": "Weights exceed one.",
            "scope_type": "course",
            "scope_id": "CS503",
            "criteria": [
                {
                    "name": "Research",
                    "description": "Research quality.",
                    "weight": 0.8,
                    "max_points": 5,
                },
                {
                    "name": "Communication",
                    "description": "Communication quality.",
                    "weight": 0.3,
                    "max_points": 5,
                },
            ],
        },
        headers=auth_headers(),
    )
    assert response.status_code == 422


def test_write_endpoints_validate_feedback_and_score_bounds() -> None:
    body = {
        "scores": [
            {
                "criterion_id": "criterion-analysis",
                "score": 5,
                "feedback": "Valid feedback.",
            },
            {
                "criterion_id": "criterion-design",
                "score": 3,
                "feedback": "Valid feedback.",
            },
        ],
    }
    response = client.post(
        f"{API_PREFIX}/projects/project-101/reviews",
        json=body,
        headers=auth_headers("student-001"),
    )
    assert response.status_code == 422

    body["scores"][0]["score"] = 3
    body["scores"][0]["feedback"] = "Unsafe <markup>"
    response = client.post(
        f"{API_PREFIX}/projects/project-101/reviews",
        json=body,
        headers=auth_headers("student-001"),
    )
    assert response.status_code == 422


def test_request_body_size_is_limited() -> None:
    response = client.post(
        f"{API_PREFIX}/rubrics",
        content=b"x" * (64 * 1024 + 1),
        headers=auth_headers(),
    )
    assert response.status_code == 413


def test_database_state_queries_use_static_sql_and_bound_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    malicious_value = "value'); DROP TABLE users; --"
    payload = {"users": {}, "reviews": {}, "untrusted": malicious_value}
    monkeypatch.setattr("app.main.create_store", lambda: payload)

    class FakeCursor:
        def fetchone(self) -> dict[str, object]:
            return {"payload": payload}

    class FakeConnection:
        def __init__(self) -> None:
            self.executed: list[tuple[object, object]] = []

        def execute(self, query: object, params: object = None) -> FakeCursor:
            self.executed.append((query, params))
            return FakeCursor()

        def rollback(self) -> None:
            pass

        def close(self) -> None:
            pass

    connection = FakeConnection()
    monkeypatch.setattr("app.main.connect", lambda *args, **kwargs: connection)

    loaded_connection, _ = load_database_state("postgresql://test")

    assert loaded_connection is connection
    assert len(connection.executed) == 4
    assert all(isinstance(query, str) for query, _ in connection.executed)
    assert all(
        malicious_value not in query
        for query, _ in connection.executed
        if isinstance(query, str)
    )
    assert (
        "CREATE TABLE IF NOT EXISTS evaluation_gateway_state"
        in connection.executed[0][0]
    )
    assert "INSERT INTO evaluation_gateway_state" in connection.executed[2][0]
    assert "SELECT payload FROM evaluation_gateway_state" in connection.executed[3][0]
    create_query = connection.executed[0][0]
    insert_query, insert_params = connection.executed[2]
    select_query, select_params = connection.executed[3]
    assert isinstance(create_query, str)
    assert isinstance(insert_query, str)
    assert isinstance(select_query, str)
    assert insert_params[0] == 1
    assert insert_params[1].obj == payload
    assert select_params == (1,)
