import axios from 'axios'

export const TOKEN_KEY = 'hobbybot_token'

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* storage unavailable (private mode) – session lasts until reload */
  }
}

// One shared axios instance. In development Vite forwards /api to the FastAPI server.
const api = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
})

// Attach the login token to every request.
api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// If the token is rejected (expired / deleted account), log out everywhere.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = error.config?.url || ''
    if (error.response?.status === 401 && !url.startsWith('/auth/login') && !url.startsWith('/auth/register')) {
      window.dispatchEvent(new Event('hobbybot:unauthorized'))
    }
    return Promise.reject(error)
  },
)

/** Turn any API error into one readable sentence. */
export function errorMessage(error, fallback = 'Something went wrong. Please try again.') {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((d) => {
        const field = Array.isArray(d.loc) ? d.loc[d.loc.length - 1] : ''
        const msg = (d.msg || '').replace(/^Value error, /, '')
        if (msg.startsWith('value is not a valid email address')) return 'Please enter a valid email address.'
        return field && typeof field === 'string' && !msg.toLowerCase().includes(field) ? `${field}: ${msg}` : msg
      })
      .join(' ')
  }
  if (error?.code === 'ERR_NETWORK' || !error?.response) {
    return 'Cannot reach the HobbyBot server. Make sure the backend is running.'
  }
  return fallback
}

export default api
