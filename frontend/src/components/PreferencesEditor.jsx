import { useState } from 'react'
import { Check, Languages, LayoutGrid } from 'lucide-react'
import { profileApi } from '../api'
import { errorMessage } from '../api/client'
import { useToast } from '../context/ToastContext'
import { CATEGORIES } from '../utils/categories'
import { LANGUAGES } from '../utils/interestSections'

function Chip({ on, onClick, children }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={on}
      className={`flex items-center gap-1.5 rounded-full px-3.5 py-2 text-sm font-medium transition ${on ? 'bg-brand-600 text-white shadow-md shadow-violet-200' : 'bg-white text-slate-600 ring-1 ring-violet-200 hover:bg-lavender-100'}`}>
      {on && <Check size={14} />} {children}
    </button>
  )
}

/** Preferred languages, favourite categories and a short bio — saved to the profile instantly. */
export default function PreferencesEditor({ profile, onProfileChange }) {
  const toast = useToast()
  const [bio, setBio] = useState(profile?.bio || '')
  const [saved, setSaved] = useState(false)
  const prefs = profile?.preferences || {}
  const languages = prefs.languages || []
  const categories = prefs.favorite_categories || []

  const save = async (patch) => {
    try {
      onProfileChange(await profileApi.update(patch))
      setSaved(true)
      setTimeout(() => setSaved(false), 1500)
    } catch (e) {
      toast(errorMessage(e), 'error')
    }
  }

  const toggle = (list, value) => (list.includes(value) ? list.filter((v) => v !== value) : [...list, value])

  return (
    <div className="space-y-6">
      <div>
        <h3 className="flex items-center gap-2 font-semibold text-slate-800"><Languages size={18} className="text-brand-600" /> Preferred languages</h3>
        <p className="text-sm text-slate-500">HobbyBot leans towards content in these languages.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {LANGUAGES.map((lang) => (
            <Chip key={lang} on={languages.includes(lang)} onClick={() => save({ preferences: { languages: toggle(languages, lang) } })}>{lang}</Chip>
          ))}
        </div>
      </div>
      <div>
        <h3 className="flex items-center gap-2 font-semibold text-slate-800"><LayoutGrid size={18} className="text-brand-600" /> Favourite categories</h3>
        <p className="text-sm text-slate-500">These get a small boost in your recommendations.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {Object.entries(CATEGORIES).map(([key, info]) => (
            <Chip key={key} on={categories.includes(key)} onClick={() => save({ preferences: { favorite_categories: toggle(categories, key) } })}>
              <info.icon size={14} /> {key === 'hobby' ? 'Hobbies' : info.plural}
            </Chip>
          ))}
        </div>
      </div>
      <div>
        <label htmlFor="bio" className="font-semibold text-slate-800">Anything else you enjoy? <span className="font-normal text-slate-400">(optional)</span></label>
        <textarea id="bio" rows={3} maxLength={1000} className="input mt-2" value={bio} onChange={(e) => setBio(e.target.value)}
          onBlur={() => bio !== (profile?.bio || '') && save({ bio })}
          placeholder="e.g. I love cozy mysteries, road trips and anything with space in it" />
      </div>
      {saved && <p className="flex items-center gap-1 text-sm text-emerald-600"><Check size={14} /> Saved</p>}
    </div>
  )
}
