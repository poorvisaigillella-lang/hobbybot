import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Check, LayoutGrid, Loader2, SlidersHorizontal } from 'lucide-react'
import { interestsApi, profileApi } from '../api'
import { errorMessage } from '../api/client'
import CategoryCards from '../components/CategoryCards'
import CategoryEditor from '../components/CategoryEditor'
import { ErrorBox, Spinner } from '../components/Feedback'
import { Logo } from '../components/Layout'
import PreferencesEditor from '../components/PreferencesEditor'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { INTEREST_SECTIONS } from '../utils/interestSections'

const INTRO = { key: 'categories', title: 'What do you enjoy?', icon: LayoutGrid }
const PREFERENCES = { key: 'preferences', title: 'Languages & preferences', icon: SlidersHorizontal }

/**
 * Onboarding:
 * 1. pick the categories you enjoy (image cards)
 * 2. one step per picked category: search and pick titles you've already enjoyed (posters)
 * 3. languages & preferences
 * Every choice is saved to the database immediately; Finish marks the profile as complete.
 */
export default function ProfileSetup() {
  const { user, refreshUser } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const [step, setStep] = useState(0)
  const [profile, setProfile] = useState(null)
  const [error, setError] = useState('')
  const [finishing, setFinishing] = useState(false)

  const load = () => {
    setError('')
    profileApi.get().then(setProfile).catch((e) => setError(errorMessage(e)))
  }
  useEffect(load, [])

  const picked = profile?.preferences?.favorite_categories || []
  const steps = useMemo(() => {
    const chosen = INTEREST_SECTIONS.filter((s) => s.categories.some((c) => picked.includes(c)))
    return [INTRO, ...chosen, PREFERENCES]
  }, [picked])
  const current = steps[Math.min(step, steps.length - 1)]
  const last = step >= steps.length - 1

  const toggleCategory = async (key) => {
    const next = picked.includes(key) ? picked.filter((c) => c !== key) : [...picked, key]
    setProfile((p) => ({ ...p, preferences: { ...p.preferences, favorite_categories: next } }))
    try {
      setProfile(await profileApi.update({ preferences: { favorite_categories: next } }))
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  const finish = async () => {
    setFinishing(true)
    try {
      const interests = await interestsApi.list()
      await profileApi.update({ onboarding_complete: true })
      await refreshUser()
      toast(interests.length ? 'Your profile is saved!' : 'Profile saved — add favourites any time in My Interests')
      navigate('/dashboard', { replace: true })
    } catch (e) {
      toast(errorMessage(e), 'error')
    } finally {
      setFinishing(false)
    }
  }

  const next = () => {
    if (current.key === 'categories' && picked.length === 0) {
      toast('Pick at least one category to continue', 'error')
      return
    }
    setStep((s) => s + 1)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-lavender-100 via-white to-sky-100 px-4 py-6 sm:py-10">
      <div className="mx-auto max-w-4xl">
        <div className="mb-6 flex items-center justify-between">
          <Logo />
          <button onClick={finish} className="btn-ghost text-sm" disabled={finishing}>Skip for now</button>
        </div>

        <div className="card p-5 sm:p-8">
          <p className="text-sm font-medium text-brand-600">Step {Math.min(step, steps.length - 1) + 1} of {steps.length}</p>
          <div className="mt-3 flex gap-1.5" aria-hidden="true">
            {steps.map((s, i) => (
              <span key={s.key} title={s.title} className={`h-2 flex-1 rounded-full transition ${i <= step ? 'bg-brand-500' : 'bg-lavender-200'}`} />
            ))}
          </div>

          <div className="mt-6 flex items-center gap-3">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-sky-400 text-white shadow-md shadow-violet-200">
              <current.icon size={22} />
            </span>
            <div>
              <h1 className="text-2xl font-bold text-slate-800">
                {current.key === 'categories' ? `Hi ${user?.name?.split(' ')[0]}! What do you enjoy?` : current.title}
              </h1>
              <p className="text-sm text-slate-500">
                {current.key === 'categories' && 'Pick everything you’re into — we’ll ask a little about each one.'}
                {current.searchGroup && 'Search and tap the ones you’ve enjoyed. Pick as many as you like.'}
                {current.hobby && 'Choose hobbies you do — HobbyBot will suggest related ones.'}
                {current.key === 'preferences' && 'Almost done! A few preferences to fine-tune your picks.'}
              </p>
            </div>
          </div>

          <div className="mt-6">
            {error ? <ErrorBox message={error} onRetry={load} /> : !profile ? <Spinner /> : (
              <>
                {current.key === 'categories' && <CategoryCards selected={picked} onToggle={toggleCategory} />}
                {current.categories && (
                  <CategoryEditor key={current.key} section={current} profile={profile} onProfileChange={setProfile} compactExtras />
                )}
                {current.key === 'preferences' && <PreferencesEditor profile={profile} onProfileChange={setProfile} />}
              </>
            )}
          </div>

          <div className="mt-8 flex justify-between border-t border-violet-100 pt-5">
            <button className="btn-ghost" onClick={() => setStep(step - 1)} disabled={step === 0}>
              <ArrowLeft size={16} /> Back
            </button>
            {last ? (
              <button className="btn-primary" onClick={finish} disabled={finishing}>
                {finishing ? <Loader2 size={16} className="animate-spin" /> : <Check size={16} />} Save profile & see recommendations
              </button>
            ) : (
              <button className="btn-primary" onClick={next}>
                Next <ArrowRight size={16} />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
