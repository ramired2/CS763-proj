# # Tool: Luna-6 GPT
#
# Prompt summary:   Create a FastAPI app given the requirements outlined in
#                   projectPortalDomain which was edited to only have the
#                   Domain 3 information with 9 test cases. Added a databse compoenent
#                   using PostgreSQL to store data and security measures were added
#                   to ensure some data encrypted and actions are only accessible to
#                   allowed users.
#
# AI Contribution: 99%
#
# Human Modifications:  Added quick comments describing the purpose of each
#                       function and class, remove unused json import, and
#                       use datetime.UTC for now_utc()
#

from __future__ import annotations

import base64
import binascii
import logging
import os
import time
from collections import defaultdict, deque
from datetime import UTC, datetime
from statistics import fmean, pstdev
from typing import Annotated, Any, Literal
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    status,
)
from psycopg import Connection, connect
from psycopg import Error as PsycopgError
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

API_PREFIX = "/api/v1/evaluations"
STATE_LOCK_ID = 7632026
MAX_REQUEST_BYTES = 64 * 1024
RATE_LIMIT_REQUESTS = 600
RATE_LIMIT_WINDOW_SECONDS = 60
ReviewRole = Literal["faculty_instructor", "student_peer"]
ScopeType = Literal["project", "course", "lab"]
logger = logging.getLogger(__name__)
rate_limit_buckets: dict[str, deque[float]] = defaultdict(deque)

RouteIdentifier = Annotated[
    str,
    Path(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    ),
]
Identifier = Annotated[
    str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
]
RequiredText = Annotated[str, Field(min_length=1, max_length=500)]
FeedbackText = Annotated[
    str,
    Field(
        min_length=1,
        max_length=1000,
        pattern=r"^[A-Za-z0-9 \t\r\n.,!?;:'()\-]+$",
    ),
]


class InputModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


# create new ID
def new_id() -> str:
    return str(uuid4())


# return UTC timestamp
def now_utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


# single criteria in a rubric
class Criterion(InputModel):
    name: RequiredText
    description: RequiredText
    weight: float = Field(gt=0, le=1)
    max_points: float = Field(gt=0, le=1000)


# create rubric w criteria and scope
class RubricCreate(InputModel):
    name: RequiredText
    description: Annotated[str, Field(min_length=1, max_length=2000)]
    scope_type: ScopeType
    scope_id: Identifier
    criteria: list[Criterion] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def weights_do_not_exceed_one(self) -> RubricCreate:
        if sum(item.weight for item in self.criteria) > 1.0 + 1e-9:
            raise ValueError("Criterion weights must not exceed 1")
        return self


# update rubric w criteria
class RubricUpdate(InputModel):
    name: RequiredText | None = None
    description: Annotated[str, Field(max_length=2000)] | None = None
    criteria: list[Criterion] | None = Field(default=None, min_length=1, max_length=50)

    @model_validator(mode="after")
    def weights_do_not_exceed_one(self) -> RubricUpdate:
        if not self.model_dump(exclude_none=True):
            raise ValueError("At least one field must be provided")
        if (
            self.criteria is not None
            and sum(item.weight for item in self.criteria) > 1.0 + 1e-9
        ):
            raise ValueError("Criterion weights must not exceed 1")
        return self


# input score in a review
class ScoreInput(InputModel):
    criterion_id: Identifier
    score: float = Field(ge=0, le=1000)
    feedback: FeedbackText


# create a review with scores; reviewer role comes from the authenticated token
class ReviewCreate(InputModel):
    scores: list[ScoreInput] = Field(min_length=1, max_length=50)


# update a review w a reviewer role and scores
class ReviewUpdate(InputModel):
    scores: list[ScoreInput] | None = Field(default=None, min_length=1, max_length=50)

    @model_validator(mode="after")
    def update_has_content(self) -> ReviewUpdate:
        if self.scores is None:
            raise ValueError("Scores must be provided")
        return self


