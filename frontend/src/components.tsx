import { Badge, Group, Select, Stack, Text, Title, type SelectProps } from '@mantine/core'
import { useDebouncedValue } from '@mantine/hooks'
import { notifications } from '@mantine/notifications'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { api } from './api'
import { useSession } from './session'
import { branchColor } from './theme'
import type { AccountState, MemberRow, Page } from './types'

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <Group justify="space-between" align="flex-end" mb="lg" wrap="wrap">
      <Stack gap={2}>
        <Title order={1}>{title}</Title>
        {description && <Text c="dimmed" maw={680}>{description}</Text>}
      </Stack>
      {actions && <Group gap="sm">{actions}</Group>}
    </Group>
  )
}

/** A small colored plate that marks the branch. */
export function BranchTag({ id, name }: { id: number; name: string }) {
  return (
    <Badge variant="light" radius="xl" color={branchColor(id)} styles={{ root: { textTransform: 'none' } }}>
      {name}
    </Badge>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <Text c="dimmed" ta="center" py="xl">{children}</Text>
}

/** Runs a request, shows a success or error toast and refreshes the given queries. */
export function useAction<TVars, TResult>(fn: (vars: TVars) => Promise<TResult>, options: {
  success?: string | ((result: TResult) => string)
  invalidate?: string[][]
  onSuccess?: (result: TResult) => void
} = {}) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (result) => {
      options.invalidate?.forEach((key) => queryClient.invalidateQueries({ queryKey: key }))
      const message = typeof options.success === 'function' ? options.success(result) : options.success
      if (message) notifications.show({ color: 'green', message })
      options.onSuccess?.(result)
    },
    onError: (error: Error) => notifications.show({ color: 'red', title: 'No se pudo completar', message: error.message }),
  })
}

export function BranchSelect(props: Omit<SelectProps, 'data'> & { allowAll?: boolean }) {
  const { branches } = useSession()
  const { allowAll, ...rest } = props
  const data = [...(allowAll ? [{ value: '', label: 'Todas las sucursales' }] : []),
    ...branches.map((b) => ({ value: String(b.id), label: b.name }))]
  return <Select data={data} allowDeselect={false} {...rest} />
}

/** Searches members by name or DNI. */
export function MemberPicker({ value, onChange, label = 'Socio', ...props }: {
  value: number | null
  onChange: (id: number | null, row?: MemberRow) => void
  label?: string
} & Omit<SelectProps, 'value' | 'onChange' | 'data'>) {
  const [search, setSearch] = useState('')
  const [debounced] = useDebouncedValue(search, 300)
  const result = useQuery({
    queryKey: ['member-search', debounced],
    queryFn: () => api.get<Page<MemberRow>>('/members', { q: debounced, limit: 15 }),
    enabled: debounced.trim().length >= 2,
  })
  const [chosen, setChosen] = useState<MemberRow | undefined>()
  const rows = result.data?.items ?? []
  const options = [...(chosen && !rows.some((r) => r.id === chosen.id) ? [chosen] : []), ...rows]
  return (
    <Select
      label={label}
      placeholder="Buscá por apellido, nombre o DNI"
      searchable
      clearable
      searchValue={search}
      onSearchChange={setSearch}
      filter={({ options: o }) => o}
      nothingFoundMessage={debounced.length >= 2 ? 'No hay socios con ese dato' : 'Escribí al menos 2 letras'}
      data={options.map((r) => ({ value: String(r.id), label: `${r.last_name}, ${r.first_name} (DNI ${r.dni})` }))}
      value={value ? String(value) : null}
      onChange={(v) => {
        const row = options.find((r) => String(r.id) === v)
        setChosen(row)
        onChange(v ? Number(v) : null, row)
      }}
      {...props}
    />
  )
}

/** State of the account (final 2026 design): "Al día" or "Moroso". A member in arrears who
 * can still come in (grace days) shows in yellow; one whose entry is blocked, in red. */
export function AccountStateBadge({ state, size = 'md' }: { state: Pick<AccountState, 'name' | 'allows_entry'>; size?: 'sm' | 'md' | 'lg' }) {
  const graced = state.name === 'Moroso' && state.allows_entry
  const color = state.name === 'Al día' ? 'green' : graced ? 'yellow' : 'red'
  return (
    <Badge size={size} variant={graced ? 'filled' : 'light'} color={color} c={graced ? 'dark' : undefined}>
      {state.name}{state.name === 'Moroso' && !state.allows_entry ? ', sin ingreso' : ''}
    </Badge>
  )
}
