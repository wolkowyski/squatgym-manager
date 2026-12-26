import { Box, Grid, Group, Paper, SegmentedControl, SimpleGrid, Stack, Table, Text, Tooltip } from '@mantine/core'
import { BarChart, LineChart } from '@mantine/charts'
import '@mantine/charts/styles.css'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { api } from '../api'
import Barbell from '../Barbell'
import { Empty, PageHeader } from '../components'
import { ftime, isoDay, money, percent, pesos, WEEKDAYS } from '../format'
import { activityColor, branchColor, PLATE } from '../theme'
import type { BranchBefore, BranchKpis, Dashboard as Data } from '../types'

const RANGES: Record<string, number> = { '7': 7, '30': 30, '90': 90 }

interface Row {
  label: string
  value: (b: BranchKpis) => string
  bad?: (b: BranchKpis) => boolean
  /** To compare with the period before. `up` says if it is good that it grows. */
  key?: Exclude<keyof BranchBefore, 'branch_id'>
  up?: 'good' | 'bad'
  note?: (b: BranchKpis) => string
}

const ROWS: Row[] = [
  { label: 'Cobrado en cuotas', value: (b) => pesos(b.fee_income), key: 'fee_income', up: 'good' },
  { label: 'Ventas del kiosco', value: (b) => pesos(b.sales_income), key: 'sales_income', up: 'good' },
  { label: 'Ingresos al gimnasio', value: (b) => String(b.checkins), key: 'checkins', up: 'good' },
  { label: 'Ingresos bloqueados', value: (b) => String(b.blocked_checkins), key: 'blocked_checkins', up: 'bad' },
  { label: 'Ocupación de las clases', value: (b) => percent(b.class_occupancy), key: 'class_occupancy', up: 'good' },
  { label: 'Socios con la cuota vencida', value: (b) => `${b.overdue_members} de ${b.active_members}`, note: (b) => percent(b.overdue_rate), bad: (b) => b.overdue_rate > 15 },
  { label: 'Incidencias abiertas', value: (b) => String(b.open_incidents), bad: (b) => b.open_incidents > 0 },
  { label: 'Máquinas sin funcionar', value: (b) => String(b.machines_out_of_service), bad: (b) => b.machines_out_of_service > 0 },
]

function Change({ now, before, up }: { now: number; before: number; up: 'good' | 'bad' }) {
  if (!before) return null
  const change = Math.round(((now - before) / before) * 100)
  const good = change > 0 === (up === 'good')
  return (
    <Tooltip label="Contra el período anterior, de la misma cantidad de días">
      <Text span size="sm" fw={600} className="num" c={change === 0 ? 'var(--muted)' : good ? 'var(--good)' : 'var(--bad)'}>
        {change > 0 ? '▲' : change < 0 ? '▼' : ''} {Math.abs(change)} %
      </Text>
    </Tooltip>
  )
}

