import { useEffect, useState } from 'react'
import { ChevronDown, ChevronUp } from 'lucide-react'

export const YEAR_PRESETS = [
  { label: '2000–2005', from: 2000, to: 2005 },
  { label: '2006–2010', from: 2006, to: 2010 },
  { label: '2011–2015', from: 2011, to: 2015 },
  { label: '2016–2020', from: 2016, to: 2020 },
  { label: `2021–${new Date().getFullYear()}`, from: 2021, to: new Date().getFullYear() },
]

export const RATING_OPTIONS = {
  10: [
    { value: '', label: 'All ratings' },
    { value: '9', label: '9+ ★' },
    { value: '8', label: '8+ ★' },
    { value: '7', label: '7+ ★' },
    { value: '6', label: '6+ ★' },
  ],
  5: [
    { value: '', label: 'All ratings' },
    { value: '4.5', label: '4.5+ ★' },
    { value: '4', label: '4+ ★' },
    { value: '3.5', label: '3.5+ ★' },
    { value: '3', label: '3+ ★' },
  ],
}

// Languages the brief asks for, always offered first (when the library has them), then the rest by count
const MAIN_LANGUAGES = ['English', 'Hindi', 'Tamil', 'Telugu', 'Malayalam', 'Kannada', 'Korean', 'Japanese', 'Chinese']

function Section({ title, children }) {
  return (
    <div className="border-b border-violet-100 pb-4 last:border-0 last:pb-0">
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</h3>
      {children}
    </div>
  )
}

function YearFilter({ yearFrom, yearTo, onChange, minYear, maxYear }) {
  const [from, setFrom] = useState(yearFrom || '')
  const [to, setTo] = useState(yearTo || '')
  useEffect(() => {
    setFrom(yearFrom || '')
    setTo(yearTo || '')
  }, [yearFrom, yearTo])

  const applyCustom = () => {
    const f = from ? Math.max(minYear, Math.min(maxYear, Number(from))) : ''
    const t = to ? Math.max(minYear, Math.min(maxYear, Number(to))) : ''
    onChange(f && t && f > t ? t : f, f && t && f > t ? f : t)
  }

  return (
    <>
      <div className="flex flex-wrap gap-1.5">
        {YEAR_PRESETS.map((p) => {
          const active = Number(yearFrom) === p.from && Number(yearTo) === p.to
          return (
            <button
              key={p.label}
              type="button"
              onClick={() => (active ? onChange('', '') : onChange(p.from, p.to))}
              className={`chip ring-1 transition ${active ? 'bg-brand-600 text-white ring-brand-600' : 'bg-white text-slate-600 ring-violet-200 hover:bg-lavender-100'}`}
              aria-pressed={active}
            >
              {p.label}
            </button>
          )
        })}
      </div>
      <form
        className="mt-2.5 flex items-center gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          applyCustom()
        }}
      >
        <input type="number" inputMode="numeric" min={minYear} max={maxYear} value={from} onChange={(e) => setFrom(e.target.value)} onBlur={applyCustom} placeholder="From" aria-label="From year" className="input !px-2.5 !py-1.5" />
        <span className="text-slate-400">–</span>
        <input type="number" inputMode="numeric" min={minYear} max={maxYear} value={to} onChange={(e) => setTo(e.target.value)} onBlur={applyCustom} placeholder="To" aria-label="To year" className="input !px-2.5 !py-1.5" />
      </form>
    </>
  )
}

function GenreFilter({ genres, selected, onToggle }) {
  const [expanded, setExpanded] = useState(false)
  const shown = expanded ? genres : genres.slice(0, 14)
  if (!genres.length) return <p className="text-xs text-slate-400">Genres appear once titles are loaded.</p>
  return (
    <>
      <div className="flex flex-wrap gap-1.5">
        {shown.map((g) => {
          const active = selected.includes(g.value)
          return (
            <button
              key={g.value}
              type="button"
              onClick={() => onToggle(g.value)}
              aria-pressed={active}
              className={`chip ring-1 transition ${active ? 'bg-brand-600 text-white ring-brand-600' : 'bg-white text-slate-600 ring-violet-200 hover:bg-lavender-100'}`}
            >
              {g.value}
              <span className={active ? 'text-violet-200' : 'text-slate-400'}>{g.count.toLocaleString()}</span>
            </button>
          )
        })}
      </div>
      {genres.length > 14 && (
        <button type="button" onClick={() => setExpanded((v) => !v)} className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-brand-700">
          {expanded ? <>Fewer genres <ChevronUp size={14} /></> : <>All {genres.length} genres <ChevronDown size={14} /></>}
        </button>
      )}
      {selected.length > 1 && <p className="mt-2 text-xs text-slate-500">Showing titles that have all selected genres.</p>}
    </>
  )
}

