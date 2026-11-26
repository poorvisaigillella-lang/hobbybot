import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-lavender-50 px-4 text-center">
      <Compass size={48} className="text-brand-500" />
      <h1 className="text-3xl font-bold text-slate-800">Page not found</h1>
      <p className="text-slate-500">The page you are looking for doesn’t exist.</p>
      <Link to="/" className="btn-primary">Back to home</Link>
    </div>
  )
}
