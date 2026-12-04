import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, tokenStore } from './api'
import type { Branch, Me } from './types'

interface Session {
  me: Me
  can: (permission: string) => boolean
  branches: Branch[]
  /** Branch the user is working at (front desk, entry control). Saved per browser. */
  branchId: number
  setBranchId: (id: number) => void
  logout: () => void
}

const SessionContext = createContext<Session | null>(null)
const BRANCH_KEY = 'squatgym.branch'

export function useSession(): Session {
  const session = useContext(SessionContext)
  if (!session) throw new Error('useSession outside SessionProvider')
  return session
}

export function SessionProvider({ me, children }: { me: Me; children: ReactNode }) {
  const queryClient = useQueryClient()
  // Members (portal) have no access to the branch list and don't need it.
  const branches = useQuery({ queryKey: ['branches'], queryFn: () => api.get<Branch[]>('/branches'),
    enabled: me.permissions.includes('classes.read') })
  const [branchId, setBranch] = useState<number>(() => Number(localStorage.getItem(BRANCH_KEY)) || me.branch_id || 1)
  const setBranchId = useCallback((id: number) => {
    localStorage.setItem(BRANCH_KEY, String(id))
    setBranch(id)
  }, [])
  const logout = useCallback(() => {
    tokenStore.clear()
    localStorage.removeItem(BRANCH_KEY)
    queryClient.clear()
    window.dispatchEvent(new Event('squatgym:logout'))
  }, [queryClient])
  const value = useMemo<Session>(() => ({
    me, branches: branches.data ?? [], branchId, setBranchId, logout,
    can: (permission) => me.permissions.includes(permission),
  }), [me, branches.data, branchId, setBranchId, logout])
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}

/** Loads the current user when there is a token; `null` means "show the login". */
export function useCurrentUser() {
  const [token, setToken] = useState(tokenStore.get())
  useEffect(() => {
    const onLogout = () => setToken(null)
    window.addEventListener('squatgym:logout', onLogout)
    return () => window.removeEventListener('squatgym:logout', onLogout)
  }, [])
  const me = useQuery({ queryKey: ['me', token], queryFn: () => api.get<Me>('/auth/me'), enabled: !!token, retry: false })
  return {
    me: token ? me.data ?? null : null,
    loading: !!token && me.isLoading,
    onLogin: () => setToken(tokenStore.get()),
  }
}
