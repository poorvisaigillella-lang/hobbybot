import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ChevronDown, Compass, RefreshCw, Shuffle, Sparkles } from 'lucide-react'
import { recommendationsApi } from '../api'
import { errorMessage } from '../api/client'
import ContentCard from '../components/ContentCard'
import { EmptyState, ErrorBox, PageHeader, Spinner } from '../components/Feedback'
import ItemModal from '../components/ItemModal'
import RefreshBanner from '../components/RefreshBanner'
import useFeedbackChanged from '../hooks/useFeedbackChanged'
import { CATEGORIES, replaceItem } from '../utils/categories'

const TABS = [
  { key: 'all', label: 'For You', icon: Sparkles },
  ...Object.entries(CATEGORIES).map(([key, c]) => ({ key, label: c.plural, icon: c.icon })),
  { key: 'cross', label: 'Cross-Category', icon: Shuffle },
  { key: 'discover', label: 'Discover', icon: Compass },
]

function fetchTab(tab) {
  if (tab === 'cross') return recommendationsApi.cross(16)
  if (tab === 'discover') return recommendationsApi.discover(12)
  return recommendationsApi.list(tab === 'all' ? undefined : tab, 16)
}

function HowItWorks() {
  const [open, setOpen] = useState(false)
  return (
    <div className="card mb-5 p-4">
      <button onClick={() => setOpen(!open)} className="flex w-full items-center justify-between text-left text-sm font-semibold text-slate-700" aria-expanded={open}>
        How does HobbyBot score recommendations?
        <ChevronDown size={18} className={`transition ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && (
        <div className="mt-3 space-y-2 text-sm text-slate-600">
          <p>Every item is turned into a <b>TF-IDF vector</b> of its genres, tags, creator and description. Your interests, likes, ratings and favourites are combined into one <b>taste vector</b>.</p>
          <p className="rounded-xl bg-lavender-50 p-3 font-mono text-xs text-brand-700">
            score = 0.60 × content similarity + 0.25 × genre match + 0.15 × similarity to things you liked
          </p>
          <ul className="list-disc space-y-1 pl-5">
            <li><b>Content similarity</b>: cosine similarity between your taste vector and the item.</li>
            <li><b>Genre match</b>: how strongly you like the item’s genres and themes.</li>
            <li><b>Liked similarity</b>: closeness to the single most similar thing you liked, minus closeness to things you disliked.</li>
          </ul>
          <p>Things you already watched/read, disliked or saved are never recommended. Hover a card’s score to see its breakdown.</p>
        </div>
      )}
    </div>
  )
}

export default function Recommendations() {
  const [params, setParams] = useSearchParams()
  const tab = TABS.some((t) => t.key === params.get('tab')) ? params.get('tab') : 'all'
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [openId, setOpenId] = useState(null)
  const [changed, resetChanged] = useFeedbackChanged()

  const load = useCallback(() => {
    setData(null)
    setError('')
    resetChanged()
    fetchTab(tab).then(setData).catch((e) => setError(errorMessage(e)))
  }, [tab, resetChanged])

  useEffect(load, [load])

  const updateItem = (updated) => setData((d) => ({ ...d, items: replaceItem(d.items, updated) }))

  return (
    <div>
      <PageHeader title="Recommendations" subtitle="Personalised picks with the reason behind each one.">
        <button onClick={load} className="btn-soft"><RefreshCw size={16} /> Refresh</button>
      </PageHeader>

      <div className="mb-5 flex gap-2 overflow-x-auto pb-1 scrollbar-thin" role="tablist">
        {TABS.map(({ key, label, icon: Icon }) => (
          <button key={key} role="tab" aria-selected={tab === key} onClick={() => setParams(key === 'all' ? {} : { tab: key })}
            className={`flex shrink-0 items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition ${
              tab === key ? 'bg-brand-600 text-white shadow-md shadow-violet-200' : 'bg-white text-slate-600 ring-1 ring-violet-100 hover:bg-lavender-100'}`}>
            <Icon size={16} /> {label}
          </button>
        ))}
      </div>

      <HowItWorks />
      <RefreshBanner show={changed} onRefresh={load} />

      {error && <ErrorBox message={error} onRetry={load} />}
      {!data && !error && <Spinner label="Finding great picks…" />}
      {data && !data.personalized && (
        <EmptyState icon={Sparkles} title="No recommendations yet" message={data.message} action={{ to: '/interests', label: 'Add my interests' }} />
      )}
      {data && data.personalized && data.items.length === 0 && (
        <EmptyState icon={Compass} title="Nothing new here right now" message={data.message} action={{ to: '/explore', label: 'Explore the catalog' }} />
      )}
      {data && data.items.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {data.items.map((rec) => (
            <ContentCard key={rec.item.id} rec={rec} onUpdate={updateItem} onOpen={setOpenId} />
          ))}
        </div>
      )}

      <ItemModal itemId={openId} onClose={() => setOpenId(null)} onItemChange={updateItem} />
    </div>
  )
}