/** RU13: indicators of both branches side by side (one column per branch), and how they changed. */
function Comparison({ branches, before }: { branches: BranchKpis[]; before: BranchBefore[] }) {
  return (
    <Paper>
      <Table highlightOnHover={false} verticalSpacing={10} horizontalSpacing="md">
        <Table.Thead>
          <Table.Tr>
            <Table.Th />
            {branches.map((b) => (
              <Table.Th key={b.branch_id} ta="right" style={{ borderTop: `4px solid ${branchColor(b.branch_id)}` }}><Text className="display" fz={26}>{b.branch}</Text></Table.Th>
            ))}
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {ROWS.map(({ label, value, bad, key, up, note }) => (
            <Table.Tr key={label}>
              <Table.Td c="var(--muted)">{label}</Table.Td>
              {branches.map((b) => (
                <Table.Td key={b.branch_id} ta="right">
                  <Text className="num display" fz={24} c={bad?.(b) ? 'var(--bad)' : undefined}>{value(b)}</Text>
                  {note && <Text size="sm" className="num" c="var(--muted)">{note(b)}</Text>}
                  {key && up && <Change now={Number(b[key])} before={Number(before.find((x) => x.branch_id === b.branch_id)?.[key] ?? 0)} up={up} />}
                </Table.Td>
              ))}
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Paper>
  )
}

/** When people come: a square for each hour of the week, stronger the more entries it had. */
function RushHours({ entries }: { entries: Data['hourly_checkins'] }) {
  if (!entries.length) return <Empty>Todavía no hubo ingresos en este período.</Empty>
  const hours = entries.map((e) => e.hour), first = Math.min(...hours), last = Math.max(...hours)
  const peak = entries.reduce((a, b) => (b.entries > a.entries ? b : a))
  const count = new Map(entries.map((e) => [`${e.weekday}-${e.hour}`, e.entries]))
  const range = Array.from({ length: last - first + 1 }, (_, i) => first + i)
  return (
    <>
      <Text size="sm" c="var(--muted)" mb="md">La hora más cargada es el {WEEKDAYS[peak.weekday].toLowerCase()} a las {peak.hour}, con {peak.entries} ingresos en el período.</Text>
      <div style={{ display: 'grid', gridTemplateColumns: `34px repeat(${range.length}, minmax(0, 1fr))`, gap: 3 }}>
        <span />
        {range.map((h) => <Text key={h} fz={11} ta="center" c="var(--muted)" className="num">{h}</Text>)}
        {WEEKDAYS.map((name, weekday) => [
          <Text key={name} fz={12} c="var(--muted)">{name.slice(0, 3)}</Text>,
          ...range.map((h) => {
            const n = count.get(`${weekday}-${h}`) ?? 0
            return (
              <Tooltip key={`${name}${h}`} label={`${name} de ${h} a ${h + 1}: ${n} ingresos`}>
                <div style={{ height: 24, borderRadius: 3, background: n ? `color-mix(in srgb, var(--accent) ${Math.round(14 + (n / peak.entries) * 86)}%, var(--track))` : 'var(--track)' }} />
              </Tooltip>
            )
          }),
        ])}
      </div>
    </>
  )
}

const FEW = 5  // interview 1: an activity needs at least five people to open

/** The classes that fill up and the ones that hardly anybody takes, to move a schedule or open another. */
function Demand({ slots }: { slots: Data['class_demand'] }) {
  if (!slots.length) return <Empty>No hubo clases en este período.</Empty>
  const half = Math.min(4, Math.ceil(slots.length / 2))
  const groups = [['Las que más se llenan', slots.slice(0, half)], ['Las de menos demanda', slots.slice(half).slice(-half).reverse()]] as const
  return (
    <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="xl">
      {groups.map(([title, rows]) => (
        <Stack key={title} gap="sm">
          <Text size="sm" fw={600} c="var(--muted)">{title}</Text>
          {rows.map((s) => {
            const share = Math.round((s.enrolled / s.capacity) * 100)
            return (
              <div key={`${s.branch}${s.activity}${s.weekday}${s.start}`}>
                <Group justify="space-between" wrap="nowrap" gap="xs">
                  <Text fw={600} truncate>{s.activity}</Text>
                  <Text className="num" fw={600}>{share} %</Text>
                </Group>
                <div style={{ height: 6, borderRadius: 3, background: 'var(--track)', margin: '3px 0' }}>
                  <div style={{ width: `${Math.min(100, share)}%`, height: 6, borderRadius: 3, background: activityColor(s.activity) }} />
                </div>
                <Text size="xs" c={s.enrolled < FEW ? 'var(--bad)' : 'var(--muted)'}>
                  {WEEKDAYS[s.weekday]} a las {ftime(s.start)}, {s.branch}{s.enrolled < FEW ? `. Menos de ${FEW} inscriptos` : ''}
                </Text>
              </div>
            )
          })}
        </Stack>
      ))}
    </SimpleGrid>
  )
}

/** RU13: the page of the management. The charts weigh more than the rest of the app, so only this page brings them. */
export default function Dashboard() {
  const [range, setRange] = useState('30')
  const until = dayjs()
  const since = until.subtract(RANGES[range] - 1, 'day')
  const data = useQuery({
    queryKey: ['dashboard', range],
    queryFn: () => api.get<Data>('/reports/dashboard', { since: isoDay(since), until: isoDay(until) }),
  })
  const d = data.data
  const sides = (d?.branches ?? []).map((b) => ({ name: b.branch, plates: d!.members_by_activity.filter((m) => m.branch_id === b.branch_id) }))
  return (
    <>
      <PageHeader title="Panel de gestión" description={`Del ${since.format('D [de] MMMM')} al ${until.format('D [de] MMMM')}`}
        actions={<SegmentedControl value={range} onChange={setRange}
          data={[{ value: '7', label: '7 días' }, { value: '30', label: '30 días' }, { value: '90', label: '90 días' }]} />} />
      {d && (
        <Grid gap="lg">
          <Grid.Col span={{ base: 12, lg: 6 }}>
            <Stack gap="lg">
              <Paper p={{ base: 'md', sm: 'lg' }} bg={'var(--panel)'}>
                <Text fw={600} fz="lg" c="#fff" mb="sm">Socios activos por actividad</Text>
                <Box visibleFrom="sm"><Barbell sides={sides} /></Box>
                <Stack hiddenFrom="sm">{sides.map((s) => <Barbell key={s.name} sides={[s]} />)}</Stack>
                <Group gap="lg" justify="center" mt="md">
                  {[['Musculación', PLATE.red], ['Aeróbicos', PLATE.blue], ['Zumba', PLATE.yellow], ['Cardio', PLATE.green]].map(([name, color]) => (
                    <Group key={name} gap={7}><span style={{ width: 11, height: 11, borderRadius: 3, background: color }} /><Text size="sm" c="var(--panel-ink)">{name}</Text></Group>
                  ))}
                </Group>
              </Paper>
              <Paper p="lg">
                <Text fw={600} fz="lg">A qué hora viene la gente</Text>
                <RushHours entries={d.hourly_checkins} />
              </Paper>
              <Paper p="lg">
                <Text fw={600} fz="lg" mb="md">Ingresos por día</Text>
                <LineChart h={230} data={d.daily_checkins.map((r) => ({ ...r, day: dayjs(String(r.day)).format('DD/MM') }))}
                  dataKey="day" curveType="monotone" withDots={false} tickLine="none" strokeWidth={2.4}
                  series={d.branches.map((b) => ({ name: b.branch, color: branchColor(b.branch_id) }))} />
              </Paper>
              <Paper p="lg">
                <Text fw={600} fz="lg" mb="xs">Lo más vendido en el kiosco</Text>
                <Table>
                  <Table.Tbody>
                    {d.top_products.map((p) => (
                      <Table.Tr key={p.product}>
                        <Table.Td pl={0}>{p.product}</Table.Td>
                        <Table.Td ta="right" className="num">{p.units} u.</Table.Td>
                        <Table.Td ta="right" pr={0} className="num">{money(p.income)}</Table.Td>
                      </Table.Tr>
                    ))}
                  </Table.Tbody>
                </Table>
              </Paper>
            </Stack>
          </Grid.Col>
          <Grid.Col span={{ base: 12, lg: 6 }}>
            <Stack gap="lg">
              <Comparison branches={d.branches} before={d.before} />
              <Paper p="lg">
                <Text fw={600} fz="lg" mb="md">Recaudación de los últimos meses</Text>
                <BarChart h={230} data={d.income_by_month} dataKey="period" tickLine="none" valueFormatter={pesos} withLegend yAxisProps={{ width: 92 }}
                  series={[{ name: 'fees', label: 'Cuotas', color: 'var(--chart-1)' }, { name: 'sales', label: 'Kiosco', color: 'var(--chart-2)' }]} />
              </Paper>
              <Paper p="lg">
                <Text fw={600} fz="lg" mb="md">Demanda de las clases</Text>
                <Demand slots={d.class_demand} />
              </Paper>
            </Stack>
          </Grid.Col>
        </Grid>
      )}
    </>
  )
}