export default function LibraryFilters({ kind, facets, filters, setFilter, setFilters }) {
  const scale = facets?.rating_scale || (kind === 'book' ? 5 : 10)
  const minYear = 2000
  const maxYear = new Date().getFullYear()
  const languages = facets?.languages || []
  const main = MAIN_LANGUAGES.map((name) => languages.find((l) => l.value === name)).filter(Boolean)
  const others = languages.filter((l) => !MAIN_LANGUAGES.includes(l.value))
  const [author, setAuthor] = useState(filters.author || '')

  useEffect(() => setAuthor(filters.author || ''), [filters.author])
  useEffect(() => {
    if ((filters.author || '') === author.trim()) return undefined
    const t = setTimeout(() => setFilter('author', author.trim()), 400)
    return () => clearTimeout(t)
  }, [author]) // eslint-disable-line react-hooks/exhaustive-deps

  const toggleGenre = (g) => {
    const list = filters.genre.includes(g) ? filters.genre.filter((x) => x !== g) : [...filters.genre, g]
    setFilter('genre', list)
  }

  return (
    <div className="space-y-4">
      <Section title={kind === 'book' ? 'Publication year' : kind === 'series' ? 'First air year' : 'Release year'}>
        <YearFilter
          yearFrom={filters.yf}
          yearTo={filters.yt}
          minYear={minYear}
          maxYear={maxYear}
          onChange={(from, to) => setFilters({ yf: from ? String(from) : '', yt: to ? String(to) : '' })}
        />
      </Section>

      <Section title={kind === 'book' ? 'Genre / category' : 'Genre'}>
        <GenreFilter genres={facets?.genres || []} selected={filters.genre} onToggle={toggleGenre} />
      </Section>

      <Section title={kind === 'movie' || kind === 'series' ? 'Original language' : 'Language'}>
        <select value={filters.lang} onChange={(e) => setFilter('lang', e.target.value)} className="input" aria-label="Language">
          <option value="">All languages</option>
          {main.length > 0 && (
            <optgroup label="Popular">
              {main.map((l) => <option key={l.value} value={l.value}>{l.value} ({l.count.toLocaleString()})</option>)}
            </optgroup>
          )}
          {others.length > 0 && (
            <optgroup label="Other languages">
              {others.map((l) => <option key={l.value} value={l.value}>{l.value} ({l.count.toLocaleString()})</option>)}
            </optgroup>
          )}
        </select>
      </Section>

      <Section title={scale === 5 ? 'Average rating (out of 5)' : 'Rating (out of 10)'}>
        <div className="flex flex-wrap gap-1.5">
          {RATING_OPTIONS[scale].map((o) => {
            const active = (filters.rating || '') === o.value
            return (
              <button
                key={o.value || 'all'}
                type="button"
                onClick={() => setFilter('rating', o.value)}
                aria-pressed={active}
                className={`chip ring-1 transition ${active ? 'bg-brand-600 text-white ring-brand-600' : 'bg-white text-slate-600 ring-violet-200 hover:bg-lavender-100'}`}
              >
                {o.label}
              </button>
            )
          })}
        </div>
        <p className="mt-2 text-xs text-slate-400">Titles without a rating are hidden when a rating is chosen.</p>
      </Section>

      {kind === 'series' && (
        <Section title="Network / streaming platform">
          <select value={filters.platform} onChange={(e) => setFilter('platform', e.target.value)} className="input" aria-label="Platform">
            <option value="">All platforms</option>
            {(facets?.platforms || []).map((p) => <option key={p.value} value={p.value}>{p.value} ({p.count.toLocaleString()})</option>)}
          </select>
          <p className="mt-2 text-xs text-slate-400">The channel or service that first released the show (from TVMaze).</p>
        </Section>
      )}

      {kind === 'book' && (
        <Section title="Author">
          <input value={author} onChange={(e) => setAuthor(e.target.value)} placeholder="e.g. Chetan Bhagat" className="input" aria-label="Author" />
        </Section>
      )}
    </div>
  )
}
