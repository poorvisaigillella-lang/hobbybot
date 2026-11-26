import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { authApi } from '../api'
import { getToken, setToken } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(getToken()))
  const [serverDown, setServerDown] = useState(false)

  const logout = useCallback(() => {
    setToken(null)
    setUser(null)
  }, [])

  // On page load, restore the session from the saved token. Only a real rejection (401) logs the user
  // out; if the server is just unreachable (e.g. restarting), keep the session and retry.
  useEffect(() => {
    if (!getToken()) return
    let cancelled = false
    let timer
    const restore = () => {
      authApi
        .me()
        .then((u) => {
          if (cancelled) return
          setUser(u)
          setServerDown(false)
          setLoading(false)
        })
        .catch((error) => {
          if (cancelled) return
          if (error.response?.status === 401) {
            logout()
            setLoading(false)
          } else {
            setServerDown(true)
            timer = setTimeout(restore, 2000)
          }
        })
    }
    restore()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [logout])

  // Any 401 from the API (expired token) logs the user out.
  useEffect(() => {
    window.addEventListener('hobbybot:unauthorized', logout)
    return () => window.removeEventListener('hobbybot:unauthorized', logout)
  }, [logout])

  const login = useCallback(async (email, password) => {
    const data = await authApi.login({ email, password })
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  const register = useCallback(async (name, email, password) => {
    const data = await authApi.register({ name, email, password })
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  const refreshUser = useCallback(async () => {
    const fresh = await authApi.me()
    setUser(fresh)
    return fresh
  }, [])

  const value = useMemo(
    () => ({ user, setUser, loading, serverDown, login, register, logout, refreshUser }),
    [user, loading, serverDown, login, register, logout, refreshUser],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}
