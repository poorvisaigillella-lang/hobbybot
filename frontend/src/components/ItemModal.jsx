import { useEffect, useState } from 'react'
import { Lightbulb } from 'lucide-react'
import { contentApi } from '../api'
import { errorMessage } from '../api/client'
import { categoryInfo, replaceItem } from '../utils/categories'
import Cover from './Cover'
import ItemActions from './ItemActions'
import Modal from './Modal'
import { Spinner } from './Feedback'

/** Full details for one item, with feedback controls and similar items. */
export default function ItemModal({ itemId, onClose, onItemChange }) {
  const [currentId, setCurrentId] = useState(itemId)
  const [detail, setDetail] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => setCurrentId(itemId), [itemId])

  useEffect(() => {
    if (!currentId) return
    let cancelled = false
    setDetail(null)
    setError('')
    contentApi
      .detail(currentId)
      .then((d) => !cancelled && setDetail(d))
      .catch((e) => !cancelled && setError(errorMessage(e)))
    return () => {
      cancelled = true
    }
  }, [currentId])

  const update = (updated) => {
    if (updated.id === detail?.id) setDetail((d) => ({ ...d, ...updated }))
    else setDetail((d) => ({ ...d, similar: replaceItem(d.similar, updated) }))
    onItemChange?.(updated)
  }

  const info = detail ? categoryInfo(detail.category) : null

  return (
    <Modal open={Boolean(itemId)} onClose={onClose} title={detail?.title || 'Details'} wide>
      {!detail && !error && <Spinner />}
      {error && <p className="text-sm text-rose-600">{error}</p>}
      {detail && (
        <div className="space-y-5">
          <div className="flex flex-col gap-5 sm:flex-row">
            <Cover item={detail} className="h-48 w-full shrink-0 rounded-2xl sm:h-56 sm:w-44" />
            <div className="min-w-0 flex-1 space-y-3">
              <div>
                <span className={`chip ${info.chip}`}>
                  <info.icon size={12} /> {info.label}
                </span>
                <h3 className="mt-2 text-2xl font-bold text-slate-800">{detail.title}</h3>
                <p className="text-sm text-slate-500">{[detail.creator, detail.year].filter(Boolean).join(' · ')}</p>
              </div>
              <p className="text-sm leading-relaxed text-slate-600">{detail.description}</p>
              <div className="flex flex-wrap gap-1.5">
                {detail.genres.map((g) => (
                  <span key={g} className="chip bg-lavender-100 text-brand-700">{g}</span>
                ))}
                {detail.tags.map((t) => (
                  <span key={t} className="chip bg-sky-50 text-sky-700">#{t}</span>
                ))}
              </div>
              <ItemActions item={detail} onUpdate={update} large />
            </div>
          </div>

          {detail.similar?.length > 0 && (
            <div>
              <h4 className="mb-2 font-semibold text-slate-700">You might also like</h4>
              <div className="grid gap-2 sm:grid-cols-2">
                {detail.similar.map((rec) => (
                  <button
                    key={rec.item.id}
                    onClick={() => setCurrentId(rec.item.id)}
                    className="flex items-center gap-3 rounded-xl p-2 text-left transition hover:bg-lavender-100"
                  >
                    <Cover item={rec.item} size="sm" className="h-12 w-12 shrink-0 rounded-lg" />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium text-slate-800">{rec.item.title}</span>
                      <span className="flex items-center gap-1 truncate text-xs text-slate-500">
                        <Lightbulb size={11} /> {categoryInfo(rec.item.category).label} · {rec.reason}
                      </span>
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </Modal>
  )
}
