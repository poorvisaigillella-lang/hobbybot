import { useEffect, useRef, useState } from 'react'
import { Bot, Lightbulb, Send, Trash2 } from 'lucide-react'
import { chatApi } from '../api'
import { errorMessage } from '../api/client'
import Cover from '../components/Cover'
import ItemModal from '../components/ItemModal'
import { useAuth } from '../context/AuthContext'
import { categoryInfo } from '../utils/categories'

const STARTERS = [
  'Recommend a movie similar to Interstellar',
  'Suggest some mystery books',
  'What should I watch this weekend?',
  'Recommend songs based on my music taste',
  'Suggest a new hobby based on my interests',
  'I’m bored, surprise me',
]

function welcome(name) {
  return {
    role: 'bot',
    text: `Hi ${name}! I'm HobbyBot 🤖 Ask me for movies, series, books, music, anime, games or a new hobby — I'll use your saved interests to personalise my answers.`,
    items: [],
    suggestions: STARTERS.slice(0, 4),
  }
}

function TypingDots() {
  return (
    <span className="flex gap-1 px-1 py-1" aria-label="HobbyBot is typing">
      {[0, 1, 2].map((i) => (
        <span key={i} className="h-2 w-2 rounded-full bg-brand-400" style={{ animation: `bounceDot 1.2s ${i * 0.15}s infinite ease-in-out` }} />
      ))}
    </span>
  )
}

export default function Chat() {
  const { user } = useAuth()
  const storageKey = `hobbybot_chat_${user.id}`
  const firstName = user.name.split(' ')[0]
  const [messages, setMessages] = useState(() => {
    try {
      const saved = JSON.parse(sessionStorage.getItem(storageKey))
      if (Array.isArray(saved) && saved.length) return saved
    } catch {
      /* ignore */
    }
    return [welcome(firstName)]
  })
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const [openId, setOpenId] = useState(null)
  const endRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(messages.slice(-40)))
    } catch {
      /* ignore */
    }
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, storageKey])

  const send = async (raw) => {
    const message = raw.trim()
    if (!message || sending) return
    setText('')
    setMessages((m) => [...m, { role: 'user', text: message }])
    setSending(true)
    try {
      const answer = await chatApi.send(message)
      setMessages((m) => [...m, { role: 'bot', text: answer.reply, items: answer.items, suggestions: answer.suggestions }])
    } catch (e) {
      setMessages((m) => [...m, { role: 'bot', text: errorMessage(e), items: [], suggestions: [], error: true }])
    } finally {
      setSending(false)
      inputRef.current?.focus()
    }
  }

  const clear = () => setMessages([welcome(firstName)])
  const lastBot = [...messages].reverse().find((m) => m.role === 'bot')

  return (
    <div className="flex h-[calc(100vh-8rem)] flex-col lg:h-[calc(100vh-4rem)]">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-sky-400 text-white shadow-md shadow-violet-300">
            <Bot size={22} />
          </span>
          <div>
            <h1 className="text-xl font-bold text-slate-800">HobbyBot Chat</h1>
            <p className="text-xs text-slate-500">Personalised with your interests and feedback</p>
          </div>
        </div>
        <button onClick={clear} className="btn-ghost text-sm" title="Clear conversation"><Trash2 size={16} /> Clear</button>
      </div>

      <div className="card flex-1 space-y-4 overflow-y-auto p-4 scrollbar-thin sm:p-5" aria-live="polite">
        {messages.map((m, i) => (
          <div key={i} className={`fade-up flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[90%] sm:max-w-[75%] ${m.role === 'user' ? '' : 'w-full'}`}>
              <div className={`whitespace-pre-line rounded-2xl px-4 py-2.5 text-sm ${
                m.role === 'user' ? 'rounded-br-md bg-brand-600 text-white'
                  : m.error ? 'rounded-bl-md bg-rose-50 text-rose-700' : 'rounded-bl-md bg-lavender-100 text-slate-700'}`}>
                {m.text}
              </div>
              {m.items?.length > 0 && (
                <div className="mt-2 grid gap-2 sm:grid-cols-2">
                  {m.items.map((rec) => {
                    const info = categoryInfo(rec.item.category)
                    return (
                      <button key={rec.item.id} onClick={() => setOpenId(rec.item.id)}
                        className="flex items-center gap-3 rounded-xl bg-white p-2 text-left ring-1 ring-violet-100 transition hover:-translate-y-0.5 hover:shadow-md">
                        <Cover item={rec.item} size="sm" className="h-14 w-14 shrink-0 rounded-lg" />
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-semibold text-slate-800">{rec.item.title}</span>
                          <span className="block text-xs text-slate-500">{info.label}{rec.item.creator ? ` · ${rec.item.creator}` : ''}</span>
                          <span className="mt-0.5 flex items-start gap-1 text-xs text-sky-700">
                            <Lightbulb size={11} className="mt-0.5 shrink-0" /> <span className="line-clamp-2">{rec.reason}</span>
                          </span>
                        </span>
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
          </div>
        ))}
        {sending && (
          <div className="flex justify-start">
            <div className="rounded-2xl rounded-bl-md bg-lavender-100 px-4 py-2.5"><TypingDots /></div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      {lastBot?.suggestions?.length > 0 && !sending && (
        <div className="mt-3 flex gap-2 overflow-x-auto pb-1 scrollbar-thin">
          {lastBot.suggestions.map((s) => (
            <button key={s} onClick={() => send(s)} className="shrink-0 rounded-full bg-white px-3 py-1.5 text-xs font-medium text-brand-700 ring-1 ring-violet-200 hover:bg-lavender-100">
              {s}
            </button>
          ))}
        </div>
      )}

      <form onSubmit={(e) => { e.preventDefault(); send(text) }} className="mt-3 flex gap-2">
        <input ref={inputRef} className="input" placeholder="Ask HobbyBot anything… e.g. “movies like Inception”"
          value={text} onChange={(e) => setText(e.target.value)} maxLength={500} aria-label="Message" autoFocus />
        <button type="submit" className="btn-primary shrink-0 px-5" disabled={!text.trim() || sending} aria-label="Send">
          <Send size={18} />
        </button>
      </form>

      <ItemModal itemId={openId} onClose={() => setOpenId(null)} />
    </div>
  )
}
