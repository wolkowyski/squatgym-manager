import { Anchor, Badge, Group, Paper, SimpleGrid, Stack, Text, Title } from '@mantine/core'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { lazy } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Empty, PageHeader } from '../components'
import { fdate, fdatetime, ftime, isoDay } from '../format'
import { useSession } from '../session'
import type { ClassInfo, Notification, Task } from '../types'

const Dashboard = lazy(() => import('./Dashboard'))

/** Start page for the staff that does not manage: tasks, today's classes and alerts. */
function MyDay() {
  const { me, can } = useSession()
  const tasks = useQuery({ queryKey: ['tasks', 'mine'], queryFn: () => api.get<Task[]>('/tasks', { status: 'pending' }) })
  const notes = useQuery({ queryKey: ['notifications'], queryFn: () => api.get<Notification[]>('/notifications', { limit: 30 }) })
  const classes = useQuery({
    queryKey: ['classes', 'mine-today'],
    queryFn: () => api.get<ClassInfo[]>('/classes', { mine: true, since: isoDay(new Date()), until: isoDay(dayjs().add(6, 'day').toDate()) }),
    enabled: me.role === 'teacher',
  })
  const first = me.full_name.split(' ')[0]
  return (
    <>
      <PageHeader title={`Hola, ${first}`} description={dayjs().format('dddd D [de] MMMM')} />
      <SimpleGrid cols={{ base: 1, md: 2 }} spacing="lg">
        {me.role === 'teacher' && (
          <Paper withBorder p="md">
            <Title order={3} mb="sm">Tus clases de esta semana</Title>
            {(classes.data ?? []).length === 0 && <Empty>No tenés clases asignadas esta semana.</Empty>}
            <Stack gap={6}>
              {(classes.data ?? []).map((c) => (
                <Group key={c.id} justify="space-between">
                  <Anchor component={Link} to={`/clases/${c.id}`}>{c.activity.name}, {dayjs(c.day).format('dddd D')} a las {ftime(c.start_time)}</Anchor>
                  {c.status === 'cancelled' ? <Badge color="red">Cancelada</Badge> : <Text size="sm" c="dimmed">{c.enrolled}/{c.capacity}</Text>}
                </Group>
              ))}
            </Stack>
          </Paper>
        )}
        <Paper withBorder p="md">
          <Title order={3} mb="sm">Tus tareas pendientes</Title>
          {(tasks.data ?? []).length === 0 && <Empty>No tenés tareas pendientes.</Empty>}
          <Stack gap={6}>
            {(tasks.data ?? []).map((t) => (
              <Group key={t.id} justify="space-between">
                <Anchor component={Link} to="/tareas">{t.title}</Anchor>
                <Text size="sm" c="dimmed">{t.due_on ? `vence ${fdate(t.due_on)}` : ''}</Text>
              </Group>
            ))}
          </Stack>
        </Paper>
        <Paper withBorder p="md">
          <Title order={3} mb="sm">Avisos</Title>
          {(notes.data ?? []).length === 0 && <Empty>Sin avisos por ahora.</Empty>}
          <Stack gap={8}>
            {(notes.data ?? []).slice(0, 8).map((n) => (
              <div key={n.id}>
                {n.link ? <Anchor component={Link} to={n.link} fw={n.read ? 400 : 600}>{n.title}</Anchor>
                  : <Text fw={n.read ? 400 : 600}>{n.title}</Text>}
                <Text size="xs" c="dimmed">{fdatetime(n.created_at)}</Text>
              </div>
            ))}
          </Stack>
        </Paper>
        {can('checkins.write') && (
          <Paper withBorder p="md" bg="iron.9" c="white">
            <Title order={3} mb="xs">Control de ingreso</Title>
            <Text mb="md" c="#c6cbd3">Ingresá el DNI del socio para ver si tiene la cuota y el certificado al día.</Text>
            <Anchor component={Link} to="/ingreso" c="white" fw={600} underline="always">Ir a la pantalla de ingreso</Anchor>
          </Paper>
        )}
      </SimpleGrid>
    </>
  )
}

export default function Home() {
  const { can } = useSession()
  return can('reports.read') ? <Dashboard /> : <MyDay />
}
