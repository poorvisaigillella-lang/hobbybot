import { useCallback, useEffect, useState } from 'react'
import { Check, Heart, ThumbsUp } from 'lucide-react'
import { favoritesApi, feedbackApi } from '../api'
import { errorMessage } from '../api/client'
import ContentCard from '../components/ContentCard'
import { EmptyState, ErrorBox, PageHeader, Spinner } from '../components/Feedback'
import ItemModal from '../components/ItemModal'
import { CATEGORIES, replaceItem } from '../utils/categories'

const VIEWS = [
  { key: 'favorites', label: 'Favorites', icon: Heart, empty: 'Tap the heart on any item to save it here.' },
  { key: 'liked', label: 'Liked', icon: ThumbsUp, empty: 'Items you give a thumbs-up appear here.' },
  { key: 'consumed', label: 'Watched / Read / Played', icon: Check, empty: 'Items you mark as watched, read, listened or played appear here.' },
]

/** Saved favourites plus your liked and already-consumed history. */
export default function Favorites() {
  const [view, setView] = useState('favorites')
  const [category, setCategory] = useState('')
  const [items, setItems] = useState(null)
  const [error, setError] = useState('')
  const [openId, setOpenId] = useState(null)

  const load = useCallback(() => {
    setItems(null)
    setError('')
    const request = view === 'favorites' ? favoritesApi.list() : feedbackApi.list(view)
    request.then(setItems).catch((e) => setError(errorMessage(e)))
  }, [view])

  useEffect(load, [load])

  // Keep the list in sync: e.g. un-favouriting removes the card from the Favorites view.
  const updateItem = (updated) =>
    setItems((list) => {
      const keep =
        (view === 'favorites' && updated.status.favorite) ||
        (view === 'liked' && updated.status.reaction === 'like') ||
        (view === 'consumed' && updated.status.consumed)
      return keep ? replaceItem(list, updated) : list.filter((i) => i.id !== updated.id)
    })

  const current = VIEWS.find((v) => v.key === view)
  const shown = (items || []).filter((i) => !category || i.category === category)

  return (
    <div>
      <PageHeader title="Favorites" subtitle="Everything you saved, liked and finished." />

      <div className="mb-4 flex flex-wrap gap-2" role="tablist">
        {VIEWS.map(({ key, label, icon: Icon }) => (
          <button key={key} role="tab" aria-selected={view === key} onClick={() => setView(key)}
            className={`flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition ${
              view === key ? 'bg-brand-600 text-white shadow-md shadow-violet-200' : 'bg-white text-slate-600 ring-1 ring-violet-100 hover:bg-lavender-100'}`}>
            <Icon size={16} /> {label}
          </button>
        ))}
      </div>

      <div className="mb-5 flex gap-2 overflow-x-auto pb-1 scrollbar-thin">
        {[['', 'All'], ...Object.entries(CATEGORIES).map(([k, c]) => [k, c.plural])].map(([key, label]) => (
          <button key={key || 'all'} onClick={() => setCategory(key)}
            className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-medium transition ${
              category === key ? 'bg-slate-800 text-white' : 'bg-white text-slate-600 ring-1 ring-violet-100 hover:bg-lavender-100'}`}>
            {label}
          </button>
        ))}
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {!items && !error && <Spinner />}
      {items && shown.length === 0 && (
        <EmptyState icon={current.icon} title={`No ${current.label.toLowerCase()} yet`} message={current.empty}
          action={{ to: '/explore', label: 'Explore content' }} />
      )}
      {items && shown.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {shown.map((item) => <ContentCard key={item.id} item={item} onUpdate={updateItem} onOpen={setOpenId} />)}
        </div>
      )}

      <ItemModal itemId={openId} onClose={() => { setOpenId(null); load() }} onItemChange={() => {}} />
    </div>
  )
}
