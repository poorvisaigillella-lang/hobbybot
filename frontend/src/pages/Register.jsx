import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Check, Eye, EyeOff, Loader2 } from 'lucide-react'
import { errorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import AuthShell from './AuthShell'

export function passwordProblems(password) {
  const problems = []
  if (password.length < 8) problems.push('at least 8 characters')
  if (!/[a-zA-Z]/.test(password)) problems.push('a letter')
  if (!/\d/.test(password)) problems.push('a number')
  return problems
}

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '', confirm: '' })
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const problems = passwordProblems(form.password)

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (form.name.trim().length < 2) return setError('Please enter your name (at least 2 characters).')
    if (!/^\S+@\S+\.\S+$/.test(form.email.trim())) return setError('Please enter a valid email address.')
    if (problems.length) return setError(`Password needs ${problems.join(', ')}.`)
    if (form.password !== form.confirm) return setError('Passwords do not match.')
    setLoading(true)
    try {
      await register(form.name.trim(), form.email.trim(), form.password)
      navigate('/setup', { replace: true })
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  return (
    <AuthShell
      title="Create your account"
      subtitle="Start building your personal taste profile."
      footer={<>Already have an account? <Link to="/login" className="font-medium text-brand-600 hover:underline">Log in</Link></>}
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div>
          <label htmlFor="name" className="label">Name</label>
          <input id="name" autoComplete="name" className="input" value={form.name} onChange={set('name')} placeholder="Your name" />
        </div>
        <div>
          <label htmlFor="email" className="label">Email</label>
          <input id="email" type="email" autoComplete="email" className="input" value={form.email} onChange={set('email')} placeholder="you@example.com" />
        </div>
        <div>
          <label htmlFor="password" className="label">Password</label>
          <div className="relative">
            <input id="password" type={show ? 'text' : 'password'} autoComplete="new-password" className="input pr-11"
              value={form.password} onChange={set('password')} />
            <button type="button" onClick={() => setShow(!show)} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-brand-600"
              aria-label={show ? 'Hide password' : 'Show password'}>
              {show ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>
          {form.password && (
            <ul className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs">
              {['at least 8 characters', 'a letter', 'a number'].map((rule) => (
                <li key={rule} className={`flex items-center gap-1 ${problems.includes(rule) ? 'text-slate-400' : 'text-emerald-600'}`}>
                  <Check size={12} /> {rule}
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <label htmlFor="confirm" className="label">Confirm password</label>
          <input id="confirm" type={show ? 'text' : 'password'} autoComplete="new-password" className="input"
            value={form.confirm} onChange={set('confirm')} />
        </div>
        {error && <p className="rounded-xl bg-rose-50 p-3 text-sm text-rose-700" role="alert">{error}</p>}
        <button type="submit" className="btn-primary w-full py-3" disabled={loading}>
          {loading && <Loader2 size={18} className="animate-spin" />} Create account
        </button>
      </form>
    </AuthShell>
  )
}