def _encryption_key() -> bytes:
    encoded_key = os.getenv("REVIEW_ENCRYPTION_KEY")
    if not encoded_key:
        raise RuntimeError("REVIEW_ENCRYPTION_KEY is not configured")
    try:
        key = base64.b64decode(encoded_key, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise RuntimeError("REVIEW_ENCRYPTION_KEY must be base64-encoded") from exc
    if len(key) != 32:
        raise RuntimeError("REVIEW_ENCRYPTION_KEY must decode to 32 bytes")
    return key


def encrypt_feedback(feedback: str) -> str:
    nonce = os.urandom(12)
    ciphertext = AESGCM(_encryption_key()).encrypt(
        nonce, feedback.encode("utf-8"), b"review-feedback:v1"
    )
    return "enc:v1:" + base64.b64encode(nonce + ciphertext).decode("ascii")


def decrypt_feedback(value: str) -> str:
    if not value.startswith("enc:v1:"):
        raise RuntimeError("Stored review feedback is not encrypted")
    try:
        payload = base64.b64decode(value.removeprefix("enc:v1:"), validate=True)
        if len(payload) < 29:
            raise ValueError("Ciphertext is too short")
        return (
            AESGCM(_encryption_key())
            .decrypt(payload[:12], payload[12:], b"review-feedback:v1")
            .decode("utf-8")
        )
    except (binascii.Error, ValueError) as exc:
        raise RuntimeError("Stored review feedback could not be decrypted") from exc


def seeded_users() -> dict[str, dict[str, Any]]:
    return {
        "faculty-501": {
            "user_id": "faculty-501",
            "role": "faculty_instructor",
            "course_ids": ["CS501", "CS503"],
            "lab_ids": ["lab-cybersec"],
        },
        "faculty-unused": {
            "user_id": "faculty-unused",
            "role": "faculty_instructor",
            "course_ids": [],
            "lab_ids": ["lab-unused"],
        },
        "student-001": {
            "user_id": "student-001",
            "role": "student_peer",
            "project_ids": ["project-101", "project-102"],
        },
        "student-002": {
            "user_id": "student-002",
            "role": "student_peer",
            "project_ids": ["project-101", "project-102"],
        },
        "admin-001": {
            "user_id": "admin-001",
            "role": "admin",
            "course_ids": [],
            "lab_ids": [],
            "project_ids": [],
        },
        "faculty-lab": {
            "user_id": "faculty-lab",
            "role": "faculty_instructor",
            "course_ids": [],
            "lab_ids": ["lab-cybersec"],
        },
    }


def authenticate(request: Request) -> dict[str, Any]:
    authenticated_user = getattr(request.state, "user", None)
    if authenticated_user is not None:
        return authenticated_user

    authorization = request.headers.get("authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    public_key = os.getenv("AUTH_JWT_PUBLIC_KEY", "").replace("\\n", "\n")
    if public_key.startswith("base64:"):
        try:
            public_key = base64.b64decode(public_key[7:], validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError) as exc:
            raise HTTPException(
                status_code=503, detail="Authentication is not configured"
            ) from exc
    issuer = os.getenv("AUTH_JWT_ISSUER")
    audience = os.getenv("AUTH_JWT_AUDIENCE")
    if not public_key or not issuer or not audience:
        logger.error("JWT authentication settings are not configured")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured",
        )

    try:
        verification_key = serialization.load_pem_public_key(public_key.encode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=503, detail="Authentication is not configured"
        ) from exc

    if (
        isinstance(verification_key, rsa.RSAPublicKey)
        and verification_key.key_size >= 2048
    ):
        allowed_algorithms = ["RS256"]
    elif isinstance(verification_key, ec.EllipticCurvePublicKey) and isinstance(
        verification_key.curve, ec.SECP256R1
    ):
        allowed_algorithms = ["ES256"]
    else:
        raise HTTPException(status_code=503, detail="Authentication is not configured")

    try:
        claims = jwt.decode(
            token,
            verification_key,
            algorithms=allowed_algorithms,
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    subject = claims.get("sub")
    if not isinstance(subject, str):
        raise HTTPException(status_code=401, detail="Invalid authentication token")
    user = store_for(request)["users"].get(subject)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid authentication token")

    token_roles = claims.get("roles")
    if isinstance(token_roles, str):
        token_roles = token_roles.split()
    if (
        not isinstance(token_roles, list)
        or len(token_roles) != 1
        or not isinstance(token_roles[0], str)
        or token_roles[0] not in {"faculty_instructor", "student_peer", "admin"}
        or token_roles[0] != user["role"]
    ):
        raise HTTPException(status_code=401, detail="Invalid authentication token")

    authenticated_user = {**user, "role": token_roles[0]}
    request.state.user = authenticated_user
    return authenticated_user


def user_for(request: Request) -> dict[str, Any]:
    user = getattr(request.state, "user", None)
    if user is None:
        raise RuntimeError("Authenticated user was not initialized")
    return user


def require_faculty_or_admin(user: dict[str, Any]) -> None:
    if user["role"] not in {"faculty_instructor", "admin"}:
        raise HTTPException(
            status_code=403,
            detail="Faculty instructor or administrator access required",
        )


def project_is_accessible(user: dict[str, Any], project: dict[str, Any]) -> bool:
    if user["role"] == "admin":
        return True
    if user["role"] == "faculty_instructor":
        return (
            project["course_id"] in user["course_ids"]
            or project["lab_id"] in user["lab_ids"]
        )
    return project["project_id"] in user["project_ids"]


def scope_is_accessible(
    store: dict[str, Any], user: dict[str, Any], scope_type: str, scope_id: str
) -> bool:
    if user["role"] == "admin":
        if scope_type == "project":
            return scope_id in store["projects"]
        return scope_id in store[f"{scope_type}s"]
    if scope_type == "project":
        project = store["projects"].get(scope_id)
        return project is not None and project_is_accessible(user, project)
    return scope_id in user.get(f"{scope_type}_ids", [])


def require_project_access(user: dict[str, Any], project: dict[str, Any]) -> None:
    if not project_is_accessible(user, project):
        raise HTTPException(status_code=404, detail="Project not found")


def require_rubric_scope_access(
    store: dict[str, Any], user: dict[str, Any], rubric: dict[str, Any]
) -> None:
    require_faculty_or_admin(user)
    if not scope_is_accessible(store, user, rubric["scope_type"], rubric["scope_id"]):
        raise HTTPException(status_code=404, detail="Rubric not found")


def serialize_review(review: dict[str, Any], viewer: dict[str, Any]) -> dict[str, Any]:
    serialized = {
        key: value
        for key, value in review.items()
        if key not in {"reviewer_id", "reviewer_sub"}
    }
    if review.get("reviewer_sub") == viewer["user_id"] or viewer["role"] == "admin":
        serialized["reviewer_sub"] = review.get(
            "reviewer_sub", review.get("reviewer_id")
        )
    serialized["scores"] = [
        {**score, "feedback": decrypt_feedback(score["feedback"])}
        for score in review["scores"]
    ]
    return serialized


class RequestSizeLimitMiddleware:
    def __init__(self, app: Any, max_body_bytes: int = MAX_REQUEST_BYTES) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(API_PREFIX):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                declared_length = int(content_length)
            except ValueError:
                declared_length = self.max_body_bytes + 1
            if declared_length > self.max_body_bytes:
                await self._reject(send, status.HTTP_413_CONTENT_TOO_LARGE)
                return

        messages: deque[dict[str, Any]] = deque()
        total_bytes = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":
                await self.app(scope, receive, send)
                return
            total_bytes += len(message.get("body", b""))
            if total_bytes > self.max_body_bytes:
                await self._reject(send, status.HTTP_413_CONTENT_TOO_LARGE)
                return
            messages.append(message)
            if not message.get("more_body", False):
                break

        async def replay_receive() -> dict[str, Any]:
            if messages:
                return messages.popleft()
            return await receive()

        await self.app(scope, replay_receive, send)

    @staticmethod
    async def _reject(send: Any, status_code: int) -> None:
        body = b'{"detail":"Request body too large"}'
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


class AuthenticationMiddleware:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(API_PREFIX):
            await self.app(scope, receive, send)
            return

        try:
            authenticate(Request(scope, receive))
        except HTTPException as error:
            response = JSONResponse(
                status_code=error.status_code,
                content={"detail": error.detail},
                headers=error.headers,
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


# create a store to hold courses, labs, projects, rubrics, and reviews
def create_store() -> dict[str, Any]:
    criteria = [
        {
            "criterion_id": "criterion-analysis",
            "name": "Analysis",
            "description": "Strength and clarity of analysis.",
            "weight": 0.6,
            "max_points": 5.0,
        },
        {
            "criterion_id": "criterion-design",
            "name": "Design",
            "description": "Quality of the proposed design.",
            "weight": 0.4,
            "max_points": 5.0,
        },
    ]
    return {
        "courses": ["CS501", "CS502", "CS503"],
        "labs": ["lab-cybersec", "lab-systems", "lab-unused"],
        "projects": {
            "project-101": {
                "project_id": "project-101",
                "course_id": "CS501",
                "lab_id": "lab-cybersec",
                "rubric_id": "rubric-101",
            },
            "project-102": {
                "project_id": "project-102",
                "course_id": "CS501",
                "lab_id": "lab-cybersec",
                "rubric_id": "rubric-101",
            },
        },
        "rubrics": {
            "rubric-101": {
                "rubric_id": "rubric-101",
                "name": "Research Project Rubric",
                "description": "Evaluate research project performance.",
                "scope_type": "course",
                "scope_id": "CS501",
                "created_at": "2026-09-05T16:00:00Z",
                "updated_at": "2026-09-05T16:00:00Z",
                "criteria": criteria,
            },
            "rubric-102": {
                "rubric_id": "rubric-102",
                "name": "Unused Project Rubric",
                "description": "Not currently bound to a project.",
                "scope_type": "lab",
                "scope_id": "lab-unused",
                "created_at": "2026-09-06T16:00:00Z",
                "updated_at": "2026-09-06T16:00:00Z",
                "criteria": criteria,
            },
        },
        "reviews": {
            "review-101": {
                "review_id": "review-101",
                "project_id": "project-101",
                "reviewer_role": "faculty_instructor",
                "reviewer_sub": "faculty-501",
                "submitted_at": "2026-10-08T17:00:00Z",
                "scores": [
                    {
                        "criterion_id": "criterion-analysis",
                        "score": 4,
                        "feedback": encrypt_feedback(
                            "The analysis is clear and well supported."
                        ),
                    },
                    {
                        "criterion_id": "criterion-design",
                        "score": 4,
                        "feedback": encrypt_feedback(
                            "The design addresses the project goals."
                        ),
                    },
                ],
            },
            "review-102": {
                "review_id": "review-102",
                "project_id": "project-101",
                "reviewer_role": "student_peer",
                "reviewer_sub": "student-001",
                "submitted_at": "2026-10-09T14:30:00Z",
                "scores": [
                    {
                        "criterion_id": "criterion-analysis",
                        "score": 4,
                        "feedback": encrypt_feedback(
                            "The reasoning is easy to follow."
                        ),
                    },
                    {
                        "criterion_id": "criterion-design",
                        "score": 4,
                        "feedback": encrypt_feedback(
                            "The design could use more detail."
                        ),
                    },
                ],
            },
        },
        "users": seeded_users(),
    }


app = FastAPI(title="Peer Review and Evaluation Gateway", version="1.0.0")
app.add_middleware(AuthenticationMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)


def protect_legacy_feedback(store: dict[str, Any]) -> None:
    users = store.setdefault("users", {})
    for user_id, user in seeded_users().items():
        users.setdefault(user_id, user)
    for review in store["reviews"].values():
        if "reviewer_sub" not in review and "reviewer_id" in review:
            review["reviewer_sub"] = review.pop("reviewer_id")
        for score in review["scores"]:
            if not score["feedback"].startswith("enc:v1:"):
                score["feedback"] = encrypt_feedback(score["feedback"])


def load_database_state(database_url: str) -> tuple[Connection, dict[str, Any]]:
    """Open a transaction and load the shared JSONB state document."""
    connection = connect(database_url, row_factory=dict_row)
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS evaluation_gateway_state (
                state_id SMALLINT PRIMARY KEY CHECK (state_id = 1),
                payload JSONB NOT NULL
            )
            """
        )
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (STATE_LOCK_ID,))
        connection.execute(
            """
            INSERT INTO evaluation_gateway_state (state_id, payload)
            VALUES (%s, %s)
            ON CONFLICT (state_id) DO NOTHING
            """,
            (1, Jsonb(create_store())),
        )
        row = connection.execute(
            "SELECT payload FROM evaluation_gateway_state WHERE state_id = %s FOR UPDATE",
            (1,),
        ).fetchone()
        if row is None:
            raise RuntimeError("The evaluation state row could not be initialized")
        store = row["payload"]
        protect_legacy_feedback(store)
        return connection, store
    except Exception:
        connection.rollback()
        connection.close()
        raise


def finish_database_request(
    connection: Connection, store: dict[str, Any], persist: bool
) -> None:
    try:
        if persist:
            connection.execute(
                "UPDATE evaluation_gateway_state SET payload = %s WHERE state_id = %s",
                (Jsonb(store), 1),
            )
            connection.commit()
        else:
            connection.rollback()
    finally:
        connection.close()


@app.middleware("http")
async def postgres_state_middleware(request: Request, call_next: Any) -> Response:
    if request.url.path.startswith(API_PREFIX):
        now = time.monotonic()
        client_ip = request.client.host if request.client else "unknown"
        if len(rate_limit_buckets) >= 10_000 and client_ip not in rate_limit_buckets:
            for existing_ip, timestamps in list(rate_limit_buckets.items()):
                while timestamps and now - timestamps[0] >= RATE_LIMIT_WINDOW_SECONDS:
                    timestamps.popleft()
                if not timestamps:
                    del rate_limit_buckets[existing_ip]
            if len(rate_limit_buckets) >= 10_000:
                logger.warning(
                    "api_request method=%s path=%s status=429 subject=anonymous",
                    request.method,
                    request.url.path,
                )
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Request rate limit exceeded"},
                )
        bucket = rate_limit_buckets[client_ip]
        while bucket and now - bucket[0] >= RATE_LIMIT_WINDOW_SECONDS:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_REQUESTS:
            logger.warning(
                "api_request method=%s path=%s status=429 subject=anonymous",
                request.method,
                request.url.path,
            )
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Request rate limit exceeded"},
            )
        bucket.append(now)

    # Tests can supply an isolated store without requiring a running PostgreSQL server.
    if hasattr(request.app.state, "store"):
        request.state.store = request.app.state.store
        response = await call_next(request)
        logger.info(
            "api_request method=%s path=%s status=%s subject=%s",
            request.method,
            request.url.path,
            response.status_code,
            getattr(request.state, "user", {}).get("user_id", "anonymous"),
        )
        return response

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        logger.error("DATABASE_URL is not configured")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database is not configured"},
        )

    try:
        _encryption_key()
    except RuntimeError:
        logger.exception("Review encryption key is not configured correctly")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Service security is not configured"},
        )

    connection = None
    try:
        connection, store = await run_in_threadpool(load_database_state, database_url)
        request.state.store = store
        response = await call_next(request)
        request_connection, connection = connection, None
        await run_in_threadpool(
            finish_database_request,
            request_connection,
            request.state.store,
            response.status_code < status.HTTP_400_BAD_REQUEST,
        )
        logger.info(
            "api_request method=%s path=%s status=%s subject=%s",
            request.method,
            request.url.path,
            response.status_code,
            getattr(request.state, "user", {}).get("user_id", "anonymous"),
        )
        return response
    except PsycopgError:
        if connection is not None:
            request_connection, connection = connection, None
            await run_in_threadpool(
                finish_database_request, request_connection, {}, False
            )
        logger.exception("PostgreSQL request failed")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database request failed"},
        )
    except Exception:
        if connection is not None:
            request_connection, connection = connection, None
            await run_in_threadpool(
                finish_database_request, request_connection, {}, False
            )
        raise


# get store from request
def store_for(request: Request) -> dict[str, Any]:
    if hasattr(request.state, "store"):
        return request.state.store
    raise RuntimeError("Request store was not initialized")


# get item from store
# err 404 if not found
def get_item(items: dict[str, Any], key: str, kind: str) -> dict[str, Any]:
    item = items.get(key)
    if item is None:
        raise HTTPException(status_code=404, detail=f"{kind} not found")
    return item


# get projects from scope, type, and id
def projects_for_scope(
    store: dict[str, Any], scope_type: str, scope_id: str
) -> list[dict[str, Any]]:
    if scope_type == "project":
        project = store["projects"].get(scope_id)
        return [project] if project is not None else []
    return [
        project
        for project in store["projects"].values()
        if project[f"{scope_type}_id"] == scope_id
    ]


# check if rurbic is being used by any project
def rubric_is_in_use(store: dict[str, Any], rubric_id: str) -> bool:
    return any(
        project["rubric_id"] == rubric_id for project in store["projects"].values()
    )


# check review scores for duplicates, missing criteria, and exceeding max points
def check_review_scores(
    store: dict[str, Any], project_id: str, scores: list[ScoreInput]
) -> None:
    project = get_item(store["projects"], project_id, "Project")
    rubric_id = project["rubric_id"]
    if rubric_id is None:
        raise HTTPException(status_code=409, detail="Project has no governing rubric")
    rubric = get_item(store["rubrics"], rubric_id, "Rubric")
    criteria = {item["criterion_id"]: item for item in rubric["criteria"]}
    submitted_ids = [score.criterion_id for score in scores]
    if len(set(submitted_ids)) != len(submitted_ids):
        raise HTTPException(status_code=422, detail="Duplicate criterion score")
    if set(submitted_ids) != set(criteria):
        raise HTTPException(
            status_code=422,
            detail="Scores must match all criteria in the project rubric",
        )
    for score in scores:
        criterion = criteria[score.criterion_id]
        if score.score >= criterion["max_points"]:
            raise HTTPException(
                status_code=422,
                detail=f"Score must be less than max_points for {score.criterion_id}",
            )


# calc weighted grade for review using rubric criteria weights and max points
def review_grade(store: dict[str, Any], review: dict[str, Any]) -> float:
    project = store["projects"][review["project_id"]]
    rubric = store["rubrics"][project["rubric_id"]]
    criteria = {item["criterion_id"]: item for item in rubric["criteria"]}
    return sum(
        (score["score"] / criteria[score["criterion_id"]]["max_points"])
        * criteria[score["criterion_id"]]["weight"]
        * 100
        for score in review["scores"]
    )


# calc summary/statistics of reviews for a project and role
#  includes mean scores, grade distribution
def role_summary(
    store: dict[str, Any],
    project_id: str,
    role: ReviewRole,
    include_review_trend: bool = True,
) -> dict[str, Any]:
    reviews = [
        review
        for review in store["reviews"].values()
        if review["project_id"] == project_id and review["reviewer_role"] == role
    ]
    rubric = get_item(
        store["rubrics"],
        store["projects"][project_id]["rubric_id"],
        "Rubric",
    )
    grades = [review_grade(store, review) for review in reviews]
    mean_scores = {}
    for criterion in rubric["criteria"]:
        values = [
            score["score"]
            for review in reviews
            for score in review["scores"]
            if score["criterion_id"] == criterion["criterion_id"]
        ]
        mean_scores[criterion["criterion_id"]] = {
            "mean": fmean(values) if values else None,
            "weighted_grade_mean": (
                fmean(values) / criterion["max_points"] * criterion["weight"] * 100
                if values
                else None
            ),
            "evaluation_count": len(values),
        }
    distribution = {
        band: sum(1 for grade in grades if low <= grade < high)
        for band, low, high in [
            ("A", 90, 101),
            ("B", 80, 90),
            ("C", 70, 80),
            ("D", 60, 70),
            ("F", 0, 60),
        ]
    }
    statistics = {
        "review_count": len(reviews),
        "average_score": fmean(grades) if grades else None,
        "standard_deviation": pstdev(grades) if len(grades) > 1 else 0.0,
    }
    if include_review_trend:
        statistics["weighted_grade_trend"] = [
            {
                "submitted_at": review["submitted_at"],
                "weighted_grade": review_grade(store, review),
            }
            for review in sorted(reviews, key=lambda item: item["submitted_at"])
        ]
    return {
        "statistics": statistics,
        "mean_scores": {
            "overall_weighted_grade": fmean(grades) if grades else None,
            "criteria": mean_scores,
        },
        "grade_distribution": distribution,
    }


# check health of the API
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# create a rubric
@app.post(
    f"{API_PREFIX}/rubrics",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(authenticate)],
)
def create_rubric(body: RubricCreate, request: Request) -> dict[str, Any]:
    store = store_for(request)
    user = user_for(request)
    require_faculty_or_admin(user)
    if not scope_is_accessible(store, user, body.scope_type, body.scope_id):
        raise HTTPException(status_code=404, detail="Rubric scope not found")
    projects = projects_for_scope(store, body.scope_type, body.scope_id)
    scope_exists = (
        body.scope_id in store["projects"]
        if body.scope_type == "project"
        else body.scope_id in store[f"{body.scope_type}s"]
    )
    if not scope_exists:
        raise HTTPException(status_code=404, detail="Rubric scope not found")
    if any(project["rubric_id"] is not None for project in projects):
        raise HTTPException(
            status_code=409, detail="A scoped project already has a governing rubric"
        )
    timestamp = now_utc()
    rubric_id = new_id()
    rubric = {
        "rubric_id": rubric_id,
        "name": body.name,
        "description": body.description,
        "scope_type": body.scope_type,
        "scope_id": body.scope_id,
        "created_at": timestamp,
        "updated_at": timestamp,
        "criteria": [
            {"criterion_id": new_id(), **criterion.model_dump()}
            for criterion in body.criteria
        ],
    }
    store["rubrics"][rubric_id] = rubric
    for project in projects:
        project["rubric_id"] = rubric_id
    return rubric


# list rubrics
@app.get(f"{API_PREFIX}/rubrics", dependencies=[Depends(authenticate)])
def list_rubrics(
    request: Request,
    project_id: Identifier | None = None,
    course_id: Identifier | None = None,
    lab_id: Identifier | None = None,
) -> list[dict[str, Any]]:
    store = store_for(request)
    user = user_for(request)
    require_faculty_or_admin(user)
    filters = [
        ("project", project_id),
        ("course", course_id),
        ("lab", lab_id),
    ]
    active_filter = next(((kind, value) for kind, value in filters if value), None)
    if active_filter is None:
        return [
            rubric
            for rubric in store["rubrics"].values()
            if scope_is_accessible(
                store, user, rubric["scope_type"], rubric["scope_id"]
            )
        ]
    kind, scope_id = active_filter
    if not scope_is_accessible(store, user, kind, scope_id or ""):
        raise HTTPException(status_code=404, detail=f"{kind.title()} not found")
    if kind == "project":
        project = store["projects"].get(scope_id or "")
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")
        rubric_ids = {project["rubric_id"]} if project["rubric_id"] else set()
    else:
        if scope_id not in store[f"{kind}s"]:
            raise HTTPException(status_code=404, detail=f"{kind.title()} not found")
        scoped_rubrics = {
            rubric_id
            for rubric_id, rubric in store["rubrics"].items()
            if rubric["scope_type"] == kind and rubric["scope_id"] == scope_id
        }
        project_rubrics = {
            project["rubric_id"]
            for project in projects_for_scope(store, kind, scope_id or "")
            if project["rubric_id"] is not None
        }
        rubric_ids = scoped_rubrics | project_rubrics
    return [
        store["rubrics"][rubric_id] for rubric_id in rubric_ids if rubric_id is not None
    ]


# get rubric by ID
@app.get(f"{API_PREFIX}/rubrics/{{rubric_id}}", dependencies=[Depends(authenticate)])
def get_rubric(rubric_id: RouteIdentifier, request: Request) -> dict[str, Any]:
    rubric = get_item(store_for(request)["rubrics"], rubric_id, "Rubric")
    require_rubric_scope_access(store_for(request), user_for(request), rubric)
    return rubric


# update rubric by ID
@app.put(f"{API_PREFIX}/rubrics/{{rubric_id}}", dependencies=[Depends(authenticate)])
def update_rubric(
    rubric_id: RouteIdentifier, body: RubricUpdate, request: Request
) -> dict[str, Any]:
    store = store_for(request)
    rubric = get_item(store["rubrics"], rubric_id, "Rubric")
    require_rubric_scope_access(store, user_for(request), rubric)
    if rubric_is_in_use(store, rubric_id):
        raise HTTPException(status_code=409, detail="Rubric is in use")
    updates = body.model_dump(exclude_unset=True, exclude_none=True)
    if "criteria" in updates:
        updates["criteria"] = [
            {"criterion_id": new_id(), **criterion} for criterion in updates["criteria"]
        ]
    rubric.update(updates)
    rubric["updated_at"] = now_utc()
    return rubric


# delete rubric by ID
@app.delete(
    f"{API_PREFIX}/rubrics/{{rubric_id}}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(authenticate)],
)
def delete_rubric(rubric_id: RouteIdentifier, request: Request) -> Response:
    store = store_for(request)
    rubric = get_item(store["rubrics"], rubric_id, "Rubric")
    require_rubric_scope_access(store, user_for(request), rubric)
    if rubric_is_in_use(store, rubric_id):
        raise HTTPException(status_code=409, detail="Rubric is in use")
    del store["rubrics"][rubric_id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# get summary of reviews for one project
@app.get(
    f"{API_PREFIX}/projects/{{project_id}}/summary",
    dependencies=[Depends(authenticate)],
)
def project_summary(project_id: RouteIdentifier, request: Request) -> dict[str, Any]:
    store = store_for(request)
    user = user_for(request)
    project = get_item(store["projects"], project_id, "Project")
    require_project_access(user, project)
    if project["rubric_id"] is None:
        raise HTTPException(status_code=409, detail="Project has no governing rubric")
    include_review_trend = user["role"] in {"faculty_instructor", "admin"}
    return {
        "project_id": project_id,
        "faculty_instructor": role_summary(
            store, project_id, "faculty_instructor", include_review_trend
        ),
        "student_peer": role_summary(
            store, project_id, "student_peer", include_review_trend
        ),
    }


# submit review for a project
@app.post(
    f"{API_PREFIX}/projects/{{project_id}}/reviews",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(authenticate)],
)
def submit_review(
    project_id: RouteIdentifier, body: ReviewCreate, request: Request
) -> dict[str, Any]:
    store = store_for(request)
    user = user_for(request)
    if user["role"] not in {"faculty_instructor", "student_peer"}:
        raise HTTPException(
            status_code=403,
            detail="Only faculty instructors and student peers may submit reviews",
        )
    project = get_item(store["projects"], project_id, "Project")
    require_project_access(user, project)
    check_review_scores(store, project_id, body.scores)
    review_id = new_id()
    review = {
        "review_id": review_id,
        "project_id": project_id,
        "reviewer_role": user["role"],
        "reviewer_sub": user["user_id"],
        "submitted_at": now_utc(),
        "scores": [
            {
                **score.model_dump(),
                "feedback": encrypt_feedback(score.feedback),
            }
            for score in body.scores
        ],
    }
    store["reviews"][review_id] = review
    return serialize_review(review, user)


# list reviews for project
@app.get(
    f"{API_PREFIX}/projects/{{project_id}}/reviews",
    dependencies=[Depends(authenticate)],
)
def list_reviews(
    project_id: RouteIdentifier,
    request: Request,
    min_grade: Annotated[float | None, Query(ge=0, le=100)] = None,
    sort_by: Literal["grade", "submitted_at"] = "submitted_at",
    sort_order: Literal["asc", "desc"] = "asc",
) -> list[dict[str, Any]]:
    store = store_for(request)
    user = user_for(request)
    project = get_item(store["projects"], project_id, "Project")
    require_project_access(user, project)
    reviews = [
        review
        for review in store["reviews"].values()
        if review["project_id"] == project_id
        and (
            user["role"] in {"faculty_instructor", "admin"}
            or review.get("reviewer_sub", review.get("reviewer_id")) == user["user_id"]
        )
        and (min_grade is None or review_grade(store, review) >= min_grade)
    ]
    sorted_reviews = sorted(
        reviews,
        key=lambda review: (
            review_grade(store, review)
            if sort_by == "grade"
            else review["submitted_at"]
        ),
        reverse=sort_order == "desc",
    )
    return [serialize_review(review, user) for review in sorted_reviews]


# get review by ID for project
@app.get(
    f"{API_PREFIX}/projects/{{project_id}}/reviews/{{review_id}}",
    dependencies=[Depends(authenticate)],
)
def get_review(
    project_id: RouteIdentifier, review_id: RouteIdentifier, request: Request
) -> dict[str, Any]:
    store = store_for(request)
    user = user_for(request)
    review = get_item(store["reviews"], review_id, "Review")
    if review["project_id"] != project_id:
        raise HTTPException(status_code=404, detail="Review not found for project")
    project = get_item(store["projects"], project_id, "Project")
    require_project_access(user, project)
    if (
        user["role"] not in {"faculty_instructor", "admin"}
        and review.get("reviewer_sub", review.get("reviewer_id")) != user["user_id"]
    ):
        raise HTTPException(status_code=404, detail="Review not found")
    return serialize_review(review, user)


# update review by ID for project
@app.put(
    f"{API_PREFIX}/projects/{{project_id}}/reviews/{{review_id}}",
    dependencies=[Depends(authenticate)],
)
def update_review(
    project_id: RouteIdentifier,
    review_id: RouteIdentifier,
    body: ReviewUpdate,
    request: Request,
) -> dict[str, Any]:
    store = store_for(request)
    user = user_for(request)
    review = get_item(store["reviews"], review_id, "Review")
    if review["project_id"] != project_id:
        raise HTTPException(status_code=404, detail="Review not found for project")
    project = get_item(store["projects"], project_id, "Project")
    require_project_access(user, project)
    if review.get("reviewer_sub", review.get("reviewer_id")) != user["user_id"]:
        raise HTTPException(
            status_code=403, detail="Only the review owner may modify it"
        )
    scores = body.scores
    if scores is not None:
        check_review_scores(store, project_id, scores)
        review["scores"] = [
            {**score.model_dump(), "feedback": encrypt_feedback(score.feedback)}
            for score in scores
        ]
    return serialize_review(review, user)


# delete review by ID for project
@app.delete(
    f"{API_PREFIX}/projects/{{project_id}}/reviews/{{review_id}}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(authenticate)],
)
def delete_review(
    project_id: RouteIdentifier, review_id: RouteIdentifier, request: Request
) -> Response:
    store = store_for(request)
    user = user_for(request)
    review = get_item(store["reviews"], review_id, "Review")
    if review["project_id"] != project_id:
        raise HTTPException(status_code=404, detail="Review not found for project")
    project = get_item(store["projects"], project_id, "Project")
    require_project_access(user, project)
    if review.get("reviewer_sub", review.get("reviewer_id")) != user["user_id"]:
        raise HTTPException(
            status_code=403, detail="Only the review owner may delete it"
        )
    del store["reviews"][review_id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# generate report of projects w review summaries
@app.get(f"{API_PREFIX}/reports", dependencies=[Depends(authenticate)])
def reports(
    request: Request,
    course_id: Identifier | None = None,
    lab_id: Identifier | None = None,
    project_id: Identifier | None = None,
    min_score: Annotated[float | None, Query(ge=0, le=100)] = None,
    sort_by: Literal["project_id", "mean_score"] = "project_id",
    sort_order: Literal["asc", "desc"] = "asc",
) -> Response:
    store = store_for(request)
    user = user_for(request)
    require_faculty_or_admin(user)
    if (
        user["role"] != "admin"
        and course_id is not None
        and course_id not in user["course_ids"]
    ):
        raise HTTPException(status_code=404, detail="Course not found")
    if user["role"] != "admin" and lab_id is not None and lab_id not in user["lab_ids"]:
        raise HTTPException(status_code=404, detail="Lab not found")
    if project_id is not None:
        project = get_item(store["projects"], project_id, "Project")
        require_project_access(user, project)
    projects = [
        project
        for project in store["projects"].values()
        if (project_id is None or project["project_id"] == project_id)
        and (course_id is None or project["course_id"] == course_id)
        and (lab_id is None or project["lab_id"] == lab_id)
        and project_is_accessible(user, project)
        and project["rubric_id"] is not None
    ]
    if project_id is not None and not projects:
        raise HTTPException(status_code=404, detail="Project not found")
    project_reports = []
    for project in projects:
        summary = project_summary(project["project_id"], request)
        grades = [
            role["mean_scores"]["overall_weighted_grade"]
            for role in (summary["faculty_instructor"], summary["student_peer"])
            if role["mean_scores"]["overall_weighted_grade"] is not None
        ]
        if min_score is not None and (not grades or max(grades) < min_score):
            continue
        project_reports.append(summary)
    report = {
        "filters": {
            "course_id": course_id,
            "lab_id": lab_id,
            "project_id": project_id,
            "min_score": min_score,
            "sort_by": sort_by,
            "sort_order": sort_order,
        },
        "projects": project_reports,
    }
    if sort_by == "mean_score":

        def mean_grade(summary: dict[str, Any]) -> float:
            grades = [
                summary[role]["mean_scores"]["overall_weighted_grade"]
                for role in ("faculty_instructor", "student_peer")
                if summary[role]["mean_scores"]["overall_weighted_grade"] is not None
            ]
            return fmean(grades) if grades else -1

        report["projects"].sort(key=mean_grade, reverse=sort_order == "desc")
    else:
        report["projects"].sort(
            key=lambda summary: summary["project_id"], reverse=sort_order == "desc"
        )
    return JSONResponse(
        content=report,
        headers={
            "Content-Disposition": 'attachment; filename="evaluation-report.json"'
        },
    )
