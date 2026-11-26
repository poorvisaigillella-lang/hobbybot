import { useEffect, useState } from 'react'
import { SlidersHorizontal } from 'lucide-react'
import { profileApi } from '../api'
import { errorMessage } from '../api/client'
import CategoryEditor from '../components/CategoryEditor'
import PreferencesEditor from '../components/PreferencesEditor'
import { ErrorBox, PageHeader, Spinner } from '../components/Feedback'
import { INTEREST_SECTIONS } from '../utils/interestSections'

const TAB_KEY = 'hobbybot_interests_tab'

/** My Interests: view, add, edit and delete everything HobbyBot knows about your taste. */
export default function Interests() {
  const [profile, setProfile] = useState(null)
  const [error, setError] = useState('')
  const [tab, setTab] = useState(() => {
    try {
      return sessionStorage.getItem(TAB_KEY) || 'watch'
    } catch {
      return 'watch'
    }
  })

  const load = () => {
    setError('')
    profileApi.get().then(setProfile).catch((e) => setError(errorMessage(e)))
  }
  useEffect(load, [])

  const choose = (key) => {
    setTab(key)
    try {
      sessionStorage.setItem(TAB_KEY, key)
    } catch {
      /* ignore */
    }
  }

  const tabs = [...INTEREST_SECTIONS, { key: 'preferences', title: 'Languages & preferences', icon: SlidersHorizontal }]
  const section = tabs.find((s) => s.key === tab) || INTEREST_SECTIONS[0]

  return (
    <div>
      <PageHeader title="My Interests" subtitle="Everything here shapes your recommendations. Changes save instantly." />

      <div className="mb-5 flex gap-2 overflow-x-auto pb-1 scrollbar-thin" role="tablist">
        {tabs.map((s) => (
          <button key={s.key} role="tab" aria-selected={tab === s.key} onClick={() => choose(s.key)}
            className={`flex shrink-0 items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition ${
              tab === s.key ? 'bg-brand-600 text-white shadow-md shadow-violet-200' : 'bg-white text-slate-600 ring-1 ring-violet-100 hover:bg-lavender-100'}`}>
            <s.icon size={16} /> {s.title}
          </button>
        ))}
      </div>

      <div className="card p-5 sm:p-6">
        {error ? <ErrorBox message={error} onRetry={load} /> : !profile ? <Spinner /> : section.key === 'preferences' ? (
          <PreferencesEditor profile={profile} onProfileChange={setProfile} />
        ) : (
          <CategoryEditor key={section.key} section={section} profile={profile} onProfileChange={setProfile} />
        )}
      </div>
    </div>
  )
}
