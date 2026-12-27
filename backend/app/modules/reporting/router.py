"""Manager-only reports and ADR-006 CSV downloads."""

import csv
from datetime import date
from io import StringIO
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.modules.reporting.service import report
from app.shared.db import get_session
from app.shared.security import Role, require_role

router = APIRouter(
    prefix="/reports", tags=["reports"], dependencies=[Depends(require_role(Role.FLEET_MANAGER))]
)
DB = Annotated[Session, Depends(get_session)]
First = Annotated[date, Query(alias="from")]
Vehicle = Annotated[UUID | None, Query(alias="vehicleId")]
COLUMNS = {
    "cost": "plate,km,fuelCost,expenseCost,maintenanceCost,totalCost,costPerKm",
    "carbon": "plate,fuelType,liters,km,kgCo2,gCo2PerKm",
    "utilization": "plate,reservedHours,availableHours,utilizationPercent",
}


def wants_csv(accept: str) -> bool:
    quality = {}
    for entry in accept.lower().split(","):
        media, *params = entry.strip().split(";")
        try:
            weight = next((float(p.strip()[2:]) for p in params if p.strip().startswith("q=")), 1.0)
        except ValueError:
            continue
        quality[media.strip()] = weight
    return quality.get("text/csv", 0) > 0 and quality.get("text/csv", 0) >= quality.get("application/json", 0)


def render(request, name, data):
    headers = {"Vary": "Accept"}
    if not wants_csv(request.headers.get("accept", "")):
        return JSONResponse(jsonable_encoder(data), headers=headers)
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=COLUMNS[name].split(","), extrasaction="ignore")
    writer.writeheader()
    writer.writerows(data["items"])
    period = data["period"]
    filename = f"fleetsync-{name}-{period['from']}_{period['to']}.csv"
    headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return Response(output.getvalue(), media_type="text/csv", headers=headers)


@router.get("/summary", operation_id="getFleetSummary")
def summary(session: DB, first: First, to: date):
    return jsonable_encoder(report(session, "summary", first, to))


@router.get("/cost", operation_id="getCostReport")
def cost(request: Request, session: DB, first: First, to: date, vehicle_id: Vehicle = None):
    return render(request, "cost", report(session, "cost", first, to, vehicle_id))


@router.get("/carbon", operation_id="getCarbonReport")
def carbon(request: Request, session: DB, first: First, to: date, vehicle_id: Vehicle = None):
    return render(request, "carbon", report(session, "carbon", first, to, vehicle_id))


@router.get("/utilization", operation_id="getUtilizationReport")
def utilization(request: Request, session: DB, first: First, to: date, vehicle_id: Vehicle = None):
    return render(request, "utilization", report(session, "utilization", first, to, vehicle_id))
