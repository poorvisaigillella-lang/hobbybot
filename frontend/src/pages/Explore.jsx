import { useEffect, useState } from 'react'
import { Loader2, Search, SearchX, X } from 'lucide-react'
import { contentApi } from '../api'
import { errorMessage } from '../api/client'
import ContentCard from '../components/ContentCard'
import { EmptyState, ErrorBox, PageHeader, Spinner } from '../components/Feedback'
import ItemModal from '../components/ItemModal'
import LibraryDetail from '../components/library/LibraryDetail'
import { CATEGORIES, replaceItem } from '../utils/categories'

const PAGE = 24

export default function Explore() {
  const [query, setQuery] = useState('')
  const [debounced, setDebounced] = useState('')
  const [category, setCategory] = useState('')
  const [genre, setGenre] = useState('')
  const [genres, setGenres] = useState([])
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [openId, setOpenId] = useState(null)
  const [libraryOpen, setLibraryOpen] = useState(null)
  const [reload, setReload] = useState(0)

  // Wait until the user stops typing before searching.
  useEffect(() => {
    const t = setTimeout(() => setDebounced(query.trim()), 300)
    return () => clearTimeout(t)
  }, [query])

  useEffect(() => {
    contentApi.genres(category || undefined).then(setGenres).catch(() => setGenres([]))
    setGenre('')
  }, [category])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError('')
    contentApi
      .list({ q: debounced || undefined, category: category || undefined, genre: genre || undefined, limit: PAGE, offset: 0 })
      .then((page) => {
        if (cancelled) return
        setItems(page.items)
        setTotal(page.total)
      })
      .catch((e) => !cancelled && setError(errorMessage(e)))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [debounced, category, genre, reload])

  const loadMore = async () => {
    setLoadingMore(true)
    try {
      const page = await contentApi.list({ q: debounced || undefined, category: category || undefined, genre: genre || undefined, limit: PAGE, offset: items.length })
      setItems((list) => [...list, ...page.items])
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setLoadingMore(false)
    }
  }

  const updateItem = (updated) => setItems((list) => replaceItem(list, updated))
  // Library titles open the Library details (they may not have catalog details or similar items yet)
  const openItem = (item) => (item.library_id ? setLibraryOpen(item) : setOpenId(item.id))
  const clearFilters = () => {
    setQuery('')
    setCategory('')
    setGenre('')
  }

  return (
    <div>
      <PageHeader title="Explore" subtitle="Search and browse every movie, series, book, song, anime, game and hobby." />

      <div className="card mb-5 space-y-4 p-4">
        <div className="relative">
          <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
          <input className="input pl-10 pr-10" placeholder="Search everything, including the whole Library (e.g. space, detective, Squid Game)…"
            value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search" />
          {query && (
            <button onClick={() => setQuery('')} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600" aria-label="Clear search">
              <X size={18} />
            </button>
          )}
        </div>
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <div className="flex flex-1 gap-2 overflow-x-auto pb-1 scrollbar-thin" role="tablist" aria-label="Category">
            {[['', 'All', null], ...Object.entries(CATEGORIES).map(([k, c]) => [k, c.plural, c.icon])].map(([key, label, Icon]) => (
              <button key={key || 'all'} role="tab" aria-selected={category === key} onClick={() => setCategory(key)}
                className={`flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-medium transition ${
                  category === key ? 'bg-brand-600 text-white' : 'bg-lavender-50 text-slate-600 hover:bg-lavender-100'}`}>
                {Icon && <Icon size={15} />} {label}
              </button>
            ))}
          </div>
          <select className="input md:w-52" value={genre} onChange={(e) => setGenre(e.target.value)} aria-label="Filter by genre">
            <option value="">All genres</option>
            {genres.map((g) => <option key={g} value={g}>{g}</option>)}
          </select>
        </div>
      </div>

      {!loading && !error && (
        <p className="mb-3 text-sm text-slate-500">{total} result{total === 1 ? '' : 's'}</p>
      )}
      {error && <ErrorBox message={error} onRetry={() => setReload((n) => n + 1)} />}
      {loading && <Spinner />}
      {!loading && !error && items.length === 0 && (
        <EmptyState icon={SearchX} title="No matches" message="Try a different search word, category or genre."
          action={{ onClick: clearFilters, label: 'Clear filters' }} />
      )}
      {!loading && items.length > 0 && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {items.map((item) => <ContentCard key={item.library_id ? `lib-${item.library_id}` : item.id} item={item} onUpdate={updateItem} onOpen={() => openItem(item)} />)}
          </div>
          {items.length < total && (
            <div className="mt-6 text-center">
              <button onClick={loadMore} className="btn-soft" disabled={loadingMore}>
                {loadingMore && <Loader2 size={16} className="animate-spin" />} Load more
              </button>
            </div>
          )}
        </>
      )}

      <ItemModal itemId={openId} onClose={() => setOpenId(null)} onItemChange={updateItem} />
      {libraryOpen && (
        <LibraryDetail
          item={{ id: libraryOpen.library_id, kind: libraryOpen.category, title: libraryOpen.title, genres: [],
            year: libraryOpen.year, image_url: libraryOpen.image_url, rating: libraryOpen.extra?.rating ?? null,
            rating_scale: libraryOpen.extra?.rating_scale || 10, description: libraryOpen.description,
            content_id: libraryOpen.id > 0 ? libraryOpen.id : null, status: libraryOpen.status }}
          onClose={() => setLibraryOpen(null)}
          onChange={(lib) => updateItem({ ...libraryOpen, id: lib.content_id || libraryOpen.id, status: lib.status })}
        />
      )}
    </div>
  )
}
