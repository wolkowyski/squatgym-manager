import { Badge, Button, Grid, Group, Paper, Select, SegmentedControl, Stack, Text, Textarea } from '@mantine/core'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { api } from '../api'
import { Empty, PageHeader, useAction } from '../components'
import { fdate, fdatetime, ftime, isoDay } from '../format'
import { useSession } from '../session'
import type { ClassInfo, Employee, LogbookEntry } from '../types'

const KINDS = [
  { value: 'absence', label: 'Ausencia', color: 'red' },
  { value: 'incident', label: 'Incidente', color: 'orange' },
  { value: 'shift_change', label: 'Cambio de turno', color: 'blue' },
  { value: 'other', label: 'Otra', color: 'gray' },
] as const
const KIND = Object.fromEntries(KINDS.map((k) => [k.value, k]))

/** Form of the branch manager (requisito 3.1.9b: an entry can name an employee or a class). */
function NewEntry() {
  const { branchId } = useSession()
  const [kind, setKind] = useState<string>('absence')
  const [employee, setEmployee] = useState<string | null>(null)
  const [session, setSession] = useState<string | null>(null)
  const [description, setDescription] = useState('')
  const employees = useQuery({ queryKey: ['employees', branchId], queryFn: () => api.get<Employee[]>('/employees', { branch_id: branchId }) })
  const classes = useQuery({
    queryKey: ['classes', 'logbook', branchId],
    queryFn: () => api.get<ClassInfo[]>('/classes', { branch_id: branchId, since: isoDay(dayjs().subtract(7, 'day')), until: isoDay(dayjs().add(14, 'day')) }),
  })
  const save = useAction(() => api.post('/logbook', {
    branch_id: branchId, kind, description, employee_id: employee ? Number(employee) : null, class_session_id: session ? Number(session) : null,
  }), { success: 'Novedad registrada', invalidate: [['logbook']], onSuccess: () => { setDescription(''); setEmployee(null); setSession(null) } })
  const classOptions = (classes.data ?? []).filter((c) => !employee || String(c.teacher_id) === employee)
    .map((c) => ({ value: String(c.id), label: `${c.activity.name}, ${fdate(c.day)} ${ftime(c.start_time)}` }))

  return (
    <Paper p="lg">
      <Stack>
        <Text fw={600}>Registrar novedad</Text>
        <SegmentedControl data={KINDS.map(({ value, label }) => ({ value, label }))} value={kind} onChange={setKind} />
        <Select label="Empleado" placeholder="Opcional" clearable searchable value={employee} onChange={(v) => { setEmployee(v); setSession(null) }}
          data={(employees.data ?? []).filter((e) => e.is_active).map((e) => ({ value: String(e.id), label: e.full_name }))} />
        <Select label="Clase" placeholder="Opcional" clearable searchable value={session} onChange={setSession} data={classOptions} />
        <Textarea label="Qué pasó" autosize minRows={3} value={description} onChange={(e) => setDescription(e.currentTarget.value)} />
        <Group justify="flex-end">
          <Button onClick={() => save.mutate(undefined)} disabled={description.trim().length < 3} loading={save.isPending}>Registrar</Button>
        </Group>
        <Text size="xs" c="dimmed">Recepción de la sucursal recibe un aviso con cada novedad, por ejemplo para buscar un reemplazo.</Text>
      </Stack>
    </Paper>
  )
}

/** CU "Registrar Novedades" (2026 design, actor Encargado): absences, incidents and shift changes. */
export default function Logbook() {
  const { branchId, can } = useSession()
  const [filter, setFilter] = useState<string | null>(null)
  const entries = useQuery({ queryKey: ['logbook', branchId, filter], queryFn: () => api.get<LogbookEntry[]>('/logbook', { branch_id: branchId, kind: filter }) })
  return (
    <>
      <PageHeader title="Novedades" description="El libro de novedades de la sucursal: ausencias, incidentes y cambios de turno." />
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: can('logbook.write') ? 7 : 12 }}>
          <Select placeholder="Todas" aria-label="Todas" clearable w={220} mb="md" value={filter} onChange={setFilter} data={KINDS.map(({ value, label }) => ({ value, label }))} />
          <Stack gap="sm">
            {(entries.data ?? []).map((e) => (
              <Paper key={e.id} withBorder p="md">
                <Group justify="space-between" wrap="nowrap" align="flex-start">
                  <div>
                    <Group gap="xs"><Badge color={KIND[e.kind].color} variant="light">{KIND[e.kind].label}</Badge>{e.employee_name && <Text fw={600}>{e.employee_name}</Text>}</Group>
                    <Text mt={6}>{e.description}</Text>
                    {e.class_label && <Text size="sm" c="dimmed">Clase: {e.class_label}</Text>}
                  </div>
                  <Text size="xs" c="dimmed" ta="right" miw={120}>{fdatetime(e.at)}<br />{e.created_by}</Text>
                </Group>
              </Paper>
            ))}
          </Stack>
          {entries.data?.length === 0 && <Empty>No hay novedades registradas.</Empty>}
        </Grid.Col>
        {can('logbook.write') && <Grid.Col span={{ base: 12, md: 5 }}><NewEntry /></Grid.Col>}
      </Grid>
    </>
  )
}
