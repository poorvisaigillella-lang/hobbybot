import { Star } from 'lucide-react'
import Cover from '../Cover'
import ItemActions from '../ItemActions'

export function RatingBadge({ item, className = '' }) {
  if (item.rating == null) return null
  return (
    <span className={`inline-flex items-center gap-0.5 rounded-md bg-slate-900/80 px-1.5 py-0.5 text-[11px] font-semibold text-amber-300 backdrop-blur ${className}`}>
      <Star size={11} className="fill-amber-300" />
      {item.rating_scale === 5 ? item.rating.toFixed(1) : item.rating.toFixed(1)}
      <span className="font-normal text-slate-300">/{item.rating_scale}</span>
    </span>
  )
}

export default function LibraryCard({ item, onOpen, onChange }) {
  const actionItem = { id: item.content_id || -item.id, library_id: item.id, title: item.title, category: item.kind, status: item.status || {} }
  const onAction = (updated) => onChange?.({ ...item, content_id: updated.id > 0 ? updated.id : item.content_id, status: updated.status })
  return (
    <article
      role="button"
      tabIndex={0}
      onClick={() => onOpen(item)}
      onKeyDown={(e) => e.key === 'Enter' && e.target === e.currentTarget && onOpen(item)}
      className="group flex cursor-pointer flex-col overflow-hidden rounded-2xl bg-white text-left shadow-sm shadow-violet-200/50 ring-1 ring-violet-100 transition hover:-translate-y-0.5 hover:shadow-md hover:ring-violet-300 focus:outline-none focus-visible:ring-4 focus-visible:ring-violet-300"
    >
      <div className="relative">
        <Cover
          item={{ title: item.title, category: item.kind, image_url: item.image_url }}
          cache={false}
          fit={item.kind === 'book' ? 'smart' : 'cover'}
          className="aspect-[2/3] w-full"
        />
        <RatingBadge item={item} className="absolute left-2 top-2" />
      </div>
      <div className="flex flex-1 flex-col p-2.5">
        <h3 className="line-clamp-2 text-sm font-semibold leading-snug text-slate-800 group-hover:text-brand-700">{item.title}</h3>
        <p className="mt-0.5 truncate text-xs text-slate-500">
          {[item.year, item.kind === 'book' ? item.author : item.language].filter(Boolean).join(' · ')}
        </p>
        {item.genres.length > 0 && (
          <p className="mt-1 truncate text-[11px] text-brand-700">{item.genres.slice(0, 3).join(' · ')}</p>
        )}
        <div className="mt-auto pt-2">
          <ItemActions item={actionItem} onUpdate={onAction} showRating={false} compact />
        </div>
      </div>
    </article>
  )
}

export function LibraryCardSkeleton() {
  return (
    <div className="overflow-hidden rounded-2xl bg-white ring-1 ring-violet-100" aria-hidden="true">
      <div className="aspect-[2/3] w-full animate-pulse bg-gradient-to-br from-lavender-100 via-white to-sky-100" />
      <div className="space-y-2 p-2.5">
        <div className="h-3.5 w-4/5 animate-pulse rounded bg-lavender-100" />
        <div className="h-3 w-1/2 animate-pulse rounded bg-lavender-100" />
      </div>
    </div>
  )
}
