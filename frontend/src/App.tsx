import { Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { AppShell } from './layout/AppShell';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { DamageReportPage } from './pages/DamageReportPage';
import { ExpensesPage } from './pages/ExpensesPage';
import { FuelHistoryPage } from './pages/FuelHistoryPage';
import { FuelReceiptPage } from './pages/FuelReceiptPage';
import { HandoverPage } from './pages/HandoverPage';
import { MaintenanceAlertsPage } from './pages/MaintenanceAlertsPage';
import { MaintenanceCalendarPage } from './pages/MaintenanceCalendarPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { RecordServicePage } from './pages/RecordServicePage';
import { CarbonReportPage, CostReportPage, UtilizationReportPage } from './pages/ReportPages';
import { ReservationsPage } from './pages/ReservationsPage';
import { RideMatchesPage } from './pages/RideMatchesPage';
import { TripRequestPage } from './pages/TripRequestPage';
import { UsersPage } from './pages/UsersPage';
import { VehicleDetailPage } from './pages/VehicleDetailPage';
import { VehiclesPage } from './pages/VehiclesPage';

/** Opt in to React Router v7 behaviour now (removes the upgrade warnings). */
export const ROUTER_FUTURE = { v7_startTransition: true, v7_relativeSplatPath: true } as const;

/** Routes follow the screen list in docs/ui_ux_flow_and_dashboard.md §6.4. */
export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route index element={null} />
          <Route path="/trips/new" element={<TripRequestPage />} />
          <Route path="/handover/pickup" element={<HandoverPage key="pickup" mode="pickup" />} />
          <Route path="/handover/return" element={<HandoverPage key="return" mode="return" />} />
          <Route path="/vehicles" element={<VehiclesPage />} />
          <Route path="/vehicles/:vehicleId" element={<VehicleDetailPage />} />
          <Route path="/damage-reports" element={<DamageReportPage />} />
          <Route path="/fuel-receipts" element={<FuelReceiptPage />} />
          <Route path="/expenses" element={<ExpensesPage />} />
          <Route path="/fuel-history" element={<FuelHistoryPage />} />
          <Route path="/reservations" element={<ReservationsPage />} />
          <Route path="/rides" element={<RideMatchesPage />} />
          <Route path="/maintenance/alerts" element={<MaintenanceAlertsPage />} />
          <Route path="/maintenance/calendar" element={<MaintenanceCalendarPage />} />
          <Route path="/maintenance/records/new" element={<RecordServicePage />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/reports/cost" element={<CostReportPage />} />
          <Route path="/reports/carbon" element={<CarbonReportPage />} />
          <Route path="/reports/utilization" element={<UtilizationReportPage />} />
          <Route path="/users" element={<UsersPage />} />
        </Route>
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
