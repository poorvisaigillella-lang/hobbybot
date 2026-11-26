import { useEffect, useState } from 'react'
import { categoryInfo } from '../utils/categories'
import { imageSrc } from '../utils/images'

function hash(text) {
  let h = 0
  for (let i = 0; i < text.length; i++) h = (h * 31 + text.charCodeAt(i)) | 0
  return Math.abs(h)
}

function GeneratedCover({ item, className, size }) {
  const info = categoryInfo(item.category)
  const Icon = info.icon
  const h = hash(item.title || '')
  const initials = (item.title || '?')
    .replace(/[^\w\s]/g, '')
    .split(/\s+/)
    .filter((w) => w && !['the', 'of', 'a', 'and'].includes(w.toLowerCase()))
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('')
  return (
    <div className={`relative overflow-hidden bg-gradient-to-br ${info.gradient} ${className}`} aria-hidden="true">
      <span className="absolute rounded-full bg-white/15" style={{ top: `${(h % 50) - 20}%`, left: `${(h % 70) + 10}%`, width: `${60 + (h % 50)}%`, aspectRatio: '1' }} />
      <span className="absolute rounded-full bg-white/10" style={{ top: `${((h >> 3) % 60) + 30}%`, left: `${((h >> 5) % 60) - 20}%`, width: `${50 + ((h >> 2) % 60)}%`, aspectRatio: '1' }} />
      <div className="absolute inset-0 flex flex-col items-center justify-center text-white">
        <Icon size={size === 'sm' ? 18 : 30} className="opacity-90" />
        {size !== 'sm' && <span className="mt-1 text-2xl font-bold tracking-wide drop-shadow">{initials}</span>}
      </div>
    </div>
  )
}

/**
 * Artwork for an item: the real poster / cover / photo when there is one.
 * - fit="smart" (default): posters are shown whole (never cropped or stretched) over a blurred copy
 *   of themselves, so any shape — portrait poster, square album art, wide game banner — fills the box.
 * - fit="cover": the image fills the box (used for hobby photos and poster grids with matching shape).
 * While loading, a soft shimmer shows; if every image URL fails, a generated cover is drawn instead.
 */
export default function Cover({ item, className = '', size = 'md', fit, cache = true }) {
  const sources = [item.image_url, item.fallback_image || item.extra?.fallback_image].filter(Boolean)
  const [index, setIndex] = useState(0)
  const [attempt, setAttempt] = useState(0)
  const [loaded, setLoaded] = useState(false)
  const key = sources.join('|')

  useEffect(() => {
    setIndex(0)
    setAttempt(0)
    setLoaded(false)
  }, [key])

  // Image hosts sometimes refuse a burst of requests; retry once before moving to the next source.
  const handleError = () => {
    setLoaded(false)
    if (attempt === 0) {
      setTimeout(() => setAttempt(1), 1200 + Math.random() * 800)
    } else {
      setAttempt(0)
      setIndex((i) => i + 1)
    }
  }

  // cache=false loads straight from the image host (Library pages show thousands of different posters)
  const src = cache && !item.library_id ? imageSrc(sources[index]) : sources[index]
  if (!src) return <GeneratedCover item={item} className={className} size={size} />

  const mode = fit || (item.category === 'hobby' ? 'cover' : 'smart')
  return (
    <div className={`relative overflow-hidden bg-lavender-100 ${className}`}>
      {mode === 'smart' && (
        <img src={src} alt="" aria-hidden="true" className={`absolute inset-0 h-full w-full scale-125 object-cover blur-2xl transition-opacity duration-500 ${loaded ? 'opacity-60' : 'opacity-0'}`} />
      )}
      <img
        key={`${src}#${attempt}`}
        src={attempt ? `${src}${src.includes('?') ? '&' : '?'}retry=1` : src}
        alt={item.title}
        loading="lazy"
        decoding="async"
        referrerPolicy="no-referrer"
        onLoad={() => setLoaded(true)}
        onError={handleError}
        className={`relative h-full w-full transition-opacity duration-500 ${mode === 'smart' ? 'object-contain drop-shadow-xl' : 'object-cover'} ${loaded ? 'opacity-100' : 'opacity-0'}`}
      />
      {!loaded && <div className="absolute inset-0 animate-pulse bg-gradient-to-br from-lavender-100 via-white to-sky-100" />}
    </div>
  )
}
