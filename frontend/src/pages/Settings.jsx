import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { KeyRound, Loader2, LogOut, RotateCcw, Trash2, User } from 'lucide-react'
import { authApi, feedbackApi } from '../api'
import { errorMessage } from '../api/client'
import { PageHeader } from '../components/Feedback'
import Modal from '../components/Modal'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { passwordProblems } from './Register'

function Section({ icon: Icon, title, description, children, danger }) {
  return (
    <section className={`card p-5 sm:p-6 ${danger ? 'ring-rose-200' : ''}`}>
      <div className="mb-4 flex items-start gap-3">
        <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${danger ? 'bg-rose-50 text-rose-600' : 'bg-lavender-100 text-brand-600'}`}>
          <Icon size={20} />
        </span>
        <div>
          <h2 className="font-semibold text-slate-800">{title}</h2>
          {description && <p className="text-sm text-slate-500">{description}</p>}
        </div>
      </div>
      {children}
    </section>
  )
}

export default function Settings() {
  const { user, setUser, logout } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()

  const [account, setAccount] = useState({ name: user.name, email: user.email })
  const [savingAccount, setSavingAccount] = useState(false)
  const [pw, setPw] = useState({ current: '', next: '', confirm: '' })
  const [pwError, setPwError] = useState('')
  const [savingPw, setSavingPw] = useState(false)
  const [resetOpen, setResetOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deletePw, setDeletePw] = useState('')
  const [deleteError, setDeleteError] = useState('')
  const [working, setWorking] = useState(false)

  const saveAccount = async (e) => {
    e.preventDefault()
    setSavingAccount(true)
    try {
      const updated = await authApi.updateAccount({ name: account.name.trim(), email: account.email.trim() })
      setUser(updated)
      toast('Account updated')
    } catch (err) {
      toast(errorMessage(err), 'error')
    } finally {
      setSavingAccount(false)
    }
  }

  const changePassword = async (e) => {
    e.preventDefault()
    setPwError('')
    const problems = passwordProblems(pw.next)
    if (problems.length) return setPwError(`New password needs ${problems.join(', ')}.`)
    if (pw.next !== pw.confirm) return setPwError('New passwords do not match.')
    setSavingPw(true)
    try {
      await authApi.changePassword({ current_password: pw.current, new_password: pw.next })
      setPw({ current: '', next: '', confirm: '' })
      toast('Password changed')
    } catch (err) {
      setPwError(errorMessage(err))
    } finally {
      setSavingPw(false)
    }
  }

  const resetFeedback = async () => {
    setWorking(true)
    try {
      await feedbackApi.reset()
      setResetOpen(false)
      toast('All likes, dislikes, ratings and watched marks were cleared')
    } catch (err) {
      toast(errorMessage(err), 'error')
    } finally {
      setWorking(false)
    }
  }

  const deleteAccount = async (e) => {
    e.preventDefault()
    setDeleteError('')
    setWorking(true)
    try {
      await authApi.deleteAccount(deletePw)
      logout()
      navigate('/', { replace: true })
    } catch (err) {
      setDeleteError(errorMessage(err))
    } finally {
      setWorking(false)
    }
  }

  return (
    <div className="max-w-3xl">
      <PageHeader title="Settings" subtitle="Manage your account and recommendation data." />
      <div className="space-y-5">
        <Section icon={User} title="Account" description="Your name appears on your dashboard and in chat.">
          <form onSubmit={saveAccount} className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="s-name">Name</label>
              <input id="s-name" className="input" value={account.name} onChange={(e) => setAccount({ ...account, name: e.target.value })} />
            </div>
            <div>
              <label className="label" htmlFor="s-email">Email</label>
              <input id="s-email" type="email" className="input" value={account.email} onChange={(e) => setAccount({ ...account, email: e.target.value })} />
            </div>
            <div className="sm:col-span-2">
              <button className="btn-primary" disabled={savingAccount || (account.name === user.name && account.email === user.email)}>
                {savingAccount && <Loader2 size={16} className="animate-spin" />} Save changes
              </button>
            </div>
          </form>
        </Section>

        <Section icon={KeyRound} title="Password">
          <form onSubmit={changePassword} className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="label" htmlFor="pw-current">Current password</label>
              <input id="pw-current" type="password" autoComplete="current-password" className="input" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} />
            </div>
            <div>
              <label className="label" htmlFor="pw-next">New password</label>
              <input id="pw-next" type="password" autoComplete="new-password" className="input" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} />
            </div>
            <div>
              <label className="label" htmlFor="pw-confirm">Confirm new password</label>
              <input id="pw-confirm" type="password" autoComplete="new-password" className="input" value={pw.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} />
            </div>
            {pwError && <p className="text-sm text-rose-600 sm:col-span-3" role="alert">{pwError}</p>}
            <div className="sm:col-span-3">
              <button className="btn-primary" disabled={savingPw || !pw.current || !pw.next}>
                {savingPw && <Loader2 size={16} className="animate-spin" />} Change password
              </button>
            </div>
          </form>
        </Section>

        <Section icon={RotateCcw} title="Recommendation data"
          description="Your interests stay; this clears likes, dislikes, ratings and watched marks so recommendations start fresh.">
          <button className="btn-soft" onClick={() => setResetOpen(true)}><RotateCcw size={16} /> Reset feedback</button>
        </Section>

        <Section icon={LogOut} title="Log out" description="Your profile and preferences are saved and will be here when you log back in.">
          <button className="btn-soft" onClick={() => { logout(); navigate('/login', { replace: true }) }}><LogOut size={16} /> Log out</button>
        </Section>

        <Section icon={Trash2} title="Delete account" danger
          description="Permanently deletes your account, interests, feedback, favorites and history. This cannot be undone.">
          <button className="btn-danger" onClick={() => setDeleteOpen(true)}><Trash2 size={16} /> Delete my account</button>
        </Section>
      </div>

      <Modal open={resetOpen} onClose={() => setResetOpen(false)} title="Reset all feedback?">
        <p className="text-sm text-slate-600">All likes, dislikes, star ratings and watched/read marks will be removed. Your interests and favorites are kept.</p>
        <div className="mt-5 flex justify-end gap-2">
          <button className="btn-ghost" onClick={() => setResetOpen(false)}>Cancel</button>
          <button className="btn-danger" onClick={resetFeedback} disabled={working}>
            {working && <Loader2 size={16} className="animate-spin" />} Reset feedback
          </button>
        </div>
      </Modal>

      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Delete your account?">
        <form onSubmit={deleteAccount} className="space-y-4">
          <p className="text-sm text-slate-600">This permanently deletes everything. Enter your password to confirm.</p>
          <input type="password" className="input" placeholder="Your password" value={deletePw} onChange={(e) => setDeletePw(e.target.value)} autoComplete="current-password" aria-label="Password" />
          {deleteError && <p className="text-sm text-rose-600" role="alert">{deleteError}</p>}
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-ghost" onClick={() => setDeleteOpen(false)}>Cancel</button>
            <button className="btn-danger" disabled={working || !deletePw}>
              {working && <Loader2 size={16} className="animate-spin" />} Delete permanently
            </button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
