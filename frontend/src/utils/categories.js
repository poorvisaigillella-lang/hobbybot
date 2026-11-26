import { BookOpen, Film, Gamepad2, Music, Palette, Sparkles, Tv } from 'lucide-react'

// Display details for each content category, used across the app.
export const CATEGORIES = {
  movie: { label: 'Movie', plural: 'Movies', icon: Film, gradient: 'from-violet-500 to-fuchsia-400', chip: 'bg-violet-100 text-violet-700', consumed: 'Watched' },
  series: { label: 'Web Series', plural: 'Web Series', icon: Tv, gradient: 'from-indigo-500 to-sky-400', chip: 'bg-indigo-100 text-indigo-700', consumed: 'Watched' },
  book: { label: 'Book', plural: 'Books', icon: BookOpen, gradient: 'from-rose-400 to-violet-500', chip: 'bg-rose-100 text-rose-700', consumed: 'Read' },
  music: { label: 'Music', plural: 'Music', icon: Music, gradient: 'from-fuchsia-500 to-pink-400', chip: 'bg-fuchsia-100 text-fuchsia-700', consumed: 'Listened' },
  anime: { label: 'Anime', plural: 'Anime', icon: Sparkles, gradient: 'from-sky-400 to-indigo-500', chip: 'bg-sky-100 text-sky-700', consumed: 'Watched' },
  game: { label: 'Game', plural: 'Games', icon: Gamepad2, gradient: 'from-emerald-400 to-sky-500', chip: 'bg-emerald-100 text-emerald-700', consumed: 'Played' },
  hobby: { label: 'Hobby', plural: 'Hobbies', icon: Palette, gradient: 'from-teal-400 to-violet-400', chip: 'bg-teal-100 text-teal-700', consumed: 'Tried' },
}

export const CATEGORY_KEYS = Object.keys(CATEGORIES)

export function categoryInfo(key) {
  return CATEGORIES[key] || CATEGORIES.movie
}

/** Replace an updated item inside a list of items or recommendation results.
 * Library titles are matched by library_id too, because their id changes when they get a catalog id. */
export function replaceItem(list, updated) {
  const same = (entry) => entry.id === updated.id || (updated.library_id && entry.library_id === updated.library_id)
  return list.map((entry) => {
    if (entry.item) return same(entry.item) ? { ...entry, item: updated } : entry
    return same(entry) ? updated : entry
  })
}
