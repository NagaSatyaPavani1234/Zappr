import { lazy, StrictMode, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import './index.css'
import { Loading } from './ui'

// Each page loads only when it is opened, so the customer form stays fast on phones.
const Layout = lazy(() => import('./Layout'))
const Login = lazy(() => import('./pages/Login'))
const Forgot = lazy(() => import('./pages/Forgot'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const FollowUps = lazy(() => import('./pages/FollowUps'))
const Enquiries = lazy(() => import('./pages/Enquiries'))
const Capture = lazy(() => import('./pages/Capture'))
const Products = lazy(() => import('./pages/Products'))
const HowItWorks = lazy(() => import('./pages/HowItWorks'))
const Settings = lazy(() => import('./pages/Settings'))
const Admin = lazy(() => import('./pages/Admin'))
const PublicForm = lazy(() => import('./pages/PublicForm'))

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <Suspense fallback={<Loading />}>
        <Routes>
          <Route path="/f/:slug" element={<PublicForm />} />
          <Route path="/login" element={<Login />} />
          <Route path="/forgot" element={<Forgot />} />
          <Route path="/admin" element={<Admin />} />
          <Route path="/register" element={<Login register />} />
          <Route element={<Layout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/follow-ups" element={<FollowUps />} />
            <Route path="/enquiries" element={<Enquiries />} />
            <Route path="/capture" element={<Capture />} />
            <Route path="/products" element={<Products />} />
            <Route path="/how-it-works" element={<HowItWorks />} />
            <Route path="/settings" element={<Settings />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  </StrictMode>,
)
