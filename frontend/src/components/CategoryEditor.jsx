import { useEffect, useMemo, useState } from 'react'
import { Check, ChevronDown, Loader2, Plus, Search, X } from 'lucide-react'
import { contentApi, interestsApi, profileApi } from '../api'
import { errorMessage } from '../api/client'
import { useToast } from '../context/ToastContext'
import { categoryInfo } from '../utils/categories'
import Cover from './Cover'
import Modal from './Modal'
import PosterSearch from './PosterSearch'
import SelectedPosters from './SelectedPosters'
import StarRating from './StarRating'
import TagInput from './TagInput'

/** Manual add / edit form — for titles that online search cannot find. */
function InterestForm({ section, initial, onSubmit, onCancel, submitLabel }) {
  const [form, setForm] = useState(initial)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const id = `form-${section.key}`

  const submit = async (e) => {
    e.preventDefault()
    if (!form.title.trim()) return setError('Please enter a title.')
    setSaving(true)
    setError('')
    try {
      await onSubmit({ ...form, title: form.title.trim(), creator: form.creator?.trim() || null })
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
        <div>
          <label className="label" htmlFor={`${id}-title`}>Title</label>
          <input id={`${id}-title`} className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        </div>
        {section.categories.length > 1 && (
          <div>
            <label className="label" htmlFor={`${id}-type`}>Type</label>
            <select id={`${id}-type`} className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              {section.categories.map((c) => <option key={c} value={c}>{categoryInfo(c).label}</option>)}
            </select>
          </div>
        )}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <span className="label">Your rating</span>
          <StarRating value={form.rating || 0} onChange={(rating) => setForm({ ...form, rating })} size={22} />
        </div>
        <div>
          <label className="label" htmlFor={`${id}-creator`}>Creator <span className="font-normal text-slate-400">(optional)</span></label>
          <input id={`${id}-creator`} className="input" value={form.creator || ''} placeholder="Director, author, artist…"
            onChange={(e) => setForm({ ...form, creator: e.target.value })} />
        </div>
      </div>
      <div>
        <span className="label">Genres <span className="font-normal text-slate-400">(helps recommendations)</span></span>
        <TagInput value={form.genres} onChange={(genres) => setForm({ ...form, genres })} placeholder="e.g. mystery, comedy" />
      </div>
      {error && <p className="text-sm text-rose-600" role="alert">{error}</p>}
      <div className="flex gap-2">
        <button type="submit" className="btn-primary" disabled={saving}>
          {saving ? <Loader2 size={16} className="animate-spin" /> : <Check size={16} />} {submitLabel}
        </button>
        {onCancel && <button type="button" className="btn-ghost" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  )
}

const HOBBY_GROUP_ORDER = [
  'Creative & Arts', 'Music & Performing', 'Outdoor & Adventure', 'Sports & Fitness', 'Games & Tech',
  'Food & Home', 'Learning & Mind', 'Social & Collecting',
]

/** One selectable hobby photo card. */
function HobbyCard({ hobby, on, busy, onToggle }) {
  return (
    <button type="button" onClick={onToggle} aria-pressed={on} disabled={busy}
      className={`group relative aspect-[4/3] overflow-hidden rounded-2xl text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-lg ${on ? 'ring-4 ring-brand-500' : 'ring-1 ring-violet-100'}`}>
      <Cover item={hobby} fit="cover" className="absolute inset-0 h-full w-full transition duration-300 group-hover:scale-105" />
      <span className="absolute inset-0 bg-gradient-to-t from-slate-900/80 via-slate-900/10 to-transparent" />
      <span className="absolute bottom-2 left-3 right-3 text-sm font-semibold leading-tight text-white drop-shadow">{hobby.title}</span>
      <span className={`absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-full transition ${on ? 'bg-brand-600 text-white' : 'bg-white/80 text-slate-500'}`}>
        {busy ? <Loader2 size={14} className="animate-spin" /> : on ? <Check size={16} /> : <Plus size={16} />}
      </span>
    </button>
  )
}

/** Hobby picker: searchable photo cards grouped by type, plus custom hobbies. */
function HobbyPicker({ entries, setEntries }) {
  const toast = useToast()
  const [catalog, setCatalog] = useState([])
  const [loading, setLoading] = useState(true)
  const [custom, setCustom] = useState('')
  const [busy, setBusy] = useState(null)
  const [query, setQuery] = useState('')
  const [group, setGroup] = useState('All')

  useEffect(() => {
    contentApi.list({ category: 'hobby', limit: 100 })
      .then((page) => setCatalog(page.items))
      .catch((e) => toast(errorMessage(e), 'error'))
      .finally(() => setLoading(false))
  }, [toast])

  const byTitle = useMemo(() => Object.fromEntries(entries.map((e) => [e.title.toLowerCase(), e])), [entries])

  const toggle = async (title, contentId) => {
    const existing = byTitle[title.toLowerCase()]
    setBusy(title)
    try {
      if (existing) {
        await interestsApi.remove(existing.id)
        setEntries((list) => list.filter((e) => e.id !== existing.id))
      } else {
        const created = contentId
          ? await interestsApi.select({ content_id: contentId })
          : await interestsApi.add({ category: 'hobby', title })
        setEntries((list) => [created, ...list])
      }
    } catch (e) {
      toast(errorMessage(e), 'error')
    } finally {
      setBusy(null)
    }
  }

  const addCustom = async (e) => {
    e.preventDefault()
    const title = custom.trim()
    if (!title) return
    if (byTitle[title.toLowerCase()]) return toast('That hobby is already selected', 'error')
    const match = catalog.find((h) => h.title.toLowerCase() === title.toLowerCase())
    await toggle(match ? match.title : title, match?.id)
    setCustom('')
  }

  const groupOf = (h) => h.extra?.group || 'Other'
  const groups = [...HOBBY_GROUP_ORDER.filter((g) => catalog.some((h) => groupOf(h) === g)),
    ...(catalog.some((h) => !HOBBY_GROUP_ORDER.includes(groupOf(h))) ? ['Other'] : [])]
  const words = query.toLowerCase().split(/\s+/).filter(Boolean)
  const matches = (h) => words.every((w) => [h.title, h.description, ...h.genres, ...h.tags].join(' ').toLowerCase().includes(w))
  const visible = catalog.filter((h) => {
    if (group === 'Selected') return Boolean(byTitle[h.title.toLowerCase()])
    if (group !== 'All' && groupOf(h) !== group) return false
    return matches(h)
  })
  const selectedCount = catalog.filter((h) => byTitle[h.title.toLowerCase()]).length
  const catalogTitles = new Set(catalog.map((c) => c.title.toLowerCase()))
  const customEntries = entries.filter((e) => !catalogTitles.has(e.title.toLowerCase()))
  // Show headed sections when browsing everything; a flat grid when searching or filtering.
  const sections = group === 'All' && !words.length
    ? groups.map((g) => [g, visible.filter((h) => groupOf(h) === g)])
    : [[null, visible]]

  const chip = (key, label) => (
    <button key={key} type="button" onClick={() => setGroup(key)} aria-pressed={group === key}
      className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-medium transition ${group === key ? 'bg-brand-600 text-white' : 'bg-white text-slate-600 ring-1 ring-violet-200 hover:bg-lavender-100'}`}>
      {label}
    </button>
  )

  return (
    <div className="space-y-5">
      <div>
        <h3 className="font-semibold text-slate-800">Which of these do you enjoy?</h3>
        <p className="text-sm text-slate-500">{catalog.length || 'Many'} hobbies to choose from — tap as many as you like.</p>
        <div className="relative mt-3">
          <Search size={18} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
          <input className="input pl-10" value={query} onChange={(e) => { setQuery(e.target.value); if (group === 'Selected') setGroup('All') }}
            placeholder="Search hobbies… e.g. music, outdoor, cricket, crafts" aria-label="Search hobbies" />
        </div>
        <div className="mt-3 flex gap-2 overflow-x-auto pb-1 scrollbar-thin">
          {chip('All', `All (${catalog.length})`)}
          {groups.map((g) => chip(g, `${g} (${catalog.filter((h) => groupOf(h) === g).length})`))}
          {chip('Selected', `Selected (${selectedCount})`)}
        </div>
        {loading ? (
          <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {Array.from({ length: 8 }).map((_, i) => <div key={i} className="aspect-[4/3] animate-pulse rounded-2xl bg-lavender-100" />)}
          </div>
        ) : visible.length === 0 ? (
          <p className="mt-4 rounded-2xl border-2 border-dashed border-violet-200 p-6 text-center text-sm text-slate-500">
            {group === 'Selected' ? 'No hobbies selected yet.' : `No hobbies match “${query}”. You can add it as your own below.`}
          </p>
        ) : (
          sections.map(([title, list]) => list.length > 0 && (
            <div key={title || 'all'} className="mt-4">
              {title && <h4 className="mb-2 text-sm font-semibold text-slate-600">{title}</h4>}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
                {list.map((h) => (
                  <HobbyCard key={h.id} hobby={h} on={Boolean(byTitle[h.title.toLowerCase()])} busy={busy === h.title}
                    onToggle={() => toggle(h.title, h.id)} />
                ))}
              </div>
            </div>
          ))
        )}
      </div>
      <div>
        <h3 className="font-semibold text-slate-800">Something else?</h3>
        <form onSubmit={addCustom} className="mt-2 flex gap-2">
          <input className="input" placeholder="Add your own hobby, e.g. Kite flying" value={custom} onChange={(e) => setCustom(e.target.value)} maxLength={200} aria-label="Custom hobby" />
          <button className="btn-primary shrink-0" type="submit"><Plus size={16} /> Add</button>
        </form>
        {customEntries.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {customEntries.map((e) => (
              <span key={e.id} className="chip bg-teal-100 px-3 py-1.5 text-sm text-teal-700">
                {e.title}
                <button onClick={() => toggle(e.title)} aria-label={`Remove ${e.title}`}><X size={14} /></button>
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

/** Everything a user can tell us about one area: titles (via poster search), genres, creators, preferences. */
export default function CategoryEditor({ section, profile, onProfileChange, compactExtras = false }) {
  const toast = useToast()
  const [entries, setEntries] = useState([])
  const [genreOptions, setGenreOptions] = useState([])
  const [loading, setLoading] = useState(true)
  const [manual, setManual] = useState(null) // prefilled manual-add form
  const [editing, setEditing] = useState(null)
  const [extrasOpen, setExtrasOpen] = useState(!compactExtras)
  const [savedFlash, setSavedFlash] = useState(false)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    Promise.all([
      interestsApi.list(),
      section.hobby ? Promise.resolve([]) : Promise.all(section.categories.map((c) => contentApi.genres(c))),
    ])
      .then(([all, genreLists]) => {
        if (cancelled) return
        setEntries(all.filter((e) => section.categories.includes(e.category)))
        setGenreOptions([...new Set(genreLists.flat())].sort())
      })
      .catch((err) => toast(errorMessage(err), 'error'))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [section, toast])

  const saveProfile = async (patch) => {
    try {
      const updated = await profileApi.update(patch)
      onProfileChange(updated)
      setSavedFlash(true)
      setTimeout(() => setSavedFlash(false), 1500)
    } catch (err) {
      toast(errorMessage(err), 'error')
    }
  }

  const selectResult = async (result) => {
    const created = await interestsApi.select(result.content_id ? { content_id: result.content_id } : { key: result.key })
    setEntries((list) => [created, ...list])
    toast(`Added “${created.title}”`)
  }

  const addManual = async (form) => {
    const created = await interestsApi.add({ ...form, category: form.category || section.categories[0] })
    setEntries((list) => [created, ...list])
    setManual(null)
    toast(`Added “${created.title}”`)
  }

  const updateEntry = async (entry, form) => {
    const updated = await interestsApi.update(entry.id, {
      category: form.category || entry.category, title: form.title, rating: form.rating ?? null,
      genres: form.genres, tags: entry.tags, creator: form.creator || null, notes: entry.notes,
    })
    setEntries((list) => list.map((e) => (e.id === updated.id ? updated : e)))
    return updated
  }

  const rate = (entry, rating) => updateEntry(entry, { ...entry, rating }).catch((err) => toast(errorMessage(err), 'error'))

  const remove = async (entry) => {
    try {
      await interestsApi.remove(entry.id)
      setEntries((list) => list.filter((e) => e.id !== entry.id))
      toast(`Removed “${entry.title}”`)
    } catch (err) {
      toast(errorMessage(err), 'error')
    }
  }

  if (loading) {
    return <div className="flex items-center gap-2 py-8 text-slate-500"><Loader2 className="animate-spin" size={18} /> Loading…</div>
  }
  if (section.hobby) return <HobbyPicker entries={entries} setEntries={setEntries} />

  const selectedGenres = profile?.favorite_genres?.[section.genreKey] || []
  const toggleGenre = (g) => {
    const next = selectedGenres.includes(g) ? selectedGenres.filter((x) => x !== g) : [...selectedGenres, g]
    saveProfile({ favorite_genres: { [section.genreKey]: next } })
  }

  return (
    <div className="space-y-6">
      <div>
        <h3 className="mb-2 font-semibold text-slate-800">{section.titleLabel}</h3>
        <PosterSearch
          group={section.searchGroup}
          entries={entries}
          onAdd={selectResult}
          onManual={(text) => setManual({ title: text, category: section.categories[0], rating: null, genres: [], creator: '' })}
          placeholder={section.searchPlaceholder}
        />
        <div className="mt-4">
          <div className="mb-2 flex items-center justify-between text-sm">
            <span className="font-medium text-slate-600">Your picks ({entries.length})</span>
            <button type="button" className="text-brand-700 hover:underline"
              onClick={() => setManual({ title: '', category: section.categories[0], rating: null, genres: [], creator: '' })}>
              + Add manually
            </button>
          </div>
          <SelectedPosters entries={entries} onRemove={remove} onRate={rate} onEdit={setEditing}
            showType={section.categories.length > 1} emptyText={section.emptyText} />
        </div>
      </div>

      <div className="rounded-2xl bg-lavender-50/70 p-4 ring-1 ring-violet-100">
        <button type="button" onClick={() => setExtrasOpen(!extrasOpen)} aria-expanded={extrasOpen}
          className="flex w-full items-center justify-between text-left">
          <span>
            <span className="font-semibold text-slate-800">Favourite genres{section.creators ? ' & creators' : ''}</span>
            {selectedGenres.length > 0 && <span className="ml-2 text-xs text-slate-500">{selectedGenres.length} selected</span>}
          </span>
          <span className="flex items-center gap-2">
            {savedFlash && <span className="flex items-center gap-1 text-xs text-emerald-600"><Check size={14} /> Saved</span>}
            <ChevronDown size={18} className={`text-slate-500 transition ${extrasOpen ? 'rotate-180' : ''}`} />
          </span>
        </button>
        {extrasOpen && (
          <div className="mt-4 space-y-4">
            <div className="flex flex-wrap gap-2">
              {genreOptions.map((g) => {
                const on = selectedGenres.includes(g)
                return (
                  <button key={g} type="button" onClick={() => toggleGenre(g)} aria-pressed={on}
                    className={`rounded-full px-3 py-1.5 text-sm transition ${on ? 'bg-brand-600 text-white' : 'bg-white text-slate-600 ring-1 ring-violet-200 hover:bg-lavender-100'}`}>
                    {g}
                  </button>
                )
              })}
            </div>
            {(section.creators || section.listPref || section.prefs) && (
              <div className="grid gap-4 md:grid-cols-2">
                {section.creators && (
                  <div>
                    <span className="label">{section.creators.label}</span>
                    <TagInput value={profile?.favorite_creators?.[section.creators.key] || []} placeholder={section.creators.placeholder}
                      onChange={(list) => saveProfile({ favorite_creators: { [section.creators.key]: list } })} />
                  </div>
                )}
                {section.listPref && (
                  <div>
                    <span className="label">{section.listPref.label}</span>
                    <TagInput value={profile?.preferences?.[section.listPref.key] || []} placeholder={section.listPref.placeholder}
                      onChange={(list) => saveProfile({ preferences: { [section.listPref.key]: list } })} />
                  </div>
                )}
                {section.prefs?.map((pref) => (
                  <div key={pref.key}>
                    <label className="label" htmlFor={pref.key}>{pref.label}</label>
                    <select id={pref.key} className="input" value={profile?.preferences?.[pref.key] || ''}
                      onChange={(e) => saveProfile({ preferences: { [pref.key]: e.target.value || null } })}>
                      <option value="">No preference</option>
                      {pref.options.map((o) => <option key={o} value={o}>{o[0].toUpperCase() + o.slice(1)}</option>)}
                    </select>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <Modal open={Boolean(manual)} onClose={() => setManual(null)} title="Add manually">
        {manual && (
          <InterestForm section={section} initial={manual} onSubmit={addManual} onCancel={() => setManual(null)} submitLabel="Add to my interests" />
        )}
      </Modal>

      <Modal open={Boolean(editing)} onClose={() => setEditing(null)} title={`Edit “${editing?.title}”`}>
        {editing && (
          <InterestForm
            section={section}
            initial={{ title: editing.title, category: editing.category, rating: editing.rating, genres: editing.genres, creator: editing.creator || '' }}
            onSubmit={async (form) => {
              await updateEntry(editing, form)
              setEditing(null)
              toast('Changes saved')
            }}
            onCancel={() => setEditing(null)}
            submitLabel="Save changes"
          />
        )}
      </Modal>
    </div>
  )
}
