import { useCallback, useEffect, useState } from 'react'

/** True after the user gives any feedback on this page, so we can offer to refresh recommendations. */
export default function useFeedbackChanged() {
  const [changed, setChanged] = useState(false)
  useEffect(() => {
    const on = () => setChanged(true)
    window.addEventListener('hobbybot:feedback', on)
    return () => window.removeEventListener('hobbybot:feedback', on)
  }, [])
  const reset = useCallback(() => setChanged(false), [])
  return [changed, reset]
}
