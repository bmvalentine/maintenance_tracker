import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { AuthProvider } from '@/auth/AuthContext'
import { AppLayout } from '@/components/AppLayout'
import { RequireAuth } from '@/components/RequireAuth'
import { EmptyState } from '@/components/ui/Feedback'
import { AddCarScreen } from '@/screens/AddCarScreen'
import { AssetDetailScreen } from '@/screens/AssetDetailScreen'
import { DashboardScreen } from '@/screens/DashboardScreen'
import { EditCarScreen } from '@/screens/EditCarScreen'
import { RecordFormScreen } from '@/screens/RecordFormScreen'
import { ScheduleFormScreen } from '@/screens/ScheduleFormScreen'
import { LoginScreen } from '@/screens/LoginScreen'

/** Screens still to be built in later milestones. */
function Placeholder({ name }: { name: string }) {
  return <EmptyState title={`${name} coming soon`} body="This screen has not been built yet." />
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginScreen />} />

          <Route
            element={
              <RequireAuth>
                <AppLayout />
              </RequireAuth>
            }
          >
            <Route index element={<DashboardScreen />} />
            <Route path="assets/new" element={<AddCarScreen />} />
            <Route path="assets/:assetId" element={<AssetDetailScreen />} />
            <Route path="assets/:assetId/edit" element={<EditCarScreen />} />
            <Route path="assets/:assetId/records/new" element={<RecordFormScreen />} />
            <Route
              path="assets/:assetId/records/:recordId/edit"
              element={<RecordFormScreen />}
            />
            <Route
              path="assets/:assetId/schedules/:scheduleId/complete"
              element={<RecordFormScreen />}
            />
            <Route path="assets/:assetId/schedules/new" element={<ScheduleFormScreen />} />
            <Route
              path="assets/:assetId/schedules/:scheduleId/edit"
              element={<ScheduleFormScreen />}
            />
            <Route path="reports" element={<Placeholder name="Reports" />} />
            <Route path="settings" element={<Placeholder name="Settings" />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
