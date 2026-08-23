from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Citation(BaseModel):
    title: str
    section: str | None = None
    page: int | None = None
    authority_tier: int
    status: str
    scope: str


class ToolEvent(BaseModel):
    tool: str
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)


class PendingAction(BaseModel):
    action_id: str
    action_type: Literal["create_escalation"]
    account_id: str | None = None
    summary: str
    confirmation_token: str


class ChatRequest(BaseModel):
    message: str
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    verdict: str
    reasoning: str
    confidence: Literal["high", "medium", "low"]
    citations: list[Citation] = Field(default_factory=list)
    tool_events: list[ToolEvent] = Field(default_factory=list)
    escalation_recommended: bool = False
    pending_action: PendingAction | None = None


class DemoTokenRequest(BaseModel):
    role: Literal["customer", "support_agent", "ops_lead"]
    account_id: str | None = None
    user_id: str = "demo-user"


class ConfirmActionRequest(BaseModel):
    confirmation_token: str
