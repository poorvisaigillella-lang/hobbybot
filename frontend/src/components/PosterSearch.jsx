import { useEffect, useId, useRef, useState } from 'react'
import { Check, Loader2, Plus, Search, SearchX, WifiOff, X } from 'lucide-react'
import { searchApi } from '../api'
import { errorMessage } from '../api/client'
import { categoryInfo } from '../utils/categories'
import Cover from './Cover'

const GROUP_OF = { movie: 'watch', series: 'watch', book: 'book', music: 'music', anime: 'anime', game: 'game', hobby: 'hobby' }

export function normalizeTitle(title = '') {
  return title.toLowerCase().replace(/[^\w\s]/g, ' ').split(/\s+/).filter(Boolean).join(' ')
}

/** True when a search result is already in the user's list (same catalog item, or same title in the same group). */
export function isAlreadyAdded(result, entries) {
  return entries.some(
    (e) =>
      (result.content_id && e.content_id === result.content_id) ||
      (GROUP_OF[e.category] === GROUP_OF[result.category] && normalizeTitle(e.title) === normalizeTitle(result.title)),
  )
}

function useDebounced(value, delay) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(t)
  }, [value, delay])
  return debounced
}

/**
 * Search-as-you-type box with posters. Results come from HobbyBot's catalog plus a public API
 * (Wikipedia/TMDB, Open Library, iTunes, Kitsu or Steam, depending on the category).
 */
