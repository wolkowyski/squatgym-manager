import { Anchor, Button, Group, Paper, SegmentedControl, Select, Stack, Text } from '@mantine/core'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Empty, PageHeader, useAction } from '../components'
import { fdatetime } from '../format'
import { useSession } from '../session'
import type { Notification } from '../types'

/** What each kind of notice is about. */
const TOPIC: Record<string, string> = {
  fee_due: 'Cuotas', fee_overdue: 'Cuotas', certificate: 'Certificados y salud', health_declaration: 'Certificados y salud', absence: 'Inasistencias',
  low_stock: 'Stock', expiring_product: 'Stock', stock_difference: 'Stock', warranty: 'Máquinas', service: 'Máquinas', recurring_incidents: 'Máquinas', incident: 'Máquinas',
  class_cancelled: 'Clases', class_changed: 'Clases', class_reassigned: 'Clases', shift_change: 'Turnos y tareas', task: 'Turnos y tareas', logbook: 'Novedades', message: 'Mensajes',
}
const topicOf = (n: Notification) => TOPIC[n.kind] ?? 'Otros'

/** RU11: every notice and automatic alert addressed to the user or their role, by state and by topic (prototype 2026). */
export default function NotificationsPage() {
  const { me, can } = useSession()
  const [state, setState] = useState('all')
  const [topic, setTopic] = useState<string | null>(null)
  const notes = useQuery({ queryKey: ['notifications', 'all'], queryFn: () => api.get<Notification[]>('/notifications', { limit: 200 }) })
  const read = useAction((id: number) => api.post(`/notifications/${id}/read`), { invalidate: [['notifications']] })
  const readAll = useAction(() => api.post('/notifications/read-all'), { invalidate: [['notifications']] })
  const all = notes.data ?? [], unread = all.filter((n) => !n.read).length
  const shown = all.filter((n) => (state === 'all' || n.read === (state === 'read')) && (!topic || topicOf(n) === topic))
  return (
    <>
      <PageHeader title="Avisos" description={me.role === 'member'
        ? 'Tus cuotas, la declaración de salud y los cambios en tus clases. Desde «Mi cuenta» elegís cómo recibirlos.'
        : 'Alertas automáticas (cuotas, certificados, stock, máquinas) y novedades de clases, turnos y tareas.'}
        actions={(
          <>
            <Button variant="default" onClick={() => readAll.mutate(undefined)} disabled={!unread}>Marcar todos como leídos</Button>
            {can('messages.send') && <Button component={Link} to="/mensajes?canal=system">Escribir un aviso</Button>}
          </>
        )} />
      <Group mb="md">
        <SegmentedControl value={state} onChange={setState} aria-label="Estado"
          data={[{ value: 'all', label: 'Todos' }, { value: 'unread', label: `Sin leer (${unread})` }, { value: 'read', label: 'Leídos' }]} />
        <Select placeholder="Todos los temas" aria-label="Tema" clearable value={topic} onChange={setTopic} w={220} data={[...new Set(all.map(topicOf))].sort()} />
      </Group>
      <Paper>
        <Stack gap={0}>
          {shown.map((n) => (
            <Group key={n.id} justify="space-between" wrap="nowrap" align="flex-start" px="md" py={10} style={{ borderBottom: '1px solid var(--line)', borderLeft: n.read ? '4px solid transparent' : '4px solid var(--accent)' }}>
              <div>
                {n.link ? <Anchor component={Link} to={n.link} fw={n.read ? 400 : 600} onClick={() => !n.read && read.mutate(n.id)}>{n.title}</Anchor> : <Text fw={n.read ? 400 : 600}>{n.title}</Text>}
                {n.body && <Text size="sm">{n.body}</Text>}
                <Text size="xs" c="dimmed">{topicOf(n)}, {fdatetime(n.created_at)}</Text>
              </div>
              {!n.read && <Button size="compact-sm" variant="subtle" style={{ flexShrink: 0 }} aria-label={`Marcar como leído: ${n.title}`} onClick={() => read.mutate(n.id)}>Leído</Button>}
            </Group>
          ))}
        </Stack>
        {notes.isSuccess && shown.length === 0 && <Empty>{all.length ? 'No hay avisos con esos filtros.' : 'No hay avisos.'}</Empty>}
      </Paper>
    </>
  )
}
