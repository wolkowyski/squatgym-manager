import { ActionIcon, Box, Button, Group, Modal, NumberInput, Paper, Select, SimpleGrid, Stack, Text, TextInput, UnstyledButton } from '@mantine/core'
import { DateInput, TimeInput } from '@mantine/dates'
import { useDisclosure } from '@mantine/hooks'
import { IconChevronLeft, IconChevronRight, IconPlus } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { BranchSelect, PageHeader, useAction } from '../components'
import { ftime, isoDay } from '../format'
import { useSession } from '../session'
import { activityColor } from '../theme'
import type { Activity, ClassInfo } from '../types'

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

export default function Classes() {
  const { me, can, branchId } = useSession()
  const navigate = useNavigate()
  const isTeacher = me.role === 'teacher'
  const [week, setWeek] = useState(dayjs().startOf('week'))
  const [branch, setBranch] = useState<string | null>(String(branchId))
  const [creating, create] = useDisclosure()
  const days = Array.from({ length: 7 }, (_, i) => week.add(i, 'day'))
  const data = useQuery({
    queryKey: ['classes', isoDay(week.toDate()), branch, isTeacher],
    queryFn: () => api.get<ClassInfo[]>('/classes', {
      since: isoDay(week.toDate()), until: isoDay(week.add(6, 'day').toDate()),
      branch_id: isTeacher ? undefined : branch, mine: isTeacher || undefined,
    }),
  })
  const byDay = (d: dayjs.Dayjs) => (data.data ?? []).filter((c) => c.day === isoDay(d.toDate()))

  return (
    <>
      <PageHeader title={isTeacher ? 'Mis clases' : 'Clases'}
        description="Los colores identifican la actividad, como los discos de pesas."
        actions={can('classes.write') && <Button leftSection={<IconPlus size={18} />} onClick={create.open}>Programar clase</Button>} />
      <Group mb="md" justify="space-between">
        <Group gap="xs">
          <ActionIcon variant="default" size="lg" onClick={() => setWeek(week.subtract(1, 'week'))} aria-label="Semana anterior"><IconChevronLeft size={18} /></ActionIcon>
          <Text fw={600} w={230} ta="center">Semana del {week.format('D [de] MMMM')}</Text>
          <ActionIcon variant="default" size="lg" onClick={() => setWeek(week.add(1, 'week'))} aria-label="Semana siguiente"><IconChevronRight size={18} /></ActionIcon>
          <Button variant="subtle" onClick={() => setWeek(dayjs().startOf('week'))}>Hoy</Button>
        </Group>
        {!isTeacher && <BranchSelect value={branch} onChange={setBranch} w={200} />}
      </Group>
      <SimpleGrid cols={{ base: 1, sm: 3, lg: 7 }} spacing="xs">
        {days.map((d) => {
          const today = d.isSame(dayjs(), 'day')
          return (
            <Paper key={d.format()} withBorder p="xs" mih={160} bg={today ? 'white' : '#fafbfc'}
              style={today ? { borderTop: '3px solid #C8102E' } : undefined}>
              <Text fw={600} tt="capitalize" mb="xs" c={today ? 'plate.7' : undefined}>{d.format('dddd D')}</Text>
              <Stack gap={6}>
                {byDay(d).map((c) => {
                  const color = activityColor[c.activity.name] ?? '#788497'
                  const cancelled = c.status === 'cancelled'
                  return (
                    <UnstyledButton key={c.id} onClick={() => navigate(`/clases/${c.id}`)}
                      style={{ borderLeft: `5px solid ${color}`, background: cancelled ? '#f1f1f1' : '#fff', borderRadius: 3, padding: '6px 8px',
                        boxShadow: '0 0 0 1px #e4e6ea', opacity: cancelled ? 0.6 : 1 }}>
                      <Text size="sm" fw={600} td={cancelled ? 'line-through' : undefined}>{ftime(c.start_time)} {c.activity.name}</Text>
                      <Text size="xs" c="dimmed">{c.teacher_name ?? 'Sin profesor'}, {c.room}</Text>
                      <Box mt={4}>
                        {cancelled ? <Text size="xs" c="plate.7">Cancelada</Text> : (
                          <Group gap={6} wrap="nowrap">
                            <div style={{ flex: 1, height: 4, background: '#eef0f3', borderRadius: 2 }}>
                              <div style={{ width: `${Math.min(100, (c.enrolled / c.capacity) * 100)}%`, height: 4, background: color, borderRadius: 2 }} />
                            </div>
                            <Text size="xs" className="num">{c.enrolled}/{c.capacity}</Text>
                          </Group>
                        )}
                      </Box>
                    </UnstyledButton>
                  )
                })}
                {byDay(d).length === 0 && <Text size="xs" c="dimmed">Sin clases</Text>}
              </Stack>
            </Paper>
          )
        })}
      </SimpleGrid>
      {creating && <NewClass onClose={create.close} />}
    </>
  )
}