export default function PosterSearch({ group, entries, onAdd, onManual, placeholder }) {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [state, setState] = useState({ status: 'idle', results: [], message: '', provider: '' })
  const [active, setActive] = useState(0)
  const [adding, setAdding] = useState(null)
  const [addError, setAddError] = useState('')
  const debounced = useDebounced(query.trim(), 300)
  const boxRef = useRef(null)
  const listId = useId()

  // Search whenever the (debounced) text changes; cancel the previous request if still running.
  useEffect(() => {
    if (debounced.length < 2) {
      setState({ status: 'idle', results: [], message: '', provider: '' })
      return
    }
    const controller = new AbortController()
    setState((s) => ({ ...s, status: 'loading' }))
    // 1) HobbyBot catalog matches come back instantly; 2) online results (slower) replace them when ready.
    searchApi
      .search(group, debounced, controller.signal, false)
      .then((data) => {
        if (data.results.length) {
          setState((s) => (s.status === 'loading' ? { ...s, results: data.results } : s))
          setActive(0)
        }
      })
      .catch(() => {})
    searchApi
      .search(group, debounced, controller.signal)
      .then((data) => {
        setState({ status: data.results.length ? 'done' : 'empty', results: data.results, message: data.message || '', provider: data.provider })
        setActive(0)
      })
      .catch((error) => {
        if (controller.signal.aborted || error.code === 'ERR_CANCELED') return
        setState({ status: 'error', results: [], message: errorMessage(error), provider: '' })
      })
    return () => controller.abort()
  }, [debounced, group])

  // Close when clicking outside
  useEffect(() => {
    const onDown = (e) => boxRef.current && !boxRef.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [])

  const choose = async (result) => {
    if (!result || isAlreadyAdded(result, entries) || adding) return
    setAdding(result.key)
    setAddError('')
    try {
      await onAdd(result)
    } catch (error) {
      setAddError(errorMessage(error))
    } finally {
      setAdding(null)
    }
  }

  const onKeyDown = (e) => {
    if (!open && ['ArrowDown', 'ArrowUp'].includes(e.key)) setOpen(true)
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActive((i) => Math.min(i + 1, state.results.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      choose(state.results[active])
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  const showPanel = open && query.trim().length >= 2
  const typing = query.trim() !== debounced || state.status === 'loading'

  return (
    <div ref={boxRef} className="relative">
      <div className="relative">
        <Search size={18} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
        <input
          className="input py-3 pl-10 pr-10 text-base"
          value={query}
          placeholder={placeholder}
          onChange={(e) => {
            setQuery(e.target.value)
            setOpen(true)
            setAddError('')
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={onKeyDown}
          role="combobox"
          aria-expanded={showPanel}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-label={placeholder}
        />
        {typing && query.trim().length >= 2 ? (
          <Loader2 size={18} className="absolute right-3.5 top-1/2 -translate-y-1/2 animate-spin text-brand-500" aria-label="Searching" />
        ) : query ? (
          <button type="button" onClick={() => { setQuery(''); setOpen(false) }} aria-label="Clear search"
            className="absolute right-3 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 hover:text-slate-600">
            <X size={16} />
          </button>
        ) : null}
      </div>
      {query.trim().length === 1 && <p className="mt-1.5 text-xs text-slate-400">Keep typing… suggestions appear after 2 letters.</p>}
      {addError && <p className="mt-2 text-sm text-rose-600" role="alert">{addError}</p>}

      {showPanel && (
        <div className="fade-up absolute left-0 right-0 top-full z-30 mt-2 overflow-hidden rounded-2xl bg-white shadow-2xl shadow-violet-200 ring-1 ring-violet-100">
          {state.status === 'loading' && state.results.length === 0 && (
            <ul className="divide-y divide-violet-50" aria-hidden="true">
              {[0, 1, 2].map((i) => (
                <li key={i} className="flex gap-3 p-3">
                  <div className="h-16 w-12 animate-pulse rounded-lg bg-lavender-100" />
                  <div className="flex-1 space-y-2 py-1">
                    <div className="h-3 w-1/2 animate-pulse rounded bg-lavender-100" />
                    <div className="h-3 w-3/4 animate-pulse rounded bg-lavender-50" />
                  </div>
                </li>
              ))}
            </ul>
          )}
          {state.status === 'error' && (
            <p className="flex items-center gap-2 p-4 text-sm text-rose-600"><WifiOff size={16} /> {state.message}</p>
          )}
          {state.status === 'empty' && (
            <p className="flex items-center gap-2 p-4 text-sm text-slate-500"><SearchX size={16} /> No matches for “{debounced}”.</p>
          )}
          {state.results.length > 0 && (
            <ul id={listId} role="listbox" className="max-h-[22rem] overflow-y-auto scrollbar-thin">
              {state.results.map((r, i) => {
                const added = isAlreadyAdded(r, entries)
                const info = categoryInfo(r.category)
                return (
                  <li key={r.key} role="option" aria-selected={i === active} aria-disabled={added}>
                    <button
                      type="button"
                      onMouseEnter={() => setActive(i)}
                      onClick={() => choose(r)}
                      disabled={added}
                      className={`flex w-full items-center gap-3 p-3 text-left transition ${i === active && !added ? 'bg-lavender-50' : ''} ${added ? 'cursor-default opacity-60' : 'hover:bg-lavender-50'}`}
                    >
                      <Cover item={r} size="sm" className="h-16 w-12 shrink-0 rounded-lg shadow-sm" />
                      <span className="min-w-0 flex-1">
                        <span className="flex items-baseline gap-2">
                          <span className="truncate font-semibold text-slate-800">{r.title}</span>
                          {r.year && <span className="shrink-0 text-xs text-slate-400">{r.year}</span>}
                        </span>
                        <span className="flex items-center gap-1.5 truncate text-xs text-slate-500">
                          {group === 'watch' && <span className={`chip px-1.5 py-0 ${info.chip}`}>{info.label}</span>}
                          <span className="truncate">{r.subtitle || r.genres.slice(0, 3).join(', ')}</span>
                        </span>
                        {r.description && <span className="mt-0.5 line-clamp-1 text-xs text-slate-400 sm:line-clamp-2">{r.description}</span>}
                      </span>
                      <span className="shrink-0">
                        {added ? (
                          <span className="chip bg-emerald-50 text-emerald-700"><Check size={12} /> Added</span>
                        ) : adding === r.key ? (
                          <Loader2 size={18} className="animate-spin text-brand-500" />
                        ) : (
                          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-600 text-white"><Plus size={16} /></span>
                        )}
                      </span>
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-violet-50 bg-lavender-50/60 px-3 py-2 text-xs text-slate-500">
            <span className="flex items-center gap-1.5">
              {state.status === 'loading' && <Loader2 size={12} className="animate-spin" />}
              {state.status === 'loading' ? 'Searching online…' : state.message || (state.provider ? `Results from HobbyBot + ${state.provider}` : '')}
            </span>
            {onManual && state.status !== 'loading' && (
              <button type="button" className="font-medium text-brand-700 hover:underline" onClick={() => { onManual(query.trim()); setOpen(false) }}>
                Can’t find it? Add “{query.trim()}” manually
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
