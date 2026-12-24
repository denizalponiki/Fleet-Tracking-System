"""Read-only report projections inside the request transaction."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.fuel.api import average_consumption, expense_totals, fuel_totals
from app.modules.handover.api import completed_distances
from app.modules.maintenance.api import count_open_alerts, maintenance_costs
from app.modules.reporting.domain import FACTORS, bounds, percent, utc, working_time
from app.modules.reservation.api import list_reservations_in_period
from app.modules.vehicle.api import report_fleet, status_history


def cost_rows(fleet, distances, fuel, other, maintenance):
    for v in fleet:
        km = distances.get(v.id, 0)
        price = fuel.get(v.id, (0, 0))[1]
        extra = other.get(v.id, 0)
        service = maintenance.get(v.id, 0)
        total = price + extra + service
        yield dict(
            vehicleId=v.id,
            plate=v.plate,
            km=km,
            fuelCost=price,
            expenseCost=extra,
            maintenanceCost=service,
            totalCost=total,
            costPerKm=round(total / km, 2) if km else None,
        )


def carbon_report(fleet, distances, fuel, bookings, trips, averages, start, end):
    rows = []
    saved = Decimal(0)
    shared = saved_km = 0
    for v in fleet:
        km = distances.get(v.id, 0)
        liters = fuel.get(v.id, (0, 0))[0]
        kg = liters * FACTORS[v.fuel_type]
        rows.append(
            dict(
                vehicleId=v.id,
                plate=v.plate,
                fuelType=v.fuel_type,
                liters=liters,
                km=km,
                kgCo2=kg,
                gCo2PerKm=round(1000 * kg / km, 2) if km else None,
            )
        )
        for b in bookings[v.id]:
            if b.status == "COMPLETED" and b.passenger_count and start <= utc(b.start_at) < end:
                shared += 1
                avoided = trips.get(b.reservation_id, 0) * b.passenger_count
                saved_km += avoided
                rate = averages.get(v.id, Decimal("8.0"))
                saved += avoided * rate * FACTORS[v.fuel_type] / 100
    return (
        dict(
            items=rows,
            totalKgCo2=sum(r["kgCo2"] for r in rows),
            emissionFactors=FACTORS,
            rideSharingSavedKgCo2=round(saved, 4),
        ),
        shared,
        saved_km,
    )


def utilization_report(fleet, bookings, history, start, end):
    changes = defaultdict(list)
    for vehicle, at, old, new in history:
        changes[vehicle].append((at, old, new))
    rows = []
    used = capacity = 0
    for v in fleet:
        hours, available = working_time(
            max(start, utc(v.created_at)), end, v.status, changes[v.id], bookings[v.id]
        )
        used += hours
        capacity += available
        rows.append(
            dict(
                vehicleId=v.id,
                plate=v.plate,
                reservedHours=round(hours, 4),
                availableHours=round(available, 4),
                utilizationPercent=percent(hours, available),
            )
        )
    return dict(items=rows, workingHoursPerDay=9, fleetUtilizationPercent=percent(used, capacity))


def report(session: Session, name: str, first: date, last: date, vehicle_id: UUID | None = None) -> dict:
    start, end = bounds(first, last)
    period = {"from": first, "to": last}
    fleet = report_fleet(session, vehicle_id)
    if name != "utilization":
        fuel = fuel_totals(session, start, end)
        distances, trips = completed_distances(session, start, end)
    if name in ("cost", "summary"):
        rows = list(
            cost_rows(
                fleet,
                distances,
                fuel,
                expense_totals(session, start, end),
                maintenance_costs(session, first, last),
            )
        )
        total = sum(r["totalCost"] for r in rows)
        if name == "cost":
            return dict(period=period, currency="TRY", items=rows, totalCost=total)
    bookings = defaultdict(list)
    for b in list_reservations_in_period(session, start, end):
        bookings[b.vehicle_id].append(b)
    if name in ("carbon", "summary"):
        carbon, shared, saved = carbon_report(
            fleet,
            distances,
            fuel,
            bookings,
            trips,
            average_consumption(session, [v.id for v in fleet], end),
            start,
            end,
        )
        if name == "carbon":
            return dict(period=period, **carbon)
    usage = utilization_report(fleet, bookings, status_history(session, start), start, end)
    if name == "utilization":
        return dict(period=period, **usage)
    counts = dict.fromkeys(["AVAILABLE", "IN_USE", "IN_MAINTENANCE", "OUT_OF_SERVICE"], 0)
    for v in fleet:
        counts[v.status] += 1
    active = sum(b.status == "ACTIVE" for group in bookings.values() for b in group)
    return dict(
        period=period,
        totalVehicles=len(fleet),
        vehiclesByStatus=counts,
        activeReservations=active,
        openMaintenanceAlerts=count_open_alerts(session),
        totalCost=total,
        totalKgCo2=carbon["totalKgCo2"],
        fleetUtilizationPercent=usage["fleetUtilizationPercent"],
        sharedRides=shared,
        savedKm=saved,
    )
