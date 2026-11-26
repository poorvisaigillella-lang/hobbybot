import { useEffect, useState } from 'react'
import { CalendarDays, Check, Globe2, Loader2, Plus, Star, Tv, User } from 'lucide-react'
import { libraryApi } from '../../api'
import { errorMessage } from '../../api/client'
import { useToast } from '../../context/ToastContext'
import Cover from '../Cover'
import ItemActions from '../ItemActions'
import Modal from '../Modal'

const SOURCE_NAMES = { cinemeta: 'Cinemeta (IMDb ratings)', tmdb: 'TMDB', tvmaze: 'TVMaze', openlibrary: 'Open Library' }

function largeImage(url) {
  if (!url) return url
  return url.replace(/-M\.jpg$/, '-L.jpg').replace('/poster/medium/', '/poster/large/')
}

function formatDate(text) {
  if (!text || text.length < 10) return null
  const d = new Date(`${text}T00:00:00`)
  return Number.isNaN(d.getTime()) ? null : d.toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })
}

function Fact({ icon: Icon, label, children }) {
  if (!children) return null
  return (
    <div className="flex items-start gap-2 text-sm">
      <Icon size={16} className="mt-0.5 shrink-0 text-brand-500" />
      <span className="text-slate-500">{label}:</span>
      <span className="font-medium text-slate-700">{children}</span>
    </div>
  )
}

export default function LibraryDetail({ item: initial, onClose, onChange }) {
  const toast = useToast()
  const [item, setItem] = useState(initial)
  const [loading, setLoading] = useState(true)
  const [adding, setAdding] = useState(false)
  const [added, setAdded] = useState(false)

  const initialId = initial?.id
  useEffect(() => {
    setItem(initial)
    setAdded(false)
    if (!initialId) return undefined
    let cancelled = false
    setLoading(true)
    libraryApi
      .item(initialId)
      .then((full) => !cancelled && setItem(full))
      .catch(() => {})
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [initialId]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!item) return null
  // Same like / dislike / favourite / watched / rating controls as every other card
  const actionItem = { id: item.content_id || -item.id, library_id: item.id, title: item.title, category: item.kind, status: item.status || {} }
  const onAction = (updated) => {
    const next = { ...item, content_id: updated.id > 0 ? updated.id : item.content_id, status: updated.status }
    setItem(next)
    onChange?.(next)
  }
  const kindLabel = item.kind === 'book' ? 'Book' : item.kind === 'series' ? 'Web series' : 'Movie'

  const add = async () => {
    setAdding(true)
    try {
      await libraryApi.add(item.id)
      setAdded(true)
      toast(`Added “${item.title}” to your interests — recommendations will use it.`)
    } catch (e) {
      if (e?.response?.status === 409) setAdded(true)
      toast(errorMessage(e), e?.response?.status === 409 ? 'success' : 'error')
    } finally {
      setAdding(false)
    }
  }

  return (
    <Modal open onClose={onClose} title={kindLabel} wide>
      <div className="flex flex-col gap-5 sm:flex-row">
        <Cover
          item={{ title: item.title, category: item.kind, image_url: largeImage(item.image_url), fallback_image: item.image_url }}
          cache={false}
          fit="smart"
          className="mx-auto aspect-[2/3] w-48 shrink-0 rounded-2xl shadow-lg sm:mx-0 sm:w-56"
        />
        <div className="min-w-0 flex-1">
          <h2 className="text-2xl font-bold leading-tight text-slate-800">{item.title}</h2>
          {item.extra?.original_title && item.extra.original_title !== item.title && (
            <p className="text-sm text-slate-500">{item.extra.original_title}</p>
          )}
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {item.rating != null ? (
              <span className="inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2 py-1 text-sm font-semibold text-amber-700 ring-1 ring-amber-200">
                <Star size={14} className="fill-amber-400 text-amber-400" /> {item.rating.toFixed(1)} / {item.rating_scale}
                {item.vote_count ? <span className="font-normal text-amber-600/80">({item.vote_count.toLocaleString()} ratings)</span> : null}
              </span>
            ) : (
              <span className="rounded-lg bg-slate-100 px-2 py-1 text-xs text-slate-500">Not rated yet</span>
            )}
            {(item.genres || []).map((g) => (
              <span key={g} className="chip bg-lavender-100 text-brand-700">{g}</span>
            ))}
          </div>

          <div className="mt-4 space-y-1.5">
            <Fact icon={CalendarDays} label={item.kind === 'book' ? 'First published' : item.kind === 'series' ? 'First aired' : 'Released'}>
              {formatDate(item.release_date) || item.year}
            </Fact>
            <Fact icon={User} label={item.kind === 'book' ? 'Author' : 'Director'}>{item.author}</Fact>
            <Fact icon={Globe2} label={item.kind === 'book' ? 'Language' : 'Original language'}>{item.language}</Fact>
            <Fact icon={Globe2} label="Country">{item.country}</Fact>
            <Fact icon={Tv} label="Network / platform">{item.platform}</Fact>
          </div>

          <div className="mt-4">
            {loading && !item.description ? (
              <p className="flex items-center gap-2 text-sm text-slate-400"><Loader2 size={14} className="animate-spin" /> Loading description…</p>
            ) : (
              <p className="whitespace-pre-line text-sm leading-relaxed text-slate-600">
                {item.description || 'No description is available for this title.'}
              </p>
            )}
          </div>

          <div className="mt-5 rounded-2xl bg-lavender-50 p-3">
            <ItemActions item={actionItem} onUpdate={onAction} large />
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button onClick={add} disabled={adding || added} className="btn-primary">
              {adding ? <Loader2 size={16} className="animate-spin" /> : added ? <Check size={16} /> : <Plus size={16} />}
              {added ? 'In your interests' : 'Add to my interests'}
            </button>
            <span className="text-xs text-slate-400">Data: {SOURCE_NAMES[item.source] || item.source}</span>
          </div>
        </div>
      </div>
    </Modal>
  )
}
