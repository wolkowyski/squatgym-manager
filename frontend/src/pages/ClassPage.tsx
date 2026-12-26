import { Alert, Anchor, Button, Checkbox, Grid, Group, Modal, NumberInput, Paper, Select, Stack, Table, Text, TextInput, Title } from '@mantine/core'
import { DateInput, TimeInput } from '@mantine/dates'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { askText, Empty, MemberPicker, useAction } from '../components'
import { ftime, INTENSITY, isoDay } from '../format'
import { useSession } from '../session'
import { activityColor } from '../theme'
import type { ClassDetail, ClassPlan } from '../types'

const QUERIES = [['class'], ['classes']]

/** The plan of the class (prototype 2026): the teacher picks one of theirs, and the exercises are listed. */
function PlanCard({ c }: { c: ClassDetail }) {
  const { me, can } = useSession()
  const mayPlan = can('plans.write') && (me.role !== 'teacher' || me.employee_id === c.teacher_id)
  const plans = useQuery({
    queryKey: ['plans', c.teacher_id], enabled: mayPlan,
    queryFn: () => api.get<ClassPlan[]>('/plans', { teacher_id: c.teacher_id ?? undefined }),
  })
  const assign = useAction((planId: string | null) => api.put(`/classes/${c.id}/plan`, { plan_id: planId ? Number(planId) : null }),
    { success: 'Planificación asignada', invalidate: [...QUERIES, ['plans']] })
  const plan = plans.data?.find((p) => p.id === c.plan_id)
  return (
    <Paper p="lg" mt="md">
      <Text size="sm" c="dimmed">Planificación</Text>
      {mayPlan && c.status !== 'cancelled' ? (
        <Select value={c.plan_id ? String(c.plan_id) : null} clearable placeholder="Sin planificación" onChange={(v) => assign.mutate(v)}
          data={(plans.data ?? []).map((p) => ({ value: String(p.id), label: `${p.name} (${p.total_minutes} min)` }))} />
      ) : <Text>{c.plan_name ?? 'Sin planificación'}</Text>}
      {plan && (
        <Stack gap={4} mt="sm">
          {plan.items.map((i) => (
            <Group key={i.position} justify="space-between" wrap="nowrap">
              <Text size="sm">{i.position}. {i.exercise}</Text>
              <Text size="xs" c={INTENSITY[i.intensity].ink} className="num">{i.duration_min} min · {i.sets} series</Text>
            </Group>
          ))}
        </Stack>
      )}
      {mayPlan && <Anchor component={Link} to="/planificaciones" size="sm" mt="sm" display="block">Ir a mis planificaciones</Anchor>}
    </Paper>
  )
}

