import { useState } from 'react'
import { favoritesApi, feedbackApi, libraryApi } from '../api'
import { errorMessage } from '../api/client'
import { useToast } from '../context/ToastContext'
import { categoryInfo } from '../utils/categories'

// Library titles get a catalog id on their first like / rating / watched mark. One request per title,
// even if several buttons are clicked quickly.
const linking = new Map()
function catalogId(item) {
  if (item.id > 0) return Promise.resolve(item.id)
  if (!linking.has(item.library_id)) {
    const request = libraryApi.content(item.library_id).then((linked) => linked.id)
    request.catch(() => linking.delete(item.library_id))
    linking.set(item.library_id, request)
  }
  return linking.get(item.library_id)
}

/**
 * Like / dislike / favourite / consumed / rating actions for one item.
 * Updates the UI immediately, saves to the server, and rolls back if saving fails.
 * Fires a 'hobbybot:feedback' event so pages can offer to refresh recommendations.
 */
export default function useItemActions(item, onUpdate) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const status = item.status || {}

  async function apply(nextStatus, request, successMessage) {
    const previous = item
    onUpdate?.({ ...item, status: { ...status, ...nextStatus } })
    setBusy(true)
    try {
      const id = await catalogId(item)
      const saved = await request(id)
      onUpdate?.({ ...item, id, status: saved })
      if (successMessage) toast(successMessage)
      window.dispatchEvent(new CustomEvent('hobbybot:feedback', { detail: { id } }))
    } catch (error) {
      onUpdate?.(previous)
      toast(errorMessage(error), 'error')
    } finally {
      setBusy(false)
    }
  }

  const consumedWord = categoryInfo(item.category).consumed.toLowerCase()

  return {
    busy,
    toggleLike: () => {
      const reaction = status.reaction === 'like' ? null : 'like'
      apply({ reaction }, (id) => feedbackApi.set(id, { reaction }), reaction ? `Liked “${item.title}”` : null)
    },
    toggleDislike: () => {
      const reaction = status.reaction === 'dislike' ? null : 'dislike'
      apply({ reaction }, (id) => feedbackApi.set(id, { reaction }),
        reaction ? 'Got it — we\'ll show fewer things like this' : null)
    },
    toggleFavorite: () => {
      const favorite = !status.favorite
      apply({ favorite }, (id) => (favorite ? favoritesApi.add(id) : favoritesApi.remove(id)),
        favorite ? 'Saved to favorites' : 'Removed from favorites')
    },
    toggleConsumed: () => {
      const consumed = !status.consumed
      apply({ consumed }, (id) => feedbackApi.set(id, { consumed }), consumed ? `Marked as ${consumedWord}` : null)
    },
    rate: (rating) => {
      apply({ rating }, (id) => feedbackApi.set(id, { rating }), rating ? `Rated ${rating}★` : 'Rating cleared')
    },
  }
}
