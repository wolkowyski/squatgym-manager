import { Alert, Anchor, Button, Checkbox, Grid, Group, Paper, Select, Stack, Table, Text, Textarea, Title } from '@mantine/core'
import { modals } from '@mantine/modals'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { Empty, MemberPicker, useAction } from '../components'
import { ftime, isoDay } from '../format'
import { useSession } from '../session'
import { activityColor } from '../theme'
import type { ClassDetail, ClassPlan } from '../types'
import { INTENSITY } from './Plans'

export default function ClassPage() {
  const id = Number(useParams().id)
  const { me, can } = useSession()
  const data = useQuery({ queryKey: ['class', id], queryFn: () => api.get<ClassDetail>(`/classes/${id}`) })
  const teachers = useQuery({ queryKey: ['teachers'], queryFn: () => api.get<{ id: number; name: string }[]>('/teachers'), enabled: can('classes.write') })
  const mayPlan = can('plans.write') && (me.role !== 'teacher' || me.employee_id === data.data?.teacher_id)
  const plans = useQuery({
    queryKey: ['plans', data.data?.teacher_id], enabled: mayPlan && !!data.data,
    queryFn: () => api.get<ClassPlan[]>('/plans', { teacher_id: data.data?.teacher_id ?? undefined }),
  })
  const [newMember, setNewMember] = useState<number | null>(null)
  const [marks, setMarks] = useState<Record<number, boolean>>({})
  const c = data.data
  useEffect(() => {
    if (c) setMarks(Object.fromEntries(c.enrollments.map((e) => [e.member_id, !!e.attended])))
  }, [c])

  const invalidate = [['class'], ['classes']]
  const enroll = useAction((memberId: number) => api.post(`/classes/${id}/enrollments`, undefined, { member_id: memberId }),
    { success: 'Socio inscripto', invalidate, onSuccess: () => setNewMember(null) })
  const unenroll = useAction((memberId: number) => api.delete(`/classes/${id}/enrollments/${memberId}`), { success: 'Inscripción quitada', invalidate })
  const attendance = useAction(() => api.put(`/classes/${id}/attendance`,
    Object.entries(marks).map(([member_id, attended]) => ({ member_id: Number(member_id), attended }))), { success: 'Asistencia guardada', invalidate })
  const reassign = useAction((teacherId: string | null) => api.patch(`/classes/${id}`, { teacher_id: teacherId ? Number(teacherId) : null }),
    { success: 'Profesor actualizado; se avisó a los inscriptos', invalidate })
  const cancel = useAction((reason: string) => api.post(`/classes/${id}/cancel`, { reason }), { success: 'Clase cancelada; se avisó a los inscriptos', invalidate })
  const assignPlan = useAction((planId: string | null) => api.put(`/classes/${id}/plan`, { plan_id: planId ? Number(planId) : null }),
    { success: 'Planificación asignada', invalidate: [...invalidate, ['plans']] })

  if (!c) return null
  const scheduled = c.status === 'scheduled'
  const isToday = c.day <= isoDay(new Date())
  const canMark = can('classes.attendance') && c.status !== 'cancelled' && isToday && (me.role !== 'teacher' || me.employee_id === c.teacher_id)
  const color = activityColor[c.activity.name] ?? '#788497'

  const askCancel = () => {
    let reason = ''
    modals.openConfirmModal({
      title: 'Cancelar la clase',
      children: <Textarea label="Motivo (se envía a los inscriptos)" onChange={(e) => { reason = e.currentTarget.value }} />,
      labels: { confirm: 'Cancelar clase', cancel: 'Volver' }, confirmProps: { color: 'red' },
      onConfirm: () => cancel.mutate(reason),
    })
  }

  return (
    <>
      <Group justify="space-between" align="flex-start" mb="lg" style={{ borderLeft: `8px solid ${color}`, paddingLeft: 14 }}>
        <Stack gap={2}>
          <Title order={1}>{c.activity.name}</Title>
          <Text c="dimmed" tt="capitalize">{dayjs(c.day).format('dddd D [de] MMMM')}, de {ftime(c.start_time)} a {ftime(c.end_time)} en {c.room} ({c.branch.name})</Text>
        </Stack>
        {can('classes.write') && scheduled && <Button color="red" variant="light" onClick={askCancel}>Cancelar clase</Button>}
      </Group>
      {c.status === 'cancelled' && <Alert color="red" mb="md" title="Clase cancelada">{c.cancel_reason}</Alert>}
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 4 }}>
          <Paper withBorder p="lg">
            <Text size="sm" c="dimmed">Inscriptos</Text>
            <Text className="display num" fz={48}>{c.enrolled}<Text span c="dimmed" fz={28}>/{c.capacity}</Text></Text>
            <Text size="sm" c="dimmed" mt="md">Profesor</Text>
            {can('classes.write') && scheduled ? (
              <Select value={c.teacher_id ? String(c.teacher_id) : null} clearable placeholder="Sin profesor"
                data={(teachers.data ?? []).map((t) => ({ value: String(t.id), label: t.name }))}
                onChange={(v) => reassign.mutate(v)} description="Si cambia, se avisa a los profesores y a los inscriptos" />
            ) : <Text>{c.teacher_name ?? 'Sin profesor'}</Text>}
          </Paper>
          <Paper withBorder p="lg" mt="md">
            <Text size="sm" c="dimmed">Planificación</Text>
            {mayPlan && c.status !== 'cancelled' ? (
              <Select value={c.plan_id ? String(c.plan_id) : null} clearable placeholder="Sin planificación"
                data={(plans.data ?? []).map((p) => ({ value: String(p.id), label: `${p.name} (${p.total_minutes} min)` }))}
                onChange={(v) => assignPlan.mutate(v)} />
            ) : <Text>{c.plan_name ?? 'Sin planificación'}</Text>}
            {c.plan_id && (() => {
              const plan = plans.data?.find((p) => p.id === c.plan_id)
              return plan ? (
                <Stack gap={4} mt="sm">
                  {plan.items.map((i) => (
                    <Group key={i.position} justify="space-between" wrap="nowrap">
                      <Text size="sm">{i.position}. {i.exercise}</Text>
                      <Text size="xs" c={INTENSITY[i.intensity as keyof typeof INTENSITY]?.color ?? 'dimmed'} className="num">{i.duration_min} min · {i.sets} series</Text>
                    </Group>
                  ))}
                </Stack>
              ) : null
            })()}
            {mayPlan && <Anchor component={Link} to="/planificaciones" size="sm" mt="sm" display="block">Ir a mis planificaciones</Anchor>}
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 8 }}>
          <Paper withBorder p="md">
            {can('members.write') && scheduled && !isToday && (
              <Group align="flex-end" mb="md">
                <MemberPicker value={newMember} onChange={(v) => setNewMember(v)} label="Inscribir socio" style={{ flex: 1 }} />
                <Button onClick={() => newMember && enroll.mutate(newMember)} disabled={!newMember || c.enrolled >= c.capacity} loading={enroll.isPending}>
                  {c.enrolled >= c.capacity ? 'Sin cupo' : 'Inscribir'}
                </Button>
              </Group>
            )}
            <Table>
              <Table.Thead><Table.Tr>{canMark && <Table.Th w={70}>Presente</Table.Th>}<Table.Th>Socio</Table.Th><Table.Th>DNI</Table.Th><Table.Th /></Table.Tr></Table.Thead>
              <Table.Tbody>
                {c.enrollments.map((e) => (
                  <Table.Tr key={e.id}>
                    {canMark && (
                      <Table.Td><Checkbox checked={marks[e.member_id] ?? false} aria-label={`Presente: ${e.member_name}`}
                        onChange={(ev) => setMarks({ ...marks, [e.member_id]: ev.currentTarget.checked })} /></Table.Td>
                    )}
                    <Table.Td>{can('members.read') ? <Anchor component={Link} to={`/socios/${e.member_id}`}>{e.member_name}</Anchor> : e.member_name}</Table.Td>
                    <Table.Td className="num">{e.dni}</Table.Td>
                    <Table.Td ta="right">
                      {!canMark && e.attended !== null && <Text size="sm" c={e.attended ? 'green.8' : 'dimmed'}>{e.attended ? 'Asistió' : 'Ausente'}</Text>}
                      {can('members.write') && scheduled && !isToday && (
                        <Button size="compact-xs" variant="subtle" color="red" onClick={() => unenroll.mutate(e.member_id)}>Quitar</Button>
                      )}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
            {c.enrollments.length === 0 && <Empty>Todavía no hay inscriptos.</Empty>}
            {canMark && c.enrollments.length > 0 && (
              <Group justify="flex-end" mt="md"><Button onClick={() => attendance.mutate(undefined)} loading={attendance.isPending}>Guardar asistencia</Button></Group>
            )}
          </Paper>
        </Grid.Col>
      </Grid>
    </>
  )
}
