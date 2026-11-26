import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Bot, Compass, Library, Heart, LayoutDashboard, ListChecks, LogOut, Menu, MessageCircle, Settings, Sparkles, X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const NAV = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/recommendations', label: 'Recommendations', icon: Sparkles },
  { to: '/explore', label: 'Explore', icon: Compass },
  { to: '/library', label: 'Library', icon: Library },
  { to: '/chat', label: 'HobbyBot Chat', icon: MessageCircle },
  { to: '/favorites', label: 'Favorites', icon: Heart },
  { to: '/interests', label: 'My Interests', icon: ListChecks },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function Logo({ className = '' }) {
  return (
    <span className={`flex items-center gap-2 font-bold text-brand-700 ${className}`}>
      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-sky-400 text-white shadow-md shadow-violet-300">
        <Bot size={20} />
      </span>
      <span className="text-xl">HobbyBot</span>
    </span>
  )
}

function NavItems({ onNavigate }) {
  return (
    <nav className="flex flex-col gap-1">
      {NAV.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
              isActive ? 'bg-brand-600 text-white shadow-md shadow-violet-300' : 'text-slate-600 hover:bg-lavender-100 hover:text-brand-700'
            }`
          }
        >
          <Icon size={18} /> {label}
        </NavLink>
      ))}
    </nav>
  )
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [open, setOpen] = useState(false)

  useEffect(() => setOpen(false), [location.pathname])

  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  const userBox = (
    <div className="flex items-center gap-3 rounded-2xl bg-lavender-100 p-3">
      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-brand-400 to-sky-400 font-semibold text-white">
        {user?.name?.[0]?.toUpperCase()}
      </span>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-semibold text-slate-800">{user?.name}</p>
        <p className="truncate text-xs text-slate-500">{user?.email}</p>
      </div>
      <button onClick={handleLogout} className="rounded-lg p-2 text-slate-500 hover:bg-white hover:text-rose-600" title="Log out" aria-label="Log out">
        <LogOut size={18} />
      </button>
    </div>
  )

  return (
    <div className="min-h-screen bg-gradient-to-br from-lavender-50 via-white to-sky-50">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col gap-6 border-r border-violet-100 bg-white/80 p-5 backdrop-blur lg:flex">
        <NavLink to="/dashboard"><Logo /></NavLink>
        <NavItems />
        <div className="mt-auto">{userBox}</div>
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-violet-100 bg-white/90 px-4 py-3 backdrop-blur lg:hidden">
        <NavLink to="/dashboard"><Logo /></NavLink>
        <button onClick={() => setOpen(true)} className="rounded-lg p-2 text-slate-600 hover:bg-lavender-100" aria-label="Open menu">
          <Menu size={22} />
        </button>
      </header>

      {open && (
        <div className="fixed inset-0 z-40 bg-slate-900/40 lg:hidden" onClick={() => setOpen(false)}>
          <aside className="fade-up flex h-full w-72 max-w-[85%] flex-col gap-6 bg-white p-5" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between">
              <Logo />
              <button onClick={() => setOpen(false)} className="rounded-lg p-2 hover:bg-lavender-100" aria-label="Close menu">
                <X size={20} />
              </button>
            </div>
            <NavItems onNavigate={() => setOpen(false)} />
            <div className="mt-auto">{userBox}</div>
          </aside>
        </div>
      )}

      <main className="px-4 py-6 sm:px-6 lg:ml-64 lg:px-10 lg:py-8">
        <div className="mx-auto max-w-7xl">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
