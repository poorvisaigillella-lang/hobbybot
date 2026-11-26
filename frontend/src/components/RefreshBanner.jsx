import { RefreshCw } from 'lucide-react'

export default function RefreshBanner({ show, onRefresh }) {
  if (!show) return null
  return (
    <div className="fade-up sticky top-16 z-20 mb-4 flex flex-col gap-2 rounded-2xl bg-sky-50 p-3 text-sm text-sky-800 ring-1 ring-sky-200 sm:flex-row sm:items-center sm:justify-between lg:top-4">
      <span>Thanks for the feedback! HobbyBot has updated your taste profile.</span>
      <button onClick={onRefresh} className="btn bg-sky-600 py-2 text-white hover:bg-sky-700">
        <RefreshCw size={16} /> Refresh recommendations
      </button>
    </div>
  )
}
