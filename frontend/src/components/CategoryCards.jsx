import { useEffect, useState } from 'react'
import { Check } from 'lucide-react'
import { searchApi } from '../api'
import { CATEGORIES } from '../utils/categories'
import { imageSrc } from '../utils/images'

let showcaseCache = null

/** Real posters per category (public endpoint), loaded once and shared by every page that needs it. */
export function useShowcase() {
  const [data, setData] = useState(showcaseCache)
  useEffect(() => {
    if (showcaseCache) return
    searchApi
      .showcase()
      .then((d) => {
        showcaseCache = d
        setData(d)
      })
      .catch(() => setData({ categories: {}, hobbies: {} }))
  }, [])
  return data
}

function Img({ src, className, style }) {
  const [failed, setFailed] = useState(false)
  if (!src || failed) return null
  return <img src={imageSrc(src)} alt="" aria-hidden="true" loading="lazy" referrerPolicy="no-referrer" onError={() => setFailed(true)} className={className} style={style} />
}

/** Visual card for a whole category: a fan of real posters (or a photo for hobbies) over the category colour. */
export function CategoryVisual({ category, images = [], className = '' }) {
  const info = CATEGORIES[category]
  const Icon = info.icon
  if (category === 'hobby' && images[0]) {
    return (
      <div className={`relative overflow-hidden bg-gradient-to-br ${info.gradient} ${className}`}>
        <div className="absolute inset-0 grid grid-cols-2 grid-rows-2 gap-0.5">
          {images.slice(0, 4).map((src, i) => <Img key={`${i}-${src}`} src={src} className="h-full w-full object-cover" />)}
        </div>
      </div>
    )
  }
  const posters = images.slice(0, 3)
  return (
    <div className={`relative overflow-hidden bg-gradient-to-br ${info.gradient} ${className}`}>
      {posters.length > 0 ? (
        <div className="absolute inset-0 flex items-center justify-center">
          {posters.map((src, i) => (
            <Img
              key={`${i}-${src}`}
              src={src}
              className={`absolute w-[34%] rounded-lg object-cover shadow-xl ring-2 ring-white/70 transition duration-300 ${category === 'music' ? 'aspect-square' : 'aspect-[2/3]'}`}
              style={{ transform: `translateX(${(i - (posters.length - 1) / 2) * 58}%) rotate(${(i - 1) * 7}deg)`, zIndex: i === 1 ? 2 : 1 }}
            />
          ))}
        </div>
      ) : (
        <div className="absolute inset-0 flex items-center justify-center text-white"><Icon size={40} /></div>
      )}
    </div>
  )
}

/** Step 1 of onboarding: pick the kinds of entertainment you enjoy (multi-select). */
export default function CategoryCards({ selected, onToggle }) {
  const showcase = useShowcase()
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
      {Object.entries(CATEGORIES).map(([key, info]) => {
        const on = selected.includes(key)
        return (
          <button key={key} type="button" onClick={() => onToggle(key)} aria-pressed={on}
            className={`group overflow-hidden rounded-2xl bg-white text-left shadow-sm transition hover:-translate-y-1 hover:shadow-xl hover:shadow-violet-200 ${on ? 'ring-4 ring-brand-500' : 'ring-1 ring-violet-100'}`}>
            <div className="relative">
              {showcase ? (
                <CategoryVisual category={key} images={showcase.categories[key] || []} className="h-32 sm:h-36" />
              ) : (
                <div className="h-32 animate-pulse bg-lavender-100 sm:h-36" />
              )}
              <span className={`absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-full shadow transition ${on ? 'bg-brand-600 text-white' : 'bg-white/90 text-transparent'}`}>
                <Check size={16} />
              </span>
            </div>
            <div className="flex items-center gap-2 p-3">
              <info.icon size={18} className="text-brand-600" />
              <span className="font-semibold text-slate-800">{key === 'hobby' ? 'Other hobbies' : info.plural}</span>
            </div>
          </button>
        )
      })}
    </div>
  )
}
