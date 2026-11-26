import { Link } from 'react-router-dom'
import { Logo } from '../components/Layout'

/** Shared layout for the login and register pages. */
export default function AuthShell({ title, subtitle, children, footer }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-gradient-to-br from-lavender-100 via-white to-sky-100 px-4 py-10">
      <Link to="/" className="mb-6"><Logo /></Link>
      <div className="card fade-up w-full max-w-md p-6 sm:p-8">
        <h1 className="text-2xl font-bold text-slate-800">{title}</h1>
        <p className="mt-1 text-sm text-slate-500">{subtitle}</p>
        <div className="mt-6">{children}</div>
      </div>
      <p className="mt-6 text-sm text-slate-500">{footer}</p>
    </div>
  )
}
