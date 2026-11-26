import { Pencil, X } from 'lucide-react'
import { categoryInfo } from '../utils/categories'
import Cover from './Cover'
import StarRating from './StarRating'

/** The user's chosen titles as poster cards, each with a rating and a remove button. */
export default function SelectedPosters({ entries, onRemove, onRate, onEdit, showType = false, emptyText }) {
  if (!entries.length) {
    return <p className="rounded-2xl border-2 border-dashed border-violet-200 p-6 text-center text-sm text-slate-500">{emptyText}</p>
  }
  return (
    <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
      {entries.map((entry) => {
        const info = categoryInfo(entry.category)
        return (
          <li key={entry.id} className="group fade-up relative overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-violet-100 transition hover:-translate-y-0.5 hover:shadow-lg hover:shadow-violet-200">
            <Cover item={entry} className="aspect-[2/3] w-full" />
            <button
              type="button"
              onClick={() => onRemove(entry)}
              aria-label={`Remove ${entry.title}`}
              className="absolute right-2 top-2 flex h-8 w-8 items-center justify-center rounded-full bg-slate-900/70 text-white backdrop-blur transition hover:bg-rose-600"
            >
              <X size={16} />
            </button>
            {onEdit && (
              <button type="button" onClick={() => onEdit(entry)} aria-label={`Edit ${entry.title}`}
                className="absolute left-2 top-2 flex h-8 w-8 items-center justify-center rounded-full bg-white/85 text-slate-700 backdrop-blur transition hover:bg-white">
                <Pencil size={14} />
              </button>
            )}
            <div className="space-y-1 p-2.5">
              <p className="line-clamp-2 text-sm font-semibold leading-tight text-slate-800" title={entry.title}>{entry.title}</p>
              <p className="flex items-center gap-1 truncate text-xs text-slate-500">
                {showType && <span className={`chip px-1.5 py-0 ${info.chip}`}>{info.label}</span>}
                <span className="truncate">{[entry.year, entry.creator].filter(Boolean).join(' · ') || entry.genres.slice(0, 2).join(', ')}</span>
              </p>
              <StarRating value={entry.rating || 0} onChange={(r) => onRate(entry, r)} size={15} label={`Rate ${entry.title}`} />
            </div>
          </li>
        )
      })}
    </ul>
  )
}
