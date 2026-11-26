import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ArrowDownUp, BookOpen, Film, Loader2, RefreshCw, Search, SearchX, SlidersHorizontal, Tv, WifiOff, X } from 'lucide-react'
import { libraryApi } from '../api'
import { errorMessage } from '../api/client'
import { EmptyState, ErrorBox, PageHeader } from '../components/Feedback'
import LibraryCard, { LibraryCardSkeleton } from '../components/library/LibraryCard'
import LibraryDetail from '../components/library/LibraryDetail'
import LibraryFilters, { RATING_OPTIONS } from '../components/library/LibraryFilters'

const PAGE_SIZE = 24
const KINDS = [
  { key: 'movie', label: 'Movies', noun: 'movies', one: 'movie', icon: Film, search: 'Search movies, e.g. Dangal, Parasite, Oppenheimer…' },
  { key: 'series', label: 'Web Series', noun: 'series', one: 'series', icon: Tv, search: 'Search series, e.g. Squid Game, Panchayat, Dark…' },
  { key: 'book', label: 'Books', noun: 'books', one: 'book', icon: BookOpen, search: 'Search books or authors, e.g. The White Tiger, Atomic Habits…' },
]

function readFilters(params) {
  return {
    q: params.get('q') || '',
    yf: params.get('yf') || '',
    yt: params.get('yt') || '',
    genre: params.getAll('genre'),
    lang: params.get('lang') || '',
    rating: params.get('rating') || '',
    platform: params.get('platform') || '',
    author: params.get('author') || '',
    sort: params.get('sort') || 'popular',
  }
}

function SyncNotice({ sync, noun }) {
  if (!sync || sync.status !== 'running') return null
  return (
    <div className="mb-4 flex items-start gap-2 rounded-2xl bg-sky-50 px-4 py-3 text-sm text-sky-800 ring-1 ring-sky-100">
      <RefreshCw size={16} className="mt-0.5 shrink-0 animate-spin" />
      <span>
        HobbyBot is still downloading the {noun} library from the internet ({sync.count.toLocaleString()} {noun} so far — now loading {sync.message}).
        New titles appear automatically. Searching also looks online.
      </span>
    </div>
  )
}

