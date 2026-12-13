"""HTTP routes of the handover module (OpenAPI tags: handover).

Add one route per operation in docs/openapi.yaml with the same operationId, and guard it with
Depends(current_user) or Depends(require_role(...)) from app.shared.security.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.modules.handover import service
from app.modules.handover.domain import ChecklistTemplate
from app.modules.handover.schemas import ChecklistTemplateItemResponse, ChecklistTemplateResponse
from app.shared.security import CurrentUser, current_user

router = APIRouter(tags=["handover"])


def _template_response(template: ChecklistTemplate) -> ChecklistTemplateResponse:
    return ChecklistTemplateResponse(
        type=template.type,
        items=[
            ChecklistTemplateItemResponse(code=item.code, label=item.label, required=item.required)
            for item in template.items
        ],
    )


@router.get(
    "/checklist-templates",
    operation_id="listChecklistTemplates",
    response_model=list[ChecklistTemplateResponse],
    summary="Return the pickup and return checklist templates",
)
def list_checklist_templates(
    _user: Annotated[CurrentUser, Depends(current_user)],
) -> list[ChecklistTemplateResponse]:
    return [_template_response(t) for t in service.list_checklist_templates()]
