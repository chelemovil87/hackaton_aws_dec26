import { Navigate, Route, Routes } from 'react-router-dom'
import TenantLayout from './components/TenantLayout'
import Admin from './pages/Admin'
import Cashier from './pages/Cashier'
import Home from './pages/Home'
import Kds, { Bar } from './pages/Kds'
import Login from './pages/Login'
import Orders from './pages/Orders'
import Queue from './pages/Queue'
import Reports from './pages/Reports'
import Team from './pages/Team'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />
      <Route path="/t/:tenantId" element={<TenantLayout />}>
        <Route path="pos/orders" element={<Orders />} />
        <Route path="pos/kds" element={<Kds />} />
        <Route path="pos/bar" element={<Bar />} />
        <Route path="pos/queue" element={<Queue />} />
        <Route path="pos/cashier" element={<Cashier />} />
        <Route path="team" element={<Team />} />
        <Route path="reports" element={<Reports />} />
        <Route path="admin" element={<Admin />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
