import { Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { AppShell } from './layout/AppShell';
import { LoginPage } from './pages/LoginPage';
import { HandoverPage } from './pages/HandoverPage';
import { PlaceholderPage } from './pages/PlaceholderPage';
import { TripRequestPage } from './pages/TripRequestPage';
import { VehiclesPage } from './pages/VehiclesPage';

/** Opt in to React Router v7 behaviour now (removes the upgrade warnings). */
export const ROUTER_FUTURE = { v7_startTransition: true, v7_relativeSplatPath: true } as const;

/** Routes follow the screen list in docs/ui_ux_flow_and_dashboard.md §6.4. */
const SCREENS: { path: string; title: string; story: string }[] = [
  { path: '/reservations', title: 'Reservations', story: 'US-40' },
  { path: '/rides', title: 'Ride matches', story: 'US-41' },
  { path: '/fuel-receipts', title: 'Fuel receipts', story: 'US-44' },
  { path: '/maintenance/alerts', title: 'Maintenance alerts', story: 'US-43' },
  { path: '/maintenance/calendar', title: 'Maintenance calendar', story: 'US-43' },
  { path: '/maintenance/records/new', title: 'Record service', story: 'US-43' },
  { path: '/dashboard', title: 'Fleet overview', story: 'US-45' },
  { path: '/users', title: 'Users & licences', story: 'a supporting screen' },
  { path: '/reports/cost', title: 'Cost report', story: 'US-45' },
  { path: '/reports/carbon', title: 'Carbon footprint', story: 'US-45' },
  { path: '/reports/utilization', title: 'Utilisation', story: 'US-45' },
];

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
          {SCREENS.map((s) => (
            <Route key={s.path} path={s.path} element={<PlaceholderPage title={s.title} story={s.story} />} />
          ))}
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
