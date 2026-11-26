import { Link } from 'react-router-dom'
import {
  ArrowRight, Brain, Compass, Heart, MessageCircle, Shuffle, Sparkles, ThumbsUp, UserPlus, ListChecks,
} from 'lucide-react'
import { CategoryVisual, useShowcase } from '../components/CategoryCards'
import { Logo } from '../components/Layout'
import { useAuth } from '../context/AuthContext'
import { CATEGORIES } from '../utils/categories'

const FEATURES = [
  { icon: Brain, title: 'Smart recommendations', text: 'A content-based engine (TF-IDF + cosine similarity) learns your taste from what you love.' },
  { icon: Shuffle, title: 'Cross-category discovery', text: 'Love sci-fi movies? Get sci-fi books and games. Into photography? Try travelling.' },
  { icon: MessageCircle, title: 'HobbyBot chat', text: 'Ask “movies like Interstellar” or “suggest a new hobby” and get personal answers.' },
  { icon: ThumbsUp, title: 'Learns from feedback', text: 'Likes, dislikes, ratings and “already watched” marks reshape your picks instantly.' },
  { icon: Compass, title: 'Explore everything', text: 'Search and filter movies, series, books, music, anime, games and hobbies.' },
  { icon: Heart, title: 'Favorites in one place', text: 'Save what you want to try next and keep track of what you have finished.' },
]

const STEPS = [
  { icon: UserPlus, title: 'Create your account', text: 'Sign up in seconds — your profile is private to you.' },
  { icon: ListChecks, title: 'Tell us what you love', text: 'Add favourite titles, genres, artists and hobbies.' },
  { icon: Sparkles, title: 'Discover something new', text: 'Get explained, personalised picks across every category.' },
]

export default function Landing() {
  const { user } = useAuth()
  const showcase = useShowcase()
  const primary = user ? { to: '/dashboard', label: 'Go to dashboard' } : { to: '/register', label: 'Get started — it’s free' }

  return (
    <div className="min-h-screen bg-gradient-to-br from-lavender-100 via-white to-sky-100">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-5 sm:px-6">
        <Logo />
        <nav className="flex items-center gap-2">
          {user ? (
            <Link to="/dashboard" className="btn-primary">Dashboard</Link>
          ) : (
            <>
              <Link to="/login" className="btn-ghost">Log in</Link>
              <Link to="/register" className="btn-primary">Sign up</Link>
            </>
          )}
        </nav>
      </header>

      <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 pb-16 pt-8 sm:px-6 lg:grid-cols-2 lg:pt-16">
        <div className="fade-up">
          <span className="chip bg-white text-brand-700 shadow-sm">
            <Sparkles size={14} /> Your personal entertainment guide
          </span>
          <h1 className="mt-5 text-4xl font-bold leading-tight text-slate-900 sm:text-5xl">
            Discover movies, books, music & hobbies made for <span className="bg-gradient-to-r from-brand-600 to-sky-500 bg-clip-text text-transparent">you</span>.
          </h1>
          <p className="mt-5 max-w-xl text-lg text-slate-600">
            HobbyBot learns what you enjoy across every kind of entertainment and connects the dots — so your
            next favourite thing might be in a category you never thought to check.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to={primary.to} className="btn-primary px-6 py-3 text-base">
              {primary.label} <ArrowRight size={18} />
            </Link>
            {!user && <Link to="/login" className="btn-soft px-6 py-3 text-base">I already have an account</Link>}
          </div>
        </div>

        <div className="fade-up grid grid-cols-2 gap-4 sm:grid-cols-3">
          {Object.entries(CATEGORIES).map(([key, c], i) => (
            <div
              key={key}
              className={`card group overflow-hidden transition duration-300 hover:-translate-y-1 hover:shadow-xl hover:shadow-violet-200 ${i === 6 ? 'col-span-2 sm:col-span-3' : ''}`}
            >
              {showcase ? (
                <CategoryVisual category={key} images={showcase.categories[key] || []} className={i === 6 ? 'h-28' : 'h-28 sm:h-32'} />
              ) : (
                <div className="h-28 animate-pulse bg-lavender-100 sm:h-32" />
              )}
              <span className="flex items-center justify-center gap-1.5 p-2.5 text-sm font-semibold text-slate-700">
                <c.icon size={15} className="text-brand-600" /> {key === 'hobby' ? 'Hobbies: photography, travel, cooking, dance & more' : c.plural}
              </span>
            </div>
          ))}
        </div>
      </section>

      <section className="bg-white/70 py-16">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="text-center text-3xl font-bold text-slate-900">Everything in one place</h2>
          <p className="mx-auto mt-2 max-w-2xl text-center text-slate-500">
            One profile, every kind of entertainment, and recommendations that explain themselves.
          </p>
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <div key={f.title} className="card p-6 transition hover:-translate-y-1 hover:shadow-lg">
                <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-lavender-100 text-brand-600">
                  <f.icon size={22} />
                </span>
                <h3 className="mt-4 font-semibold text-slate-800">{f.title}</h3>
                <p className="mt-1 text-sm text-slate-500">{f.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <h2 className="text-center text-3xl font-bold text-slate-900">How it works</h2>
        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {STEPS.map((s, i) => (
            <div key={s.title} className="card relative p-6">
              <span className="absolute right-5 top-4 text-5xl font-bold text-lavender-200">{i + 1}</span>
              <s.icon className="text-brand-600" size={26} />
              <h3 className="mt-3 font-semibold text-slate-800">{s.title}</h3>
              <p className="mt-1 text-sm text-slate-500">{s.text}</p>
            </div>
          ))}
        </div>
        <div className="mt-12 rounded-3xl bg-gradient-to-r from-brand-600 to-sky-500 p-8 text-center text-white shadow-xl shadow-violet-200 sm:p-12">
          <h2 className="text-2xl font-bold sm:text-3xl">Ready to find your next favourite?</h2>
          <p className="mt-2 text-white/85">It takes less than two minutes to set up your taste profile.</p>
          <Link to={primary.to} className="btn mt-6 bg-white px-6 py-3 text-base text-brand-700 hover:bg-lavender-100">
            {primary.label} <ArrowRight size={18} />
          </Link>
        </div>
      </section>

      <footer className="pb-8 text-center text-sm text-slate-400">HobbyBot · BTech AI & DS mini project</footer>
    </div>
  )
}
