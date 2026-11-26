import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight, BookOpen, Check, Compass, Film, Gamepad2, Heart, ListChecks, MessageCircle, Music, Palette, Shuffle,
  Sparkles, ThumbsUp,
} from 'lucide-react'
import { recommendationsApi } from '../api'
import { errorMessage } from '../api/client'
import ContentCard from '../components/ContentCard'
import Cover from '../components/Cover'
import { EmptyState, ErrorBox, Spinner } from '../components/Feedback'
import ItemModal from '../components/ItemModal'
import RefreshBanner from '../components/RefreshBanner'
import { useAuth } from '../context/AuthContext'
import useFeedbackChanged from '../hooks/useFeedbackChanged'
import { replaceItem } from '../utils/categories'

const SECTIONS = [
  { key: 'watch', title: 'Recommended movies & series', icon: Film, link: '/recommendations?tab=movie' },
  { key: 'books', title: 'Recommended books', icon: BookOpen, link: '/recommendations?tab=book' },
  { key: 'music', title: 'Recommended music', icon: Music, link: '/recommendations?tab=music' },
  { key: 'anime_games', title: 'Anime & games for you', icon: Gamepad2, link: '/recommendations?tab=anime' },
  { key: 'hobbies', title: 'Suggested new hobbies', icon: Palette, link: '/recommendations?tab=hobby' },
  { key: 'cross', title: 'Cross-category picks', icon: Shuffle, link: '/recommendations?tab=cross',
    subtitle: 'Connections between your interests in different categories' },
  { key: 'discover', title: 'Discover Something New', icon: Compass, link: '/recommendations?tab=discover',
    subtitle: 'Step outside your usual favourites' },
]

function Stat({ icon: Icon, label, value }) {
  return (
    <div className="card flex items-center gap-3 p-4">
      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-lavender-100 text-brand-600"><Icon size={20} /></span>
      <div>
        <p className="text-xl font-bold text-slate-800">{value}</p>
        <p className="text-xs text-slate-500">{label}</p>
      </div>
    </div>
  )
}

