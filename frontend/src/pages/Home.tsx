import { Anchor, Badge, Grid, Group, Paper, SegmentedControl, SimpleGrid, Stack, Table, Text, Title } from '@mantine/core'
import { BarChart, LineChart } from '@mantine/charts'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Empty, PageHeader } from '../components'
import { fdate, fdatetime, ftime, isoDay, money } from '../format'
import { useSession } from '../session'
import { activityColor, branchColor } from '../theme'
import type { BranchKpis, ClassInfo, Dashboard, Notification, Task } from '../types'

const RANGES: Record<string, number> = { '7': 7, '30': 30, '90': 90 }

/** RU13: indicators of both branches side by side (one column per branch). */
function Comparison({ branches }: { branches: BranchKpis[] }) {
  const rows: { label: string; value: (b: BranchKpis) => string; bad?: (b: BranchKpis) => boolean }[] = [
    { label: 'Socios activos', value: (b) => String(b.active_members) },
    { label: 'Con cuota vencida', value: (b) => `${b.overdue_members} (${b.overdue_rate} %)`, bad: (b) => b.overdue_rate > 15 },
    { label: 'Cobrado en cuotas', value: (b) => money(b.fee_income) },
    { label: 'Ventas del kiosco', value: (b) => money(b.sales_income) },
    { label: 'Ingresos al gimnasio', value: (b) => String(b.checkins) },
    { label: 'Ingresos bloqueados', value: (b) => String(b.blocked_checkins), bad: (b) => b.blocked_checkins > 0 },
    { label: 'Ocupación de clases', value: (b) => `${b.class_occupancy} %` },
    { label: 'Incidencias abiertas', value: (b) => String(b.open_incidents), bad: (b) => b.open_incidents > 0 },
    { label: 'Máquinas sin funcionar', value: (b) => String(b.machines_out_of_service), bad: (b) => b.machines_out_of_service > 0 },
  ]
  return (
    <Paper withBorder>
      <Table striped={false} highlightOnHover={false} verticalSpacing="sm" horizontalSpacing="lg">
        <Table.Thead>
          <Table.Tr>
            <Table.Th />
            {branches.map((b) => (
              <Table.Th key={b.branch_id} ta="right" style={{ borderTop: `4px solid ${branchColor(b.branch_id)}` }}>
                <Text className="display" fz={26}>{b.branch}</Text>
              </Table.Th>
            ))}
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {rows.map((row) => (
            <Table.Tr key={row.label}>
              <Table.Td c="dimmed">{row.label}</Table.Td>
              {branches.map((b) => (
                <Table.Td key={b.branch_id} ta="right" className="num display" fz={24}
                  c={row.bad?.(b) ? 'plate.7' : undefined}>{row.value(b)}</Table.Td>
              ))}
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Paper>
  )
}

function ManagementDashboard() {
  const [range, setRange] = useState('30')
  const until = dayjs()
  const since = until.subtract(RANGES[range] - 1, 'day')
  const data = useQuery({
    queryKey: ['dashboard', range],
    queryFn: () => api.get<Dashboard>('/reports/dashboard', { since: isoDay(since), until: isoDay(until) }),
  })
  const d = data.data
  const branchNames = d?.branches.map((b) => b.branch) ?? []
  return (
    <>
      <PageHeader title="Panel de gestión" description={`Del ${since.format('DD/MM')} al ${until.format('DD/MM/YYYY')}`}
        actions={<SegmentedControl value={range} onChange={setRange}
          data={[{ value: '7', label: '7 días' }, { value: '30', label: '30 días' }, { value: '90', label: '90 días' }]} />} />
      {d && (
        <Stack gap="lg">
          <Comparison branches={d.branches} />
          <Grid>
            <Grid.Col span={{ base: 12, lg: 7 }}>
              <Paper withBorder p="md">
                <Text fw={600} mb="sm">Ingresos por día</Text>
                <LineChart h={240} data={d.daily_checkins.map((r) => ({ ...r, day: dayjs(String(r.day)).format('DD/MM') }))}
                  dataKey="day" curveType="monotone" withDots={false} tickLine="none"
                  series={d.branches.map((b) => ({ name: b.branch, color: branchColor(b.branch_id) }))} />
              </Paper>
            </Grid.Col>
            <Grid.Col span={{ base: 12, lg: 5 }}>
              <Paper withBorder p="md">
                <Text fw={600} mb="sm">Recaudación de los últimos meses</Text>
                <BarChart h={240} data={d.income_by_month} dataKey="period" tickLine="none"
                  valueFormatter={(v) => money(v)} withLegend
                  series={[{ name: 'fees', label: 'Cuotas', color: 'iron.8' }, { name: 'sales', label: 'Kiosco', color: 'plate.7' }]} />
              </Paper>
            </Grid.Col>
            <Grid.Col span={{ base: 12, md: 6 }}>
              <Paper withBorder p="md">
                <Text fw={600} mb="sm">Socios activos por actividad{branchNames.length > 1 ? '' : ` en ${branchNames[0]}`}</Text>
                <Stack gap={8}>
                  {d.members_by_activity.map((a) => {
                    const max = Math.max(...d.members_by_activity.map((x) => x.members))
                    return (
                      <Group key={a.activity} gap="sm" wrap="nowrap">
                        <Text w={110} size="sm">{a.activity}</Text>
                        <div style={{ flex: 1, background: '#eef0f3', borderRadius: 3 }}>
                          <div style={{ width: `${(a.members / max) * 100}%`, height: 14, borderRadius: 3,
                            background: activityColor[a.activity] ?? '#788497' }} />
                        </div>
                        <Text w={32} ta="right" className="num" size="sm">{a.members}</Text>
                      </Group>
                    )
                  })}
                </Stack>
              </Paper>
            </Grid.Col>
            <Grid.Col span={{ base: 12, md: 6 }}>
              <Paper withBorder p="md">
                <Text fw={600} mb="sm">Lo más vendido en el kiosco</Text>
                <Table>
                  <Table.Tbody>
                    {d.top_products.map((p) => (
                      <Table.Tr key={p.product}>
                        <Table.Td>{p.product}</Table.Td>
                        <Table.Td ta="right" className="num">{p.units} u.</Table.Td>
                        <Table.Td ta="right" className="num">{money(p.income)}</Table.Td>
                      </Table.Tr>
                    ))}
                  </Table.Tbody>
                </Table>
              </Paper>
            </Grid.Col>
          </Grid>
        </Stack>
      )}
    </>
  )
}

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
  return can('reports.read') ? <ManagementDashboard /> : <MyDay />
}
