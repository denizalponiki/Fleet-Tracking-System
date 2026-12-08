"""Pydantic request/response models of the handover module. They must match docs/openapi.yaml (tags: handover)."""

from pydantic import BaseModel

from app.modules.handover.domain import HandoverType


class ChecklistTemplateItemResponse(BaseModel):
    code: str
    label: str
    required: bool


class ChecklistTemplateResponse(BaseModel):
    type: HandoverType
    items: list[ChecklistTemplateItemResponse]
