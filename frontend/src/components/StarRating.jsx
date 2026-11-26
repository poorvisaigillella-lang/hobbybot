import { useState } from 'react'
import { Star } from 'lucide-react'

/** 1-5 stars. Click a star to rate; click the same star again to clear. */
export default function StarRating({ value = 0, onChange, size = 18, readOnly = false, label = 'Rating' }) {
  const [hover, setHover] = useState(0)
  const shown = hover || value || 0

  return (
    <div className="inline-flex items-center gap-0.5" role={readOnly ? 'img' : 'radiogroup'} aria-label={`${label}: ${value || 0} of 5`}>
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          disabled={readOnly}
          aria-label={`${n} star${n > 1 ? 's' : ''}`}
          onMouseEnter={() => !readOnly && setHover(n)}
          onMouseLeave={() => setHover(0)}
          onClick={(e) => {
            e.stopPropagation()
            onChange?.(n === value ? null : n)
          }}
          className={`transition ${readOnly ? 'cursor-default' : 'hover:scale-110'}`}
        >
          <Star size={size} className={n <= shown ? 'fill-amber-400 text-amber-400' : 'text-slate-300'} />
        </button>
      ))}
    </div>
  )
}
