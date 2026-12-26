import { Text } from '@mantine/core'
import { useDebouncedValue } from '@mantine/hooks'
import { Spotlight, spotlight } from '@mantine/spotlight'
import '@mantine/spotlight/styles.css'
import { IconSearch, IconUser, type Icon } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from './api'
import { money } from './format'
import { useSession } from './session'
import type { MemberRow, Page } from './types'

const plain = (text: string) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

/** What to say of a member in one line: at the front desk the question is almost always if they can come in. */
const status = (m: MemberRow) => (m.status === 'inactive' ? 'de baja' : m.access.allowed ? 'puede ingresar'
  : Number(m.debt) > 0 ? `debe ${money(m.debt)}` : m.access.blocks[0]?.toLowerCase())

/** Finds a member or a page from anywhere, with the mouse or with Ctrl+K. */
export default function Search({ pages }: { pages: { to: string; label: string; icon: Icon }[] }) {
  const { can } = useSession()
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [debounced] = useDebouncedValue(query.trim(), 200)
  const searches = can('members.read') && debounced.length >= 2
  const members = useQuery({
    queryKey: ['member-search', debounced], enabled: searches,
    queryFn: () => api.get<Page<MemberRow>>('/members', { q: debounced, limit: 7 }),
  })
  const found = pages.filter((p) => plain(p.label).includes(plain(query.trim())))
  const people = searches ? members.data?.items ?? [] : []
  return (
    <>
      <button type="button" className="search-box" onClick={spotlight.open} aria-label="Buscar">
        <IconSearch size={18} />
        <Text span size="sm" truncate visibleFrom="sm" style={{ flex: 1, textAlign: 'left' }}>{can('members.read') ? 'Buscar un socio o una pantalla' : 'Buscar una pantalla'}</Text>
        <Text span size="xs" visibleFrom="md">Ctrl K</Text>
      </button>
      <Spotlight.Root query={query} onQueryChange={setQuery} shortcut={['mod + K']} clearQueryOnClose scrollable maxHeight={440}>
        <Spotlight.Search placeholder={can('members.read') ? 'Apellido, nombre, DNI o pantalla' : 'Pantalla'} leftSection={<IconSearch size={19} />}
          onKeyDown={(e) => {
            // The people arrive after the last key: without this, Enter does nothing until an arrow picks one.
            const options = [...document.querySelectorAll<HTMLElement>('.mantine-Spotlight-action')]
            if (e.key === 'Enter' && !options.some((o) => 'selected' in o.dataset)) options[0]?.click()
          }} />
        <Spotlight.ActionsList>
          {people.length > 0 && (
            <Spotlight.ActionsGroup label="Socios">
              {people.map((m) => (
                <Spotlight.Action key={m.id} label={`${m.last_name}, ${m.first_name}`} description={`DNI ${m.dni}, ${m.activity} en ${m.branch}, ${status(m)}`}
                  leftSection={<IconUser size={20} />} onClick={() => navigate(`/socios/${m.id}`)} />
              ))}
            </Spotlight.ActionsGroup>
          )}
          {found.length > 0 && (
            <Spotlight.ActionsGroup label="Pantallas">
              {found.map(({ to, label, icon: Mark }) => <Spotlight.Action key={to} label={label} leftSection={<Mark size={20} />} onClick={() => navigate(to)} />)}
            </Spotlight.ActionsGroup>
          )}
          {!people.length && !found.length && <Spotlight.Empty>{members.isFetching ? 'Buscando…' : 'No hay nada con ese nombre'}</Spotlight.Empty>}
        </Spotlight.ActionsList>
      </Spotlight.Root>
    </>
  )
}