/** Enrolment before the day of the class, and attendance from that day on. */
function Roster({ c }: { c: ClassDetail }) {
  const { me, can } = useSession()
  const [newMember, setNewMember] = useState<number | null>(null)
  const [marks, setMarks] = useState<Record<number, boolean>>({})
  const present = (e: ClassDetail['enrollments'][number]) => marks[e.member_id] ?? !!e.attended
  const enroll = useAction((memberId: number) => api.post(`/classes/${c.id}/enrollments`, undefined, { member_id: memberId }),
    { success: 'Socio inscripto', invalidate: QUERIES, onSuccess: () => setNewMember(null) })
  const unenroll = useAction((memberId: number) => api.delete(`/classes/${c.id}/enrollments/${memberId}`), { success: 'Inscripción quitada', invalidate: QUERIES })
  const attendance = useAction(() => api.put(`/classes/${c.id}/attendance`,
    c.enrollments.map((e) => ({ member_id: e.member_id, attended: present(e) }))), { success: 'Asistencia guardada', invalidate: QUERIES })
  const dayCame = c.day <= isoDay(dayjs())
  const mayEnroll = can('members.write') && c.status === 'scheduled' && !dayCame
  const mayMark = can('classes.attendance') && c.status !== 'cancelled' && dayCame && (me.role !== 'teacher' || me.employee_id === c.teacher_id)
  const full = c.enrolled >= c.capacity
  return (
    <Paper p="md">
      {mayEnroll && (
        <Group align="flex-end" mb="md">
          <MemberPicker value={newMember} onChange={(v) => setNewMember(v)} label="Inscribir socio" style={{ flex: 1 }} />
          <Button onClick={() => newMember && enroll.mutate(newMember)} disabled={!newMember || full} loading={enroll.isPending}>
            {full ? 'Sin cupo' : 'Inscribir'}
          </Button>
        </Group>
      )}
      <Table>
        <Table.Thead><Table.Tr>{mayMark && <Table.Th w={70}>Presente</Table.Th>}<Table.Th>Socio</Table.Th><Table.Th>DNI</Table.Th><Table.Th /></Table.Tr></Table.Thead>
        <Table.Tbody>
          {c.enrollments.map((e) => (
            <Table.Tr key={e.id}>
              {mayMark && (
                <Table.Td><Checkbox checked={present(e)} aria-label={`Presente: ${e.member_name}`}
                  onChange={(ev) => setMarks({ ...marks, [e.member_id]: ev.currentTarget.checked })} /></Table.Td>
              )}
              <Table.Td>{can('members.read') ? <Anchor component={Link} to={`/socios/${e.member_id}`}>{e.member_name}</Anchor> : e.member_name}</Table.Td>
              <Table.Td className="num">{e.dni}</Table.Td>
              <Table.Td ta="right">
                {!mayMark && e.attended !== null && <Text size="sm" c={e.attended ? 'var(--good)' : 'dimmed'}>{e.attended ? 'Asistió' : 'Ausente'}</Text>}
                {mayEnroll && <Button size="compact-xs" variant="subtle" color="red" onClick={() => unenroll.mutate(e.member_id)}>Quitar</Button>}
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      {c.enrollments.length === 0 && <Empty>Todavía no hay inscriptos.</Empty>}
      {mayMark && c.enrollments.length > 0 && (
        <Group justify="flex-end" mt="md"><Button onClick={() => attendance.mutate(undefined)} loading={attendance.isPending}>Guardar asistencia</Button></Group>
      )}
    </Paper>
  )
}

/** RSW 4.1.4: another day, hour, room or quota. The enrolled members hear of it. */
function SlotForm({ c, onClose }: { c: ClassDetail; onClose: () => void }) {
  const [v, setV] = useState({ day: c.day as string | null, start_time: ftime(c.start_time), end_time: ftime(c.end_time), room: c.room, capacity: c.capacity as number | string })
  const save = useAction(() => api.patch(`/classes/${c.id}`, v), { success: 'Clase actualizada', invalidate: [...QUERIES, ['teachers']], onSuccess: onClose })
  return (
    <Modal opened onClose={onClose} title={`Cambiar ${c.activity.name}`}>
      <Stack>
        <DateInput label="Día" valueFormat="dddd DD/MM/YYYY" value={v.day} onChange={(day) => setV({ ...v, day })} />
        <Group grow>
          <TimeInput label="Desde" value={v.start_time} onChange={(e) => setV({ ...v, start_time: e.currentTarget.value })} />
          <TimeInput label="Hasta" value={v.end_time} onChange={(e) => setV({ ...v, end_time: e.currentTarget.value })} />
        </Group>
        <Group grow align="flex-start">
          <TextInput label="Espacio" value={v.room} onChange={(e) => setV({ ...v, room: e.currentTarget.value })} />
          <NumberInput label="Cupo" min={Math.max(1, c.enrolled)} max={200} value={v.capacity} onChange={(capacity) => setV({ ...v, capacity })}
            description={c.enrolled ? `Ya hay ${c.enrolled} inscriptos` : undefined} />
        </Group>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Volver</Button>
          <Button onClick={() => save.mutate(undefined)} loading={save.isPending} disabled={!v.day || !v.room.trim() || !v.capacity}>Guardar y avisar</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

export default function ClassPage() {
  const id = Number(useParams().id)
  const [editing, setEditing] = useState(false)
  const { can } = useSession()
  const data = useQuery({ queryKey: ['class', id], queryFn: () => api.get<ClassDetail>(`/classes/${id}`) })
  const teachers = useQuery({ queryKey: ['teachers', id], enabled: can('classes.write'),
    queryFn: () => api.get<{ id: number; name: string; busy: boolean }[]>('/teachers', { class_id: id }) })
  const reassign = useAction((teacherId: string | null) => api.patch(`/classes/${id}`, { teacher_id: teacherId ? Number(teacherId) : null }),
    { success: 'Profesor actualizado; se avisó a los inscriptos', invalidate: QUERIES })
  const cancel = useAction((reason: string) => api.post(`/classes/${id}/cancel`, { reason }), { success: 'Clase cancelada; se avisó a los inscriptos', invalidate: QUERIES })
  const askCancel = () => askText({ title: 'Cancelar la clase', label: 'Motivo (se envía a los inscriptos)', confirm: 'Cancelar clase', danger: true }, cancel.mutate)

  const c = data.data
  if (!c) return null
  const mayChange = can('classes.write') && c.status === 'scheduled'

  return (
    <>
      <Group justify="space-between" align="flex-start" mb="lg" style={{ borderLeft: `8px solid ${activityColor(c.activity.name)}`, paddingLeft: 14 }}>
        <Stack gap={2}>
          <Title order={1}>{c.activity.name}</Title>
          <Text c="dimmed" className="sentence">{dayjs(c.day).format('dddd D [de] MMMM')}, de {ftime(c.start_time)} a {ftime(c.end_time)} en {c.room} ({c.branch.name})</Text>
        </Stack>
        {mayChange && (
          <Group gap="sm">
            <Button variant="default" onClick={() => setEditing(true)}>Cambiar horario o cupo</Button>
            <Button color="red" variant="light" onClick={askCancel}>Cancelar clase</Button>
          </Group>
        )}
      </Group>
      {c.status === 'cancelled' && <Alert color="red" mb="md" title="Clase cancelada">{c.cancel_reason}</Alert>}
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 4 }}>
          <Paper p="lg">
            <Text size="sm" c="dimmed">Inscriptos</Text>
            <Text className="display num" fz={48}>{c.enrolled}<Text span c="dimmed" fz={28}>/{c.capacity}</Text></Text>
            <Text size="sm" c="dimmed" mt="md">Profesor</Text>
            {mayChange ? (
              <Select value={c.teacher_id ? String(c.teacher_id) : null} clearable placeholder="Sin profesor"
                data={(teachers.data ?? []).map((t) => ({ value: String(t.id), label: t.busy ? `${t.name} (da otra clase)` : t.name, disabled: t.busy }))}
                onChange={(v) => reassign.mutate(v)} description="Si cambia, se avisa a los profesores y a los inscriptos" />
            ) : <Text>{c.teacher_name ?? 'Sin profesor'}</Text>}
          </Paper>
          <PlanCard c={c} />
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 8 }}><Roster c={c} /></Grid.Col>
      </Grid>
      {editing && <SlotForm c={c} onClose={() => setEditing(false)} />}
    </>
  )
}
