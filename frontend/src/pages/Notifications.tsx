import { Anchor, Button, Paper, Stack, Text } from '@mantine/core'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Empty, PageHeader, useAction } from '../components'
import { fdatetime } from '../format'
import { useSession } from '../session'
import type { Notification } from '../types'

/** RU11: every notice and automatic alert addressed to the user or their role. */
export default function NotificationsPage() {
  const { me } = useSession()
  const notes = useQuery({ queryKey: ['notifications', 'all'], queryFn: () => api.get<Notification[]>('/notifications', { limit: 200 }) })
  const readAll = useAction(() => api.post('/notifications/read-all'), { invalidate: [['notifications']] })
  return (
    <>
      <PageHeader title="Avisos" description={me.role === 'member'
        ? 'Tus cuotas, la declaración de salud y los cambios en tus clases. Desde «Mi cuenta» elegís cómo recibirlos.'
        : 'Alertas automáticas (cuotas, certificados, stock, máquinas) y novedades de clases, turnos y tareas.'}
        actions={<Button variant="default" onClick={() => readAll.mutate(undefined)}>Marcar todos como leídos</Button>} />
      <Paper withBorder>
        <Stack gap={0}>
          {(notes.data ?? []).map((n) => (
            <div key={n.id} style={{ padding: '10px 16px', borderBottom: '1px solid #eef0f3', borderLeft: n.read ? '4px solid transparent' : '4px solid #C8102E' }}>
              {n.link ? <Anchor component={Link} to={n.link} fw={n.read ? 400 : 600}>{n.title}</Anchor> : <Text fw={n.read ? 400 : 600}>{n.title}</Text>}
              {n.body && <Text size="sm">{n.body}</Text>}
              <Text size="xs" c="dimmed">{fdatetime(n.created_at)}</Text>
            </div>
          ))}
        </Stack>
        {notes.data?.length === 0 && <Empty>No hay avisos.</Empty>}
      </Paper>
    </>
  )
}
