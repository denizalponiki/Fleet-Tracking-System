"""In-memory stand-in for FuelReceiptRepository, shared by the fuel tests."""

from app.modules.fuel.models import FuelAnomaly, FuelReceipt


class FakeFuelReceiptRepository:
    def __init__(self):
        self.saved: list[FuelReceipt] = []
        self.anomalies: dict = {}

    def add(self, receipt: FuelReceipt) -> FuelReceipt:
        self.saved.append(receipt)
        return receipt

    def add_anomaly(self, anomaly: FuelAnomaly) -> FuelAnomaly:
        self.anomalies[anomaly.receipt_id] = anomaly
        return anomaly

    def for_vehicle(self, vehicle_id):
        rows = [r for r in self.saved if r.vehicle_id == vehicle_id]
        return sorted(rows, key=lambda r: (r.odometer_km, r.filled_at))

    def last_odometer_km(self, vehicle_id):
        kms = [r.odometer_km for r in self.saved if r.vehicle_id == vehicle_id]
        return max(kms) if kms else None

    def find_duplicate(self, vehicle_id, odometer_km, liters, total_price):
        for r in self.saved:
            if (r.vehicle_id, r.odometer_km, r.liters, r.total_price) == (
                vehicle_id,
                odometer_km,
                liters,
                total_price,
            ):
                return r
        return None

    def in_period(self, vehicle_id, start, end):
        rows = [r for r in self.saved if r.vehicle_id == vehicle_id and start <= r.filled_at < end]
        return sorted(rows, key=lambda r: r.filled_at, reverse=True)

    def anomalies_for(self, receipt_ids):
        return {i: self.anomalies[i] for i in receipt_ids if i in self.anomalies}

    def anomalies_in_period(self, start, end, vehicle_id=None):
        by_id = {r.id: r for r in self.saved}
        pairs = [
            (a, by_id[i])
            for i, a in self.anomalies.items()
            if start <= by_id[i].filled_at < end and (vehicle_id is None or by_id[i].vehicle_id == vehicle_id)
        ]
        return sorted(pairs, key=lambda p: p[1].filled_at, reverse=True)
