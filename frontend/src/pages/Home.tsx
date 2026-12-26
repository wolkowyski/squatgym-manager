import { Anchor, Badge, Box, Button, Group, Paper, SimpleGrid, Stack, Text, Title } from '@mantine/core'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { lazy } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Empty, PageHeader } from '../components'
import { fdate, fdatetime, ftime, isoDay } from '../format'
import Plate from '../Plate'
import { useSession } from '../session'
import { activityColor } from '../theme'
import type { ClassInfo, Notification, Task } from '../types'

const Dashboard = lazy(() => import('./Dashboard'))

/** The classes of today in the branch or, for a teacher, theirs of the week. */
function NextClasses() {
  const { me, branchId } = useSession()
  const isTeacher = me.role === 'teacher'
  const today = isoDay(dayjs())
  const classes = useQuery({
    queryKey: ['classes', isTeacher ? 'mine-week' : 'today', branchId],
    queryFn: () => api.get<ClassInfo[]>('/classes', isTeacher ? { mine: true, since: today, until: isoDay(dayjs().add(6, 'day')) } : { branch_id: branchId, since: today, until: today }),
  })
  return (
    <Paper p="lg">
      <Title order={3} mb="md">{isTeacher ? 'Tus clases de esta semana' : 'Clases de hoy'}</Title>
      {classes.data?.length === 0 && <Empty>{isTeacher ? 'No tenés clases asignadas esta semana.' : 'Hoy no hay clases en esta sucursal.'}</Empty>}
      <Stack gap="sm">
        {(classes.data ?? []).map((c) => (
          <Group key={c.id} wrap="nowrap" gap="md">
            <Plate size={30} color={activityColor(c.activity.name)} ring="var(--mantine-color-body)" />
            <div style={{ flex: 1 }}>
              <Anchor component={Link} to={`/clases/${c.id}`} fw={600} c="var(--ink)">{c.activity.name}, {isTeacher ? `${dayjs(c.day).format('dddd D')} a las ` : ''}{ftime(c.start_time)}</Anchor>
              <Text size="sm" c="var(--muted)">{isTeacher ? c.room : `${c.teacher_name ?? 'Sin profesor'}, ${c.room}`}</Text>
            </div>
            {c.status === 'cancelled' ? <Badge color="red" variant="light">Cancelada</Badge> : <Text className="num">{c.enrolled} de {c.capacity}</Text>}
          </Group>
        ))}
      </Stack>
    </Paper>
  )
}

/** Start page for the staff that does not manage: what there is to do today. */
function MyDay() {
  const { me, can } = useSession()
  const tasks = useQuery({ queryKey: ['tasks', 'mine'], queryFn: () => api.get<Task[]>('/tasks', { status: 'pending' }) })
  const notes = useQuery({ queryKey: ['notifications'], queryFn: () => api.get<Notification[]>('/notifications', { limit: 30 }) })
  const today = isoDay(dayjs())
  return (
    <>
      <PageHeader title={`Hola, ${me.full_name.split(' ')[0]}`} description={dayjs().format('dddd D [de] MMMM')} />
      <SimpleGrid cols={{ base: 1, md: 2 }} spacing="lg">
        {can('checkins.write') && (
          <Paper p="lg" c="#fff" bg={'var(--panel)'}>
            <Group wrap="nowrap" justify="space-between" align="flex-start">
              <div>
                <Title order={3} mb={6}>Control de ingreso</Title>
                <Text mb="lg" c="var(--panel-ink)">Escribí el DNI del socio, o pasá su carnet por el lector, para ver si tiene la cuota y el certificado al día.</Text>
                <Button component={Link} to="/ingreso" size="md">Abrir el control de ingreso</Button>
              </div>
              <Box visibleFrom="xs"><Plate size={92} ring={'var(--panel)'} /></Box>
            </Group>
          </Paper>
        )}
        <NextClasses />
        <Paper p="lg">
          <Title order={3} mb="md">Tus tareas pendientes</Title>
          {tasks.data?.length === 0 && <Empty>No tenés tareas pendientes.</Empty>}
          <Stack gap="sm">
            {(tasks.data ?? []).map((t) => (
              <Group key={t.id} justify="space-between" wrap="nowrap">
                <Anchor component={Link} to="/tareas" fw={600} c="var(--ink)">{t.title}</Anchor>
                <Text size="sm" c={t.due_on && t.due_on < today ? 'var(--bad)' : 'var(--muted)'}>{t.due_on ? `${t.due_on < today ? 'venció' : 'vence'} el ${fdate(t.due_on)}` : ''}</Text>
              </Group>
            ))}
          </Stack>
        </Paper>
        <Paper p="lg">
          <Title order={3} mb="md">Avisos</Title>
          {notes.data?.length === 0 && <Empty>Sin avisos por ahora.</Empty>}
          <Stack gap="sm">
            {(notes.data ?? []).slice(0, 8).map((n) => (
              <div key={n.id}>
                {n.link ? <Anchor component={Link} to={n.link} fw={n.read ? 400 : 600} c="var(--ink)">{n.title}</Anchor>
                  : <Text fw={n.read ? 400 : 600}>{n.title}</Text>}
                <Text size="sm" c="var(--muted)">{fdatetime(n.created_at)}</Text>
              </div>
            ))}
          </Stack>
        </Paper>
      </SimpleGrid>
    </>
  )
}

export default function Home() {
  const { can } = useSession()
  return can('reports.read') ? <Dashboard /> : <MyDay />
}
