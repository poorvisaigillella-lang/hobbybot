import { Lightbulb } from 'lucide-react'
import { categoryInfo } from '../utils/categories'
import Cover from './Cover'
import ItemActions from './ItemActions'

/**
 * Card for one catalog item. Pass `rec` (a recommendation result) to show its reason and score,
 * or `item` for a plain item. Clicking the card opens details.
 */
export default function ContentCard({ item: plainItem, rec, onUpdate, onOpen }) {
  const item = rec ? rec.item : plainItem
  const info = categoryInfo(item.category)

  const update = (updated) => onUpdate?.(updated)
  const subtitle = [item.creator, item.year].filter(Boolean).join(' · ')

  return (
    <article
      onClick={() => onOpen?.(item.id)}
      onKeyDown={(e) => e.key === 'Enter' && e.target === e.currentTarget && onOpen?.(item.id)}
      tabIndex={0}
      className="card group flex cursor-pointer flex-col overflow-hidden transition duration-200 hover:-translate-y-1 hover:shadow-lg hover:shadow-violet-200 focus:outline-none focus-visible:ring-4 focus-visible:ring-violet-200 fade-up"
    >
      <div className="relative">
        <Cover item={item} className="h-52 w-full transition duration-500 group-hover:scale-[1.04]" />
        <span className={`chip absolute left-3 top-3 bg-white/90 shadow-sm backdrop-blur ${info.chip.split(' ')[1]}`}>
          <info.icon size={12} /> {info.label}
        </span>
        {rec && (
          <span
            className="chip absolute right-3 top-3 bg-slate-900/70 text-white backdrop-blur"
            title={`content ${rec.breakdown?.content_similarity ?? '-'} · genre ${rec.breakdown?.genre_match ?? '-'} · liked ${rec.breakdown?.liked_similarity ?? '-'}`}
          >
            score {rec.score.toFixed(2)}
          </span>
        )}
      </div>

      <div className="flex flex-1 flex-col gap-2 p-4">
        <div>
          <h3 className="line-clamp-2 font-semibold leading-snug text-slate-800">{item.title}</h3>
          {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
        </div>
        <div className="flex flex-wrap gap-1">
          {item.genres.slice(0, 3).map((g) => (
            <span key={g} className="chip bg-lavender-100 text-brand-700">{g}</span>
          ))}
        </div>
        {item.description && <p className="line-clamp-2 text-xs text-slate-500">{item.description}</p>}
        {rec && (
          <p className="flex gap-1.5 rounded-xl bg-sky-50 p-2 text-xs text-sky-800">
            <Lightbulb size={14} className="mt-0.5 shrink-0" />
            <span>{rec.reason}</span>
          </p>
        )}
        <div className="mt-auto pt-1">
          <ItemActions item={item} onUpdate={update} />
        </div>
      </div>
    </article>
  )
}
