import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { AuthProvider } from '@/auth/AuthContext'
import { AppLayout } from '@/components/AppLayout'
import { RequireAuth } from '@/components/RequireAuth'
import { AddCarScreen } from '@/screens/AddCarScreen'
import { AssetDetailScreen } from '@/screens/AssetDetailScreen'
import { DashboardScreen } from '@/screens/DashboardScreen'
import { EditCarScreen } from '@/screens/EditCarScreen'
import { LoginScreen } from '@/screens/LoginScreen'
import { RecordFormScreen } from '@/screens/RecordFormScreen'
import { ReportsScreen } from '@/screens/ReportsScreen'
import { ScheduleFormScreen } from '@/screens/ScheduleFormScreen'
import { SettingsScreen } from '@/screens/SettingsScreen'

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
            <Route path="reports" element={<ReportsScreen />} />
            <Route path="settings" element={<SettingsScreen />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
