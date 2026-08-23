from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Literal

from fastapi import Header, HTTPException

from app.core.config import AUTH_SECRET


Role = Literal["customer", "support_agent", "ops_lead"]


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: Role
    account_id: str | None = None

    def can_read_account(self, account_id: str | None) -> bool:
        if self.role == "ops_lead":
            return True
        if self.role == "support_agent" and self.account_id is None:
            return True
        return bool(account_id) and self.account_id == account_id

    @property
    def can_write_actions(self) -> bool:
        return self.role in {"support_agent", "ops_lead"}

    @property
    def can_view_ops(self) -> bool:
        return self.role == "ops_lead"


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _unb64(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def make_demo_token(principal: Principal) -> str:
    payload = json.dumps(
        {"user_id": principal.user_id, "role": principal.role, "account_id": principal.account_id},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    encoded_payload = _b64(payload)
    signature = hmac.new(AUTH_SECRET.encode("utf-8"), encoded_payload.encode("utf-8"), hashlib.sha256).digest()
    return f"{encoded_payload}.{_b64(signature)}"


def principal_from_token(token: str) -> Principal:
    try:
        encoded_payload, encoded_signature = token.split(".", 1)
        expected = hmac.new(
            AUTH_SECRET.encode("utf-8"), encoded_payload.encode("utf-8"), hashlib.sha256
        ).digest()
        actual = _unb64(encoded_signature)
        if not hmac.compare_digest(expected, actual):
            raise ValueError("bad signature")
        raw = json.loads(_unb64(encoded_payload))
        return Principal(user_id=raw["user_id"], role=raw["role"], account_id=raw.get("account_id"))
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid auth token") from exc


def require_principal(authorization: str | None = Header(default=None)) -> Principal:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    return principal_from_token(authorization.split(" ", 1)[1])
