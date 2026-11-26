import api from './client'

// Every backend endpoint the frontend uses, in one place.

export const authApi = {
  register: (data) => api.post('/auth/register', data).then((r) => r.data),
  login: (data) => api.post('/auth/login', data).then((r) => r.data),
  me: () => api.get('/auth/me').then((r) => r.data),
  updateAccount: (data) => api.put('/account', data).then((r) => r.data),
  changePassword: (data) => api.put('/account/password', data),
  deleteAccount: (password) => api.delete('/account', { data: { password } }),
}

export const profileApi = {
  get: () => api.get('/profile').then((r) => r.data),
  update: (data) => api.put('/profile', data).then((r) => r.data),
}

export const interestsApi = {
  list: (category) => api.get('/interests', { params: { category } }).then((r) => r.data),
  add: (data) => api.post('/interests', data).then((r) => r.data),
  update: (id, data) => api.put(`/interests/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/interests/${id}`),
  /** Add a search result: { key } for an outside result or { content_id } for a catalog item. */
  select: (data) => api.post('/interests/select', data).then((r) => r.data),
}

export const searchApi = {
  /** Autocomplete search. Pass an AbortSignal so outdated keystroke requests are cancelled. */
  search: (category, q, signal, external = true) =>
    api.get('/search', { params: { category, q, external }, signal }).then((r) => r.data),
  showcase: () => api.get('/content-showcase').then((r) => r.data),
}

export const contentApi = {
  list: (params) => api.get('/content', { params }).then((r) => r.data),
  genres: (category) => api.get('/content/genres', { params: { category } }).then((r) => r.data),
  detail: (id) => api.get(`/content/${id}`).then((r) => r.data),
}

export const feedbackApi = {
  set: (contentId, data) => api.put(`/feedback/${contentId}`, data).then((r) => r.data),
  list: (kind = 'all') => api.get('/feedback', { params: { kind } }).then((r) => r.data),
  reset: () => api.delete('/feedback'),
}

export const favoritesApi = {
  list: (category) => api.get('/favorites', { params: { category } }).then((r) => r.data),
  add: (contentId) => api.post(`/favorites/${contentId}`).then((r) => r.data),
  remove: (contentId) => api.delete(`/favorites/${contentId}`).then((r) => r.data),
}

export const recommendationsApi = {
  list: (category, limit = 12) => api.get('/recommendations', { params: { category, limit } }).then((r) => r.data),
  cross: (limit = 12) => api.get('/recommendations/cross-category', { params: { limit } }).then((r) => r.data),
  discover: (limit = 12) => api.get('/recommendations/discover', { params: { limit } }).then((r) => r.data),
  dashboard: () => api.get('/recommendations/dashboard').then((r) => r.data),
}

export const chatApi = {
  send: (message) => api.post('/chat', { message }).then((r) => r.data),
}

export const libraryApi = {
  /** Filtered, sorted page of the Library. `params.genre` may be a list (sent as genre=a&genre=b). */
  browse: (kind, params, signal) =>
    api.get(`/library/${kind}`, { params, signal, paramsSerializer: { indexes: null } }).then((r) => r.data),
  facets: (kind) => api.get(`/library/${kind}/facets`).then((r) => r.data),
  item: (id) => api.get(`/library/item/${id}`).then((r) => r.data),
  add: (id, rating) => api.post(`/library/item/${id}/add`, { rating }).then((r) => r.data),
  /** Give a library title a catalog id so it can be liked / rated / favourited / marked watched. */
  content: (id) => api.post(`/library/item/${id}/content`).then((r) => r.data),
  status: () => api.get('/library/status').then((r) => r.data),
}
