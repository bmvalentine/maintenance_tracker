import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { AuthProvider } from '@/auth/AuthContext'
import { AppLayout } from '@/components/AppLayout'
import { RequireAuth } from '@/components/RequireAuth'
import { EmptyState } from '@/components/ui/Feedback'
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
            <Route index element={<Placeholder name="Dashboard" />} />
            <Route path="assets/new" element={<Placeholder name="Add car" />} />
            <Route path="assets/:assetId" element={<Placeholder name="Car detail" />} />
            <Route path="reports" element={<Placeholder name="Reports" />} />
            <Route path="settings" element={<Placeholder name="Settings" />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