export default function Library() {
  const [params, setParams] = useSearchParams()
  const kind = KINDS.some((k) => k.key === params.get('kind')) ? params.get('kind') : 'movie'
  const kindInfo = KINDS.find((k) => k.key === kind)
  const filters = useMemo(() => readFilters(params), [params])
  const savedFilters = useRef({}) // each tab remembers its own filters

  const [query, setQuery] = useState(filters.q)
  const [facets, setFacets] = useState(null)
  const [items, setItems] = useState([])
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [pages, setPages] = useState(1)
  const [sync, setSync] = useState(null)
  const [onlineOk, setOnlineOk] = useState(true)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [open, setOpen] = useState(null)
  const [showFilters, setShowFilters] = useState(false)
  const [reload, setReload] = useState(0)
  const sentinel = useRef(null)
  const requestId = useRef(0)

  // ----- URL <-> filters
  const update = useCallback((changes) => {
    setParams((current) => {
      const next = new URLSearchParams(current)
      Object.entries(changes).forEach(([key, value]) => {
        next.delete(key)
        if (Array.isArray(value)) value.forEach((v) => next.append(key, v))
        else if (value !== '' && value != null && !(key === 'sort' && value === 'popular')) next.set(key, value)
      })
      return next
    }, { replace: true })
  }, [setParams])
  const setFilter = useCallback((key, value) => update({ [key]: value }), [update])

  const switchKind = (next) => {
    if (next === kind) return
    const current = new URLSearchParams(params)
    current.delete('kind')
    savedFilters.current[kind] = current.toString()
    const restored = new URLSearchParams(savedFilters.current[next] || '')
    restored.set('kind', next)
    setParams(restored, { replace: true })
  }

  const clearAll = () => {
    setQuery('')
    const next = new URLSearchParams()
    next.set('kind', kind)
    if (filters.sort !== 'popular') next.set('sort', filters.sort) // clearing filters keeps the chosen sort
    setParams(next, { replace: true })
  }

  // Search box: debounce typing, keep in sync when filters are cleared or tabs change
  useEffect(() => setQuery(filters.q), [filters.q, kind])
  useEffect(() => {
    if (query.trim() === filters.q) return undefined
    const t = setTimeout(() => setFilter('q', query.trim()), 350)
    return () => clearTimeout(t)
  }, [query]) // eslint-disable-line react-hooks/exhaustive-deps

  // ----- data
  const apiParams = useCallback((pageNumber) => ({
    q: filters.q || undefined,
    year_from: filters.yf || undefined,
    year_to: filters.yt || undefined,
    genre: filters.genre.length ? filters.genre : undefined,
    language: filters.lang || undefined,
    min_rating: filters.rating || undefined,
    platform: kind === 'series' ? filters.platform || undefined : undefined,
    author: kind === 'book' ? filters.author || undefined : undefined,
    sort: filters.sort,
    page: pageNumber,
    page_size: PAGE_SIZE,
  }), [filters, kind])

  useEffect(() => {
    let cancelled = false
    setFacets(null)
    const loadFacets = () => libraryApi.facets(kind).then((f) => !cancelled && setFacets(f)).catch(() => {})
    loadFacets()
    // While the library is still being filled, refresh the filter options now and then
    const timer = setInterval(() => sync?.status === 'running' && loadFacets(), 30000)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [kind, sync?.status])

  useEffect(() => {
    const controller = new AbortController()
    const id = ++requestId.current
    setLoading(true)
    setError('')
    libraryApi
      .browse(kind, apiParams(1), controller.signal)
      .then((data) => {
        if (id !== requestId.current) return
        setItems(data.items)
        setTotal(data.total)
        setPages(data.pages)
        setPage(1)
        setSync(data.sync)
        setOnlineOk(data.online_ok)
      })
      .catch((e) => {
        if (controller.signal.aborted || id !== requestId.current) return
        setError(errorMessage(e))
      })
      .finally(() => id === requestId.current && setLoading(false))
    return () => controller.abort()
  }, [kind, apiParams, reload])

  const loadMore = useCallback(async () => {
    if (loading || loadingMore || page >= pages) return
    const id = requestId.current
    setLoadingMore(true)
    try {
      const data = await libraryApi.browse(kind, apiParams(page + 1))
      if (id !== requestId.current) return // filters changed meanwhile
      setItems((list) => {
        const seen = new Set(list.map((i) => i.id))
        return [...list, ...data.items.filter((i) => !seen.has(i.id))]
      })
      setPage(data.page)
      setPages(data.pages)
      setTotal(data.total)
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setLoadingMore(false)
    }
  }, [loading, loadingMore, page, pages, kind, apiParams])

  // Infinite scroll: load the next page when the bottom of the grid comes into view
  useEffect(() => {
    const node = sentinel.current
    if (!node) return undefined
    const observer = new IntersectionObserver((entries) => entries[0].isIntersecting && loadMore(), { rootMargin: '600px' })
    observer.observe(node)
    return () => observer.disconnect()
  }, [loadMore])

  const updateItem = (updated) => setItems((list) => list.map((i) => (i.id === updated.id ? updated : i)))

  // ----- active filter chips
  const ratingLabel = (value) => {
    const scale = kind === 'book' ? 5 : 10
    return RATING_OPTIONS[scale].find((o) => o.value === value)?.label || `${value}+`
  }
  const chips = [
    filters.q && { label: `“${filters.q}”`, clear: () => { setQuery(''); setFilter('q', '') } },
    (filters.yf || filters.yt) && { label: `${filters.yf || '2000'}–${filters.yt || new Date().getFullYear()}`, clear: () => update({ yf: '', yt: '' }) },
    ...filters.genre.map((g) => ({ label: g, clear: () => setFilter('genre', filters.genre.filter((x) => x !== g)) })),
    filters.lang && { label: filters.lang, clear: () => setFilter('lang', '') },
    filters.rating && { label: ratingLabel(filters.rating), clear: () => setFilter('rating', '') },
    kind === 'series' && filters.platform && { label: filters.platform, clear: () => setFilter('platform', '') },
    kind === 'book' && filters.author && { label: `Author: ${filters.author}`, clear: () => setFilter('author', '') },
  ].filter(Boolean)
  const activeCount = chips.length

  const filterPanel = (
    <LibraryFilters kind={kind} facets={facets} filters={filters} setFilter={setFilter} setFilters={update} />
  )

  return (
    <div>
      <PageHeader title="Library" subtitle="Movies, web series and books from 2000 to today — filter, sort and add them to your interests." />

      <div className="mb-4 grid grid-cols-3 gap-1 rounded-2xl bg-white p-1 ring-1 ring-violet-100" role="tablist">
        {KINDS.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            role="tab"
            aria-selected={kind === key}
            onClick={() => switchKind(key)}
            className={`flex items-center justify-center gap-1.5 whitespace-nowrap rounded-xl px-2 py-2.5 text-[13px] font-medium transition sm:gap-2 sm:px-4 sm:text-sm ${kind === key ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-600 hover:bg-lavender-100'}`}
          >
            <Icon size={17} className="hidden min-[400px]:block" /> {label}
          </button>
        ))}
      </div>

      <SyncNotice sync={sync} noun={kindInfo.noun} />

      <div className="flex gap-5">
        <aside className="hidden w-72 shrink-0 lg:block">
          <div className="card sticky top-20 max-h-[calc(100vh-6rem)] overflow-y-auto p-4 scrollbar-thin">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 font-semibold text-slate-800"><SlidersHorizontal size={16} /> Filters</h2>
              {activeCount > 0 && <button onClick={clearAll} className="text-xs font-medium text-brand-700 hover:underline">Clear all</button>}
            </div>
            {filterPanel}
          </div>
        </aside>

        <div className="min-w-0 flex-1">
          <div className="card mb-3 flex flex-col gap-3 p-3 sm:flex-row sm:items-center">
            <div className="relative flex-1">
              <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={kindInfo.search}
                className="input !pl-10 !pr-9"
                aria-label={`Search ${kindInfo.noun}`}
              />
              {query && (
                <button onClick={() => setQuery('')} className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 hover:bg-lavender-100" aria-label="Clear search">
                  <X size={16} />
                </button>
              )}
            </div>
            <div className="flex gap-2">
              <button onClick={() => setShowFilters(true)} className="btn-soft flex-1 lg:hidden">
                <SlidersHorizontal size={16} /> Filters{activeCount ? ` (${activeCount})` : ''}
              </button>
              <label className="relative flex flex-1 items-center sm:flex-none">
                <ArrowDownUp size={15} className="pointer-events-none absolute left-3 text-slate-400" />
                <span className="sr-only">Sort by</span>
                <select value={filters.sort} onChange={(e) => setFilter('sort', e.target.value)} className="input !pl-9 sm:w-60" aria-label="Sort by">
                  {(facets?.sorts || [{ value: 'popular', label: 'Most popular' }]).map((s) => (
                    <option key={s.value} value={s.value}>{s.label}</option>
                  ))}
                </select>
              </label>
            </div>
          </div>

          <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
            <span className="font-medium text-slate-700" aria-live="polite">
              {loading ? 'Searching…' : `${total.toLocaleString()} ${total === 1 ? kindInfo.one : kindInfo.noun} found`}
            </span>
            {chips.map((chip) => (
              <span key={chip.label} className="chip bg-lavender-100 text-brand-700">
                {chip.label}
                <button onClick={chip.clear} className="rounded-full p-0.5 hover:bg-lavender-200" aria-label={`Remove filter ${chip.label}`}>
                  <X size={12} />
                </button>
              </span>
            ))}
            {activeCount > 0 && (
              <button onClick={clearAll} className="text-xs font-medium text-rose-600 hover:underline">Clear all filters</button>
            )}
          </div>

          {!onlineOk && filters.q && (
            <p className="mb-3 flex items-center gap-2 text-xs text-amber-700"><WifiOff size={14} /> Online search is unavailable right now, so only titles already in the library are shown.</p>
          )}

          {error && <ErrorBox message={error} onRetry={() => setReload((r) => r + 1)} />}

          {loading ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6">
              {Array.from({ length: 12 }, (_, i) => <LibraryCardSkeleton key={i} />)}
            </div>
          ) : items.length === 0 && !error ? (
            <EmptyState
              icon={SearchX}
              title={`No ${kindInfo.noun} match`}
              message={activeCount ? 'Try removing a filter or widening the year range.' : sync?.status === 'running' ? 'The library is still loading — try again in a minute.' : 'Nothing here yet.'}
              action={activeCount ? <button onClick={clearAll} className="btn-primary">Clear all filters</button> : null}
            />
          ) : (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6">
                {items.map((item) => <LibraryCard key={item.id} item={item} onOpen={setOpen} onChange={updateItem} />)}
                {loadingMore && Array.from({ length: 6 }, (_, i) => <LibraryCardSkeleton key={`more-${i}`} />)}
              </div>
              <div ref={sentinel} className="h-px" />
              <div className="mt-5 flex flex-col items-center gap-2 text-sm text-slate-500">
                <span>Showing {items.length.toLocaleString()} of {total.toLocaleString()}</span>
                {page < pages && (
                  <button onClick={loadMore} disabled={loadingMore} className="btn-soft">
                    {loadingMore && <Loader2 size={16} className="animate-spin" />} Load more
                  </button>
                )}
              </div>
            </>
          )}
        </div>
      </div>

      {showFilters && (
        <div className="fixed inset-0 z-50 flex items-end bg-slate-900/40 backdrop-blur-sm lg:hidden" onClick={() => setShowFilters(false)}>
          <div className="fade-up max-h-[85vh] w-full overflow-y-auto rounded-t-3xl bg-white p-5 scrollbar-thin" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Filters">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="flex items-center gap-2 font-semibold text-slate-800"><SlidersHorizontal size={16} /> Filters</h2>
              <button onClick={() => setShowFilters(false)} className="rounded-lg p-1.5 text-slate-500 hover:bg-lavender-100" aria-label="Close filters"><X size={20} /></button>
            </div>
            {filterPanel}
            <div className="sticky bottom-0 mt-5 flex gap-2 bg-white pt-3">
              <button onClick={clearAll} className="btn-ghost flex-1">Clear all</button>
              <button onClick={() => setShowFilters(false)} className="btn-primary flex-1">
                Show {loading ? '…' : total.toLocaleString()} {kindInfo.noun}
              </button>
            </div>
          </div>
        </div>
      )}

      {open && <LibraryDetail item={open} onClose={() => setOpen(null)} onChange={updateItem} />}
    </div>
  )
}

