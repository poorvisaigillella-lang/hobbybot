import { Check, Heart, ThumbsDown, ThumbsUp } from 'lucide-react'
import useItemActions from '../hooks/useItemActions'
import { categoryInfo } from '../utils/categories'
import StarRating from './StarRating'

function IconButton({ active, onClick, label, activeClass, children, disabled, compact }) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      aria-pressed={active}
      disabled={disabled}
      onClick={(e) => {
        e.stopPropagation()
        onClick()
      }}
      className={`flex ${compact ? 'h-8 w-8' : 'h-9 w-9'} items-center justify-center rounded-xl transition ${
        active ? activeClass : 'bg-lavender-100 text-slate-500 hover:bg-lavender-200 hover:text-brand-700'
      }`}
    >
      {children}
    </button>
  )
}

/** Like, dislike, favourite, consumed and star rating controls for an item. */
export default function ItemActions({ item, onUpdate, showRating = true, large = false, compact = false }) {
  const actions = useItemActions(item, onUpdate)
  const status = item.status || {}
  const consumedLabel = categoryInfo(item.category).consumed

  return (
    <div className={`flex flex-wrap items-center ${compact ? 'gap-1' : 'gap-2'}`} onClick={(e) => e.stopPropagation()}>
      <IconButton compact={compact} label="Like" active={status.reaction === 'like'} activeClass="bg-emerald-500 text-white" onClick={actions.toggleLike}>
        <ThumbsUp size={16} />
      </IconButton>
      <IconButton compact={compact} label="Dislike" active={status.reaction === 'dislike'} activeClass="bg-rose-500 text-white" onClick={actions.toggleDislike}>
        <ThumbsDown size={16} />
      </IconButton>
      <IconButton
        compact={compact}
        label={status.favorite ? 'Remove from favorites' : 'Save to favorites'}
        active={status.favorite}
        activeClass="bg-pink-500 text-white"
        onClick={actions.toggleFavorite}
      >
        <Heart size={16} className={status.favorite ? 'fill-white' : ''} />
      </IconButton>
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation()
          actions.toggleConsumed()
        }}
        aria-pressed={status.consumed}
        title={status.consumed ? consumedLabel : `Mark ${consumedLabel.toLowerCase()}`}
        aria-label={status.consumed ? consumedLabel : `Mark ${consumedLabel.toLowerCase()}`}
        className={`flex ${compact ? 'h-8 w-8 justify-center' : 'h-9 gap-1 px-3'} items-center rounded-xl text-xs font-medium transition ${
          status.consumed ? 'bg-brand-600 text-white' : 'bg-lavender-100 text-slate-600 hover:bg-lavender-200'
        }`}
      >
        <Check size={compact ? 16 : 14} /> {!compact && (status.consumed ? consumedLabel : `Mark ${consumedLabel.toLowerCase()}`)}
      </button>
      {showRating && (
        <div className={large ? 'basis-full pt-1' : 'basis-full'}>
          <StarRating value={status.rating || 0} onChange={actions.rate} size={large ? 22 : 16} label={`Rate ${item.title}`} />
        </div>
      )}
    </div>
  )
}
