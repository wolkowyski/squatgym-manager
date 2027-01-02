import { Center, Loader } from '@mantine/core'
import { lazy, Suspense, useState } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { tokenStore } from './api'
import Layout from './Layout'
import FirstPassword from './pages/FirstPassword'
import Login from './pages/Login'
import { SessionProvider, useCurrentUser, useSession } from './session'

const Cover = lazy(() => import('./pages/Cover'))
const Home = lazy(() => import('./pages/Home'))
const EntryCheck = lazy(() => import('./pages/EntryCheck'))
const Members = lazy(() => import('./pages/Members'))
const MemberPage = lazy(() => import('./pages/MemberPage'))
const Payments = lazy(() => import('./pages/Payments'))
const Classes = lazy(() => import('./pages/Classes'))
const ClassPage = lazy(() => import('./pages/ClassPage'))
const Staff = lazy(() => import('./pages/Staff'))
const Tasks = lazy(() => import('./pages/Tasks'))
const StockPage = lazy(() => import('./pages/Stock'))
const Machines = lazy(() => import('./pages/Machines'))
const MachinePage = lazy(() => import('./pages/MachinePage'))
const Reports = lazy(() => import('./pages/Reports'))
const Messages = lazy(() => import('./pages/Messages'))
const Users = lazy(() => import('./pages/Users'))
const Audit = lazy(() => import('./pages/Audit'))
const Account = lazy(() => import('./pages/Account'))
const Help = lazy(() => import('./pages/Help'))
const NotificationsPage = lazy(() => import('./pages/Notifications'))
const PortalAccount = lazy(() => import('./pages/PortalAccount'))
const PortalPay = lazy(() => import('./pages/PortalPay'))
const Logbook = lazy(() => import('./pages/Logbook'))
const Plans = lazy(() => import('./pages/Plans'))
const PortalPlan = lazy(() => import('./pages/PortalPlan'))
const PortalSchedule = lazy(() => import('./pages/PortalSchedule'))
const PortalAttendance = lazy(() => import('./pages/PortalAttendance'))
const PortalHealth = lazy(() => import('./pages/PortalHealth'))

function Guard({ permission, children }: { permission?: string; children: React.ReactNode }) {
  const { can } = useSession()
  if (permission && !can(permission)) return <Navigate to="/" replace />
  return children
}

export default function App() {
  const { me, loading, onLogin } = useCurrentUser()
  const { pathname, search } = useLocation()
  const [entering, setEntering] = useState(() => search === '?entrar' || !!tokenStore.get())
  const wait = <Center h="100vh"><Loader /></Center>
  if (loading) return wait
  // Whoever had a session, or follows a link to a page of the system, goes straight to the form.
  if (!me) return entering || pathname !== '/' ? <Login onLogin={onLogin} onCover={() => setEntering(false)} /> : <Suspense fallback={wait}><Cover onEnter={() => setEntering(true)} /></Suspense>
  if (me.must_change_password) return <SessionProvider me={me}><FirstPassword /></SessionProvider>
  return (
    <SessionProvider me={me}>
      <Layout>
        <Suspense fallback={<Center py="xl"><Loader /></Center>}>
          {me.role === 'member' ? (
            // Member portal (2026 design, actor Alumno).
            <Routes>
              <Route path="/" element={<PortalAccount />} />
              <Route path="/pagar" element={<PortalPay />} />
              <Route path="/plan" element={<PortalPlan />} />
              <Route path="/cronograma" element={<PortalSchedule />} />
              <Route path="/asistencia" element={<PortalAttendance />} />
              <Route path="/salud" element={<PortalHealth />} />
              <Route path="/notificaciones" element={<NotificationsPage />} />
              <Route path="/mi-cuenta" element={<Account />} />
              <Route path="/ayuda" element={<Help />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          ) : (
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/ingreso" element={<Guard permission="checkins.write"><EntryCheck /></Guard>} />
            <Route path="/socios" element={<Guard permission="members.read"><Members /></Guard>} />
            <Route path="/socios/:id" element={<Guard permission="members.read"><MemberPage /></Guard>} />
            <Route path="/pagos" element={<Guard permission="payments.read"><Payments /></Guard>} />
            <Route path="/clases" element={<Classes />} />
            <Route path="/clases/:id" element={<ClassPage />} />
            <Route path="/planificaciones" element={<Guard permission="plans.write"><Plans /></Guard>} />
            <Route path="/personal" element={<Guard permission="staff.read"><Staff /></Guard>} />
            <Route path="/tareas" element={<Tasks />} />
            <Route path="/novedades" element={<Guard permission="logbook.read"><Logbook /></Guard>} />
            <Route path="/stock" element={<Guard permission="stock.read"><StockPage /></Guard>} />
            <Route path="/maquinas" element={<Machines />} />
            <Route path="/maquinas/:id" element={<MachinePage />} />
            <Route path="/informes" element={<Guard permission="reports.read"><Reports /></Guard>} />
            <Route path="/mensajes" element={<Guard permission="messages.send"><Messages /></Guard>} />
            <Route path="/usuarios" element={<Guard permission="users.manage"><Users /></Guard>} />
            <Route path="/auditoria" element={<Guard permission="audit.read"><Audit /></Guard>} />
            <Route path="/notificaciones" element={<NotificationsPage />} />
            <Route path="/mi-cuenta" element={<Account />} />
            <Route path="/ayuda" element={<Help />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
          )}
        </Suspense>
      </Layout>
    </SessionProvider>
  )
}
