import { ActionIcon, Box, Button, Group, Modal, NumberInput, Paper, Select, SimpleGrid, Stack, Text, TextInput } from '@mantine/core'
import { DateInput, TimeInput } from '@mantine/dates'
import { useDisclosure } from '@mantine/hooks'
import { IconChevronLeft, IconChevronRight, IconPlus } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { BranchSelect, PageHeader, useAction } from '../components'
import { ftime, isoDay } from '../format'
import { useSession } from '../session'
import { activityColor, PLATE } from '../theme'
import type { Activity, ClassInfo } from '../types'
import Activities from './Activities'

type Teacher = { id: number; name: string; branch_id: number }

function NewClass({ onClose }: { onClose: () => void }) {
  const { branchId } = useSession()
  const activities = useQuery({ queryKey: ['activities'], queryFn: () => api.get<Activity[]>('/activities') })
  const teachers = useQuery({ queryKey: ['teachers'], queryFn: () => api.get<Teacher[]>('/teachers') })
  const [v, setV] = useState({ activity_id: null as string | null, branch_id: String(branchId), teacher_id: null as string | null,
    room: '', day: isoDay(dayjs().add(1, 'day')) as string | null, start_time: '18:00', end_time: '19:00', capacity: 20 as number | string, repeat_weeks: 4 as number | string })
  const create = useAction(() => api.post<ClassInfo[]>('/classes', {
    ...v, activity_id: Number(v.activity_id), branch_id: Number(v.branch_id), teacher_id: v.teacher_id ? Number(v.teacher_id) : null,
  }), { success: (r) => `Se programaron ${r.length} clases`, invalidate: [['classes']], onSuccess: onClose })
  return (
    <Modal opened onClose={onClose} title="Programar clase" size="lg">
      <Stack>
        <SimpleGrid cols={2}>
          <Select label="Actividad" required value={v.activity_id} onChange={(x) => setV({ ...v, activity_id: x })}
            data={(activities.data ?? []).filter((a) => a.kind === 'group').map((a) => ({ value: String(a.id), label: a.name }))} />
          <BranchSelect label="Sucursal" value={v.branch_id} onChange={(x) => setV({ ...v, branch_id: x ?? v.branch_id })} />
          <Select label="Profesor" clearable value={v.teacher_id} onChange={(x) => setV({ ...v, teacher_id: x })}
            data={(teachers.data ?? []).map((t) => ({ value: String(t.id), label: t.name }))} />
          <TextInput label="Espacio" placeholder="Ej.: Salón 1" required value={v.room} onChange={(e) => setV({ ...v, room: e.currentTarget.value })} />
          <DateInput label="Primer día" valueFormat="dddd DD/MM/YYYY" value={v.day} onChange={(x) => setV({ ...v, day: x })} />
          <Group grow>
            <TimeInput label="Desde" value={v.start_time} onChange={(e) => setV({ ...v, start_time: e.currentTarget.value })} />
            <TimeInput label="Hasta" value={v.end_time} onChange={(e) => setV({ ...v, end_time: e.currentTarget.value })} />
          </Group>
          <NumberInput label="Cupo" min={1} max={200} value={v.capacity} onChange={(x) => setV({ ...v, capacity: x })} />
          <NumberInput label="Repetir durante (semanas)" min={1} max={12} value={v.repeat_weeks} onChange={(x) => setV({ ...v, repeat_weeks: x })} />
        </SimpleGrid>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => create.mutate(undefined)} loading={create.isPending} disabled={!v.activity_id || !v.room || !v.day}>Programar</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

const HOUR = 88  // pixels
const at = (time: string) => Number(time.slice(0, 2)) + Number(time.slice(3, 5)) / 60

/** One class: its activity by color, who gives it, and how full it is. */
function Block({ c, style }: { c: ClassInfo; style?: React.CSSProperties }) {
  const cancelled = c.status === 'cancelled'
  return (
    <Link to={`/clases/${c.id}`} className={style ? 'week-block' : 'week-block in-list'}
      style={{ '--activity': cancelled ? PLATE.steel : activityColor(c.activity.name), textDecoration: 'none', ...style } as React.CSSProperties}>
      <Text fw={600} lh={1.2} td={cancelled ? 'line-through' : undefined} truncate>{c.activity.name}</Text>
      <Text size="xs" truncate className="num">{ftime(c.start_time)}, {c.room}</Text>
      <Text size="xs" truncate>{c.teacher_name ?? 'Sin profesor'}</Text>
      {cancelled ? <Text size="xs" c="var(--bad)" fw={600}>Cancelada</Text> : (
        <Group gap={6} wrap="nowrap" mt={3}>
          <div style={{ flex: 1, height: 5, borderRadius: 3, background: 'color-mix(in srgb, var(--activity) 28%, transparent)' }}>
            <div style={{ width: `${Math.min(100, (c.enrolled / c.capacity) * 100)}%`, height: 5, borderRadius: 3, background: 'var(--activity)' }} />
          </div>
          <Text size="xs" fw={600} lh={1} className="num">{c.enrolled}/{c.capacity}</Text>
        </Group>
      )}
    </Link>
  )
}

/** The week by hour, like the schedule on the wall. On a phone, a list by day. */
function Week({ days, classes }: { days: dayjs.Dayjs[]; classes: ClassInfo[] }) {
  // An hour more on each side: it shows if there is room before and after.
  const first = Math.max(0, Math.floor(Math.min(...classes.map((c) => at(c.start_time)), 18)) - 1), last = Math.min(24, Math.ceil(Math.max(...classes.map((c) => at(c.end_time)), 20)) + 1)
  const hours = Array.from({ length: last - first }, (_, i) => first + i)
  const of = (d: dayjs.Dayjs) => classes.filter((c) => c.day === isoDay(d))
  const isToday = (d: dayjs.Dayjs) => d.isSame(dayjs(), 'day')
  return (
    <>
      <Box className="week" visibleFrom="md">
        <span />
        {days.map((d) => (
          <Text key={d.format()} ta="center" pb="sm" fw={600} tt="capitalize" c={isToday(d) ? 'var(--accent)' : undefined}>{d.format('dddd D')}</Text>
        ))}
        <div>{hours.map((h) => <Text key={h} size="xs" c="var(--muted)" className="num" h={HOUR} mt={h === first ? -8 : 0} mb={h === first ? 8 : 0}>{h} h</Text>)}</div>
        {days.map((d) => (
          <div key={d.format()} style={{ position: 'relative', height: hours.length * HOUR, borderLeft: '1px solid var(--line)',
            background: `${isToday(d) ? 'linear-gradient(color-mix(in srgb, var(--accent) 8%, transparent) 0 0),' : ''} repeating-linear-gradient(var(--line) 0 1px, transparent 1px ${HOUR}px)` }}>
            {of(d).map((c) => {
              // Two rooms at the same hour: each class takes its share of the width.
              const together = of(d).filter((o) => at(o.start_time) < at(c.end_time) && at(o.end_time) > at(c.start_time)), wide = 100 / together.length
              return <Block key={c.id} c={c} style={{ top: (at(c.start_time) - first) * HOUR + 2, height: (at(c.end_time) - at(c.start_time)) * HOUR - 3,
                left: `calc(${together.indexOf(c) * wide}% + 3px)`, right: 'auto', width: `calc(${wide}% - 6px)` }} />
            })}
          </div>
        ))}
      </Box>
      <Stack hiddenFrom="md" gap="md">
        {days.map((d) => (
          <div key={d.format()}>
            <Text fw={600} tt="capitalize" mb={6} c={isToday(d) ? 'var(--accent)' : undefined}>{d.format('dddd D')}</Text>
            <Stack gap={6}>{of(d).map((c) => <Block key={c.id} c={c} />)}</Stack>
            {of(d).length === 0 && <Text size="sm" c="var(--muted)">Sin clases</Text>}
          </div>
        ))}
      </Stack>
    </>
  )
}

export default function Classes() {
  const { me, can, branchId } = useSession()
  const isTeacher = me.role === 'teacher'
  const [week, setWeek] = useState(dayjs().startOf('week'))
  const [branch, setBranch] = useState<string | null>(String(branchId))
  const [creating, create] = useDisclosure()
  const [listing, catalogue] = useDisclosure()
  const days = Array.from({ length: 7 }, (_, i) => week.add(i, 'day'))
  const data = useQuery({
    queryKey: ['classes', isoDay(week.toDate()), branch, isTeacher],
    queryFn: () => api.get<ClassInfo[]>('/classes', {
      since: isoDay(week.toDate()), until: isoDay(week.add(6, 'day').toDate()),
      branch_id: isTeacher ? undefined : branch, mine: isTeacher || undefined,
    }),
  })
  return (
    <>
      <PageHeader title={isTeacher ? 'Mis clases' : 'Clases'}
        description="Los colores identifican la actividad, como los discos de pesas."
        actions={can('classes.write') && (
          <>
            <Button variant="default" onClick={catalogue.open}>Actividades y precios</Button>
            <Button leftSection={<IconPlus size={18} />} onClick={create.open}>Programar clase</Button>
          </>
        )} />
      <Group mb="md" justify="space-between">
        <Group gap="xs">
          <ActionIcon variant="default" size="lg" onClick={() => setWeek(week.subtract(1, 'week'))} aria-label="Semana anterior"><IconChevronLeft size={18} /></ActionIcon>
          <Text fw={600} w={230} ta="center">Semana del {week.format('D [de] MMMM')}</Text>
          <ActionIcon variant="default" size="lg" onClick={() => setWeek(week.add(1, 'week'))} aria-label="Semana siguiente"><IconChevronRight size={18} /></ActionIcon>
          <Button variant="subtle" onClick={() => setWeek(dayjs().startOf('week'))}>Hoy</Button>
        </Group>
        {!isTeacher && <BranchSelect value={branch} onChange={setBranch} w={200} />}
      </Group>
      <Paper p={{ base: 'sm', md: 'md' }}><Week days={days} classes={data.data ?? []} /></Paper>
      {creating && <NewClass onClose={create.close} />}
      {listing && <Activities onClose={catalogue.close} />}
    </>
  )
}
