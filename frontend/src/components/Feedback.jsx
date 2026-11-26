import { Loader2, RefreshCw } from 'lucide-react'
import { Link } from 'react-router-dom'

export function Spinner({ label = 'Loading…' }) {
  return (
    <div className="flex items-center justify-center gap-2 py-12 text-slate-500" role="status">
      <Loader2 className="animate-spin text-brand-500" size={22} /> {label}
    </div>
  )
}

export function EmptyState({ icon: Icon, title, message, action }) {
  return (
    <div className="card flex flex-col items-center gap-3 px-6 py-10 text-center">
      {Icon && (
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-lavender-100 text-brand-600">
          <Icon size={26} />
        </div>
      )}
      <h3 className="font-semibold text-slate-800">{title}</h3>
      {message && <p className="max-w-md text-sm text-slate-500">{message}</p>}
      {action && (
        action.to ? (
          <Link to={action.to} className="btn-primary mt-1">{action.label}</Link>
        ) : (
          <button onClick={action.onClick} className="btn-primary mt-1">{action.label}</button>
        )
      )}
    </div>
  )
}

export function ErrorBox({ message, onRetry }) {
  return (
    <div className="card flex flex-col items-center gap-3 px-6 py-8 text-center">
      <p className="text-sm text-rose-600">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="btn-soft">
          <RefreshCw size={16} /> Try again
        </button>
      )}
    </div>
  )
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-2xl font-bold text-slate-800 sm:text-3xl">{title}</h1>
        {subtitle && <p className="mt-1 text-slate-500">{subtitle}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  )
}