export default function Dashboard() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [openId, setOpenId] = useState(null)
  const [changed, resetChanged] = useFeedbackChanged()

  const load = useCallback(() => {
    setError('')
    resetChanged()
    recommendationsApi.dashboard().then(setData).catch((e) => setError(errorMessage(e)))
  }, [resetChanged])

  useEffect(load, [load])

  const updateItem = (updated) =>
    setData((d) => ({
      ...d,
      sections: Object.fromEntries(Object.entries(d.sections).map(([k, list]) => [k, replaceItem(list, updated)])),
      recent_favorites: replaceItem(d.recent_favorites, updated),
    }))

  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'

  return (
    <div>
      <div className="mb-6 overflow-hidden rounded-3xl bg-gradient-to-r from-brand-600 via-violet-500 to-sky-400 p-6 text-white shadow-xl shadow-violet-200 sm:p-8">
        <p className="text-white/80">{greeting},</p>
        <h1 className="text-3xl font-bold sm:text-4xl">{user?.name} 👋</h1>
        <p className="mt-2 max-w-xl text-white/85">Here is what HobbyBot picked for you today, based on your interests and feedback.</p>
        <div className="mt-5 flex flex-wrap gap-2">
          <Link to="/chat" className="btn bg-white/95 text-brand-700 hover:bg-white"><MessageCircle size={16} /> Ask HobbyBot</Link>
          <Link to="/interests" className="btn bg-white/20 text-white hover:bg-white/30"><ListChecks size={16} /> Update interests</Link>
        </div>
      </div>

      <RefreshBanner show={changed} onRefresh={load} />

      {error && <ErrorBox message={error} onRetry={load} />}
      {!data && !error && <Spinner label="Personalising your dashboard…" />}

      {data && (
        <div className="space-y-8">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat icon={ListChecks} label="Interests added" value={data.stats.interests} />
            <Stat icon={Heart} label="Favorites" value={data.stats.favorites} />
            <Stat icon={ThumbsUp} label="Liked" value={data.stats.liked} />
            <Stat icon={Check} label="Watched / read / played" value={data.stats.consumed} />
          </div>

          {!data.personalized ? (
            <EmptyState icon={Sparkles} title="Let's get to know you" message={data.message}
              action={{ to: '/interests', label: 'Add my interests' }} />
          ) : (
            <>
              <div className="grid gap-4 lg:grid-cols-3">
                <div className="card p-5 lg:col-span-2">
                  <h2 className="font-semibold text-slate-800">Your interests</h2>
                  <p className="text-xs text-slate-500">What HobbyBot has learned about your taste (strongest first)</p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {data.top_interests.map((t) => <span key={t} className="chip bg-lavender-100 px-3 py-1.5 text-sm text-brand-700">{t}</span>)}
                  </div>
                  {data.hobbies.length > 0 && (
                    <>
                      <h3 className="mt-4 text-sm font-semibold text-slate-700">Your hobbies</h3>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {data.hobbies.map((h) => <span key={h} className="chip bg-teal-50 px-3 py-1.5 text-sm text-teal-700">{h}</span>)}
                      </div>
                    </>
                  )}
                </div>
                <div className="card p-5">
                  <div className="flex items-center justify-between">
                    <h2 className="font-semibold text-slate-800">Recently added</h2>
                    <Link to="/favorites" className="text-xs font-medium text-brand-600 hover:underline">Favorites</Link>
                  </div>
                  <ul className="mt-3 space-y-2">
                    {data.recent_favorites.slice(0, 3).map((item) => (
                      <li key={`f${item.id}`}>
                        <button onClick={() => setOpenId(item.id)} className="flex w-full items-center gap-3 rounded-xl p-1.5 text-left hover:bg-lavender-100">
                          <Cover item={item} size="sm" className="h-10 w-10 shrink-0 rounded-lg" />
                          <span className="min-w-0 flex-1 truncate text-sm font-medium text-slate-700">{item.title}</span>
                          <Heart size={14} className="fill-pink-500 text-pink-500" />
                        </button>
                      </li>
                    ))}
                    {data.recent_interests.slice(0, 5 - Math.min(3, data.recent_favorites.length)).map((i) => (
                      <li key={`i${i.id}`} className="flex items-center gap-3 p-1.5">
                        <Cover item={i} size="sm" className="h-10 w-10 shrink-0 rounded-lg" />
                        <span className="min-w-0 flex-1 truncate text-sm text-slate-700">{i.title}</span>
                        {i.rating && <span className="text-xs text-amber-500">{'★'.repeat(i.rating)}</span>}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {SECTIONS.map(({ key, title, icon: Icon, link, subtitle }) => (
                <section key={key}>
                  <div className="mb-3 flex items-end justify-between gap-2">
                    <div>
                      <h2 className="flex items-center gap-2 text-lg font-semibold text-slate-800"><Icon size={20} className="text-brand-600" /> {title}</h2>
                      {subtitle && <p className="text-sm text-slate-500">{subtitle}</p>}
                    </div>
                    <Link to={link} className="flex shrink-0 items-center gap-1 text-sm font-medium text-brand-600 hover:underline">
                      See all <ArrowRight size={14} />
                    </Link>
                  </div>
                  {data.sections[key].length === 0 ? (
                    <p className="card p-4 text-sm text-slate-500">
                      {key === 'cross' ? 'Add interests in more than one category to unlock cross-category picks.'
                        : 'No new picks here yet — add or rate a few more items to help HobbyBot.'}
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                      {data.sections[key].slice(0, 4).map((rec) => (
                        <ContentCard key={rec.item.id} rec={rec} onUpdate={updateItem} onOpen={setOpenId} />
                      ))}
                    </div>
                  )}
                </section>
              ))}
            </>
          )}
        </div>
      )}

      <ItemModal itemId={openId} onClose={() => setOpenId(null)} onItemChange={updateItem} />
    </div>
  )
}
