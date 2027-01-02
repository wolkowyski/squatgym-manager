import { Badge, Button, Group, Select, Stack, Table, Text, Textarea, Title, type SelectProps } from '@mantine/core'
import { useDebouncedValue } from '@mantine/hooks'
import { modals } from '@mantine/modals'
import { notifications } from '@mantine/notifications'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { api } from './api'
import { useSession } from './session'
import type { AccountState, MemberRow, Page } from './types'

/** The last word goes apart: the design of HexaCode gives it another color. */
export function TwoTone({ children }: { children: string }) {
  const cut = children.lastIndexOf(' ') + 1
  return <>{children.slice(0, cut)}<span className={cut ? 'title-accent' : undefined}>{children.slice(cut)}</span></>
}

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <Group justify="space-between" align="flex-end" mb="lg" wrap="wrap">
      <Stack gap={2}>
        <Title order={1}><TwoTone>{title}</TwoTone></Title>
        {description && <Text c="dimmed" maw={680} className="sentence">{description}</Text>}
      </Stack>
      {actions && <Group gap="sm">{actions}</Group>}
    </Group>
  )
}

/** A table that turns into cards on a phone (see .cards in global.css). Each cell takes the title of its column, so
 * the pages write the table once. */
export function CardTable({ children }: { children: ReactNode }) {
  const table = useRef<HTMLTableElement>(null)
  useEffect(() => {
    const titles = [...table.current!.querySelectorAll('thead th')].map((th) => th.textContent ?? '')
    table.current!.querySelectorAll('tbody tr').forEach((row) => [...row.children].forEach((cell, i) => { if (titles[i]) (cell as HTMLElement).dataset.label = titles[i] }))
  })
  return <Table ref={table} className="cards">{children}</Table>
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

interface Question { title: string; label: string; confirm: string; hint?: string; danger?: boolean; optional?: boolean }

function TextForm({ question: q, onConfirm }: { question: Question; onConfirm: (text: string) => void }) {
  const [text, setText] = useState('')
  return (
    <Stack>
      {q.hint && <Text size="sm">{q.hint}</Text>}
      <Textarea data-autofocus label={q.label} required={!q.optional} value={text} onChange={(e) => setText(e.currentTarget.value)} />
      <Group justify="flex-end">
        <Button variant="default" onClick={() => modals.closeAll()}>Volver</Button>
        <Button color={q.danger ? 'red' : undefined} disabled={!q.optional && text.trim().length < 3}
          onClick={() => { modals.closeAll(); onConfirm(text.trim()) }}>{q.confirm}</Button>
      </Group>
    </Stack>
  )
}

/** Asks for a reason or a note before an action that keeps it. */
export function askText(question: Question, onConfirm: (text: string) => void) {
  modals.open({ title: question.title, children: <TextForm question={question} onConfirm={onConfirm} /> })
}

export function BranchSelect(props: Omit<SelectProps, 'data'> & { allowAll?: boolean }) {
  const { branches } = useSession()
  const { allowAll, ...rest } = props
  const data = [...(allowAll ? [{ value: '', label: 'Todas las sucursales' }] : []),
    ...branches.map((b) => ({ value: String(b.id), label: b.name }))]
  return <Select data={data} allowDeselect={false} aria-label={rest.label ? undefined : 'Sucursal'} {...rest} />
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
