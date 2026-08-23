from __future__ import annotations

import os

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.agent.schemas import ChatRequest, ChatResponse, ConfirmActionRequest, DemoTokenRequest
from app.agent.service import answer_chat
from app.auth.context import Principal, make_demo_token, require_principal
from app.data.db import connect, init_db
from app.data.repositories import commit_escalation


# Browsers send Origin with no trailing slash, so normalise here instead of
# depending on whoever fills in CORS_ORIGINS.
ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
]

app = FastAPI(title="ParcelPilot Support Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    with connect() as conn:
        init_db(conn)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/auth/demo-token")
def demo_token(request: DemoTokenRequest) -> dict[str, str | None]:
    principal = Principal(user_id=request.user_id, role=request.role, account_id=request.account_id)
    return {"token": make_demo_token(principal), "role": principal.role, "account_id": principal.account_id}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, principal: Principal = Depends(require_principal)) -> ChatResponse:
    with connect() as conn:
        init_db(conn)
        return answer_chat(conn, principal, request.message)


@app.post("/actions/{action_id}/confirm")
def confirm_action(
    action_id: str, request: ConfirmActionRequest, principal: Principal = Depends(require_principal)
) -> dict[str, object]:
    with connect() as conn:
        init_db(conn)
        try:
            return {"status": "created", "escalation": commit_escalation(conn, principal, action_id, request.confirmation_token)}
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
