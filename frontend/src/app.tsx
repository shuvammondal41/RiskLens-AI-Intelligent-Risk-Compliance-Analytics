import { Navigate, RouterProvider, createBrowserRouter } from 'react-router-dom'
import { Layout } from '@/components/layout'
import { SignInPage } from '@/features/sign-in'
import { CopilotPage } from '@/features/copilot'
import { StatusPage } from '@/features/status'

const router = createBrowserRouter([{ element: <Layout />, children: [
  { path: '/', element: <Navigate to="/status" replace /> },
  { path: '/sign-in', element: <SignInPage /> },
  { path: '/copilot', element: <CopilotPage /> },
  { path: '/status', element: <StatusPage /> },
  { path: '*', element: <><h1 className="text-3xl font-semibold">Page not found</h1><p className="mt-4"><a href="/status" className="underline">Return to system status</a></p></> },
] }])

export function App() { return <RouterProvider router={router} /> }
