import { ActionIcon, Button, Group, Modal, Paper, Select, SimpleGrid, Stack, Table, Tabs, Text, Textarea, TextInput } from '@mantine/core'
import { DateInput, DatePickerInput, TimeInput } from '@mantine/dates'
import { IconPlus, IconTrash } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { api } from '../api'
import { BranchSelect, CardTable, Empty, PageHeader, useAction } from '../components'
import { fdate, fdatetime, ftime, isoDay, ROLE_LABEL, STAFF_ROLES, WEEKDAYS } from '../format'
import { useSession } from '../session'
import type { Employee, WorkDay } from '../types'

const JOBS = STAFF_ROLES.filter((r) => r !== 'manager').map((r) => ({ value: r, label: ROLE_LABEL[r] }))

function EmployeeModal({ employee, onClose }: { employee?: Employee; onClose: () => void }) {
  const { branchId } = useSession()
  const text = (key: 'first_name' | 'last_name' | 'dni' | 'phone' | 'email' | 'performance_notes') => employee?.[key] ?? ''
  const [v, setV] = useState({
    first_name: text('first_name'), last_name: text('last_name'), dni: text('dni'), phone: text('phone'), email: text('email'),
    performance_notes: text('performance_notes'), job: (employee?.job ?? 'advisor') as string | null,
    branch_id: String(employee?.branch.id ?? branchId),
  })
  const save = useAction(() => {
    const body = { ...v, branch_id: Number(v.branch_id), email: v.email || null, phone: v.phone || null }
    return employee ? api.patch(`/employees/${employee.id}`, { ...body, dni: undefined }) : api.post('/employees', body)
  }, { success: 'Empleado guardado', invalidate: [['employees']], onSuccess: onClose })
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setV({ ...v, [k]: e.currentTarget.value })
  return (
    <Modal opened onClose={onClose} title={employee ? `Editar a ${employee.full_name}` : 'Nuevo empleado'} size="lg">
      <Stack>
        <SimpleGrid cols={2}>
          <TextInput label="Nombre" value={v.first_name} onChange={set('first_name')} required />
          <TextInput label="Apellido" value={v.last_name} onChange={set('last_name')} required />
          <TextInput label="DNI" value={v.dni} onChange={set('dni')} disabled={!!employee} required />
          <Select label="Puesto" data={JOBS} value={v.job} onChange={(x) => setV({ ...v, job: x })} allowDeselect={false} />
          <BranchSelect label="Sucursal" value={v.branch_id} onChange={(x) => setV({ ...v, branch_id: x ?? v.branch_id })} />
          <TextInput label="Teléfono" value={v.phone} onChange={set('phone')} />
          <TextInput label="Correo" value={v.email} onChange={set('email')} />
        </SimpleGrid>
        <Textarea label="Observaciones de desempeño" value={v.performance_notes} onChange={set('performance_notes')} autosize minRows={2} />
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => save.mutate(undefined)} loading={save.isPending}>Guardar</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

function ShiftsModal({ employee, onClose }: { employee: Employee; onClose: () => void }) {
  const [rows, setRows] = useState(employee.shifts.map((s) => ({ ...s, weekday: String(s.weekday), branch_id: String(s.branch_id), start_time: ftime(s.start_time), end_time: ftime(s.end_time) })))
  const save = useAction(() => api.put(`/employees/${employee.id}/shifts`, rows.map((r) => ({ ...r, weekday: Number(r.weekday), branch_id: Number(r.branch_id) }))),
    { success: 'Turnos actualizados; se avisó al empleado', invalidate: [['employees']], onSuccess: onClose })
  const update = (i: number, patch: object) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)))
  return (
    <Modal opened onClose={onClose} title={`Turnos de ${employee.full_name}`} size="lg">
      <Stack>
        {rows.map((r, i) => (
          <Group key={i} wrap="nowrap" align="flex-end">
            <Select label={i === 0 ? 'Día' : undefined} w={140} value={r.weekday} onChange={(x) => update(i, { weekday: x })} allowDeselect={false}
              data={WEEKDAYS.map((d, k) => ({ value: String(k), label: d }))} />
            <BranchSelect label={i === 0 ? 'Sucursal' : undefined} w={140} value={r.branch_id} onChange={(x) => update(i, { branch_id: x })} />
            <TimeInput label={i === 0 ? 'Desde' : undefined} value={r.start_time} onChange={(e) => update(i, { start_time: e.currentTarget.value })} />
            <TimeInput label={i === 0 ? 'Hasta' : undefined} value={r.end_time} onChange={(e) => update(i, { end_time: e.currentTarget.value })} />
            <ActionIcon color="red" variant="subtle" mb={4} aria-label="Quitar turno" onClick={() => setRows(rows.filter((_, j) => j !== i))}><IconTrash size={16} /></ActionIcon>
          </Group>
        ))}
        <Button variant="subtle" leftSection={<IconPlus size={16} />} w="fit-content"
          onClick={() => setRows([...rows, { id: 0, weekday: '0', branch_id: String(employee.branch.id), start_time: '08:00', end_time: '16:00' }])}>
          Agregar turno
        </Button>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => save.mutate(undefined)} loading={save.isPending}>Guardar turnos</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

/** Correction of a work day by the branch manager (2026 design, requisito 3.1.7b). */
function CorrectWorkDay({ workday, onClose }: { workday: WorkDay; onClose: () => void }) {
  const [checkIn, setCheckIn] = useState(ftime(workday.check_in))
  const [checkOut, setCheckOut] = useState(workday.check_out ? ftime(workday.check_out) : '')
  const [notes, setNotes] = useState(workday.notes ?? '')
  const save = useAction(() => api.patch(`/workdays/${workday.id}`, { check_in: checkIn, check_out: checkOut || null, notes: notes || null }),
    { success: 'Jornada corregida y confirmada', invalidate: [['workdays']], onSuccess: onClose })
  return (
    <Modal opened onClose={onClose} title={`Corregir jornada de ${workday.employee_name}, ${fdate(workday.day)}`}>
      <Stack>
        <Group grow>
          <TimeInput label="Entrada" value={checkIn} onChange={(e) => setCheckIn(e.currentTarget.value)} />
          <TimeInput label="Salida" value={checkOut} onChange={(e) => setCheckOut(e.currentTarget.value)} />
        </Group>
        <TextInput label="Observaciones" value={notes} onChange={(e) => setNotes(e.currentTarget.value)} />
        <Text size="xs" c="dimmed">El cambio queda en la auditoría con el valor anterior y el nuevo.</Text>
        <Group justify="flex-end"><Button onClick={() => save.mutate(undefined)} loading={save.isPending}>Guardar y confirmar</Button></Group>
      </Stack>
    </Modal>
  )
}

function WorkDays({ employees }: { employees: Employee[] }) {
  const { can, me } = useSession()
  // A branch manager controls the work days of their own branch; management, all of them.
  const controls = (w: WorkDay) => can('workdays.confirm') && (me.role === 'manager' || w.branch === me.branch_name)
  const [correcting, setCorrecting] = useState<WorkDay | null>(null)
  const [range, setRange] = useState<[string | null, string | null]>([isoDay(dayjs().subtract(13, 'day')), isoDay(new Date())])
  const [employee, setEmployee] = useState<string | null>(null)
  const [draft, setDraft] = useState({ employee_id: null as string | null, day: isoDay(new Date()) as string | null, check_in: '08:00', check_out: '' })
  const data = useQuery({ queryKey: ['workdays', range, employee], queryFn: () => api.get<WorkDay[]>('/workdays', { since: range[0], until: range[1], employee_id: employee }) })
  const options = employees.map((e) => ({ value: String(e.id), label: e.full_name }))
  const register = useAction(() => {
    const emp = employees.find((e) => String(e.id) === draft.employee_id)!
    return api.post('/workdays', { employee_id: emp.id, branch_id: emp.branch.id, day: draft.day, check_in: draft.check_in, check_out: draft.check_out || null })
  }, { success: 'Jornada registrada', invalidate: [['workdays']] })
  const checkOut = useAction((id: number) => api.patch(`/workdays/${id}/check-out`), { success: 'Salida registrada', invalidate: [['workdays']] })
  const confirm = useAction((id: number) => api.post(`/workdays/${id}/confirm`), { success: 'Jornada confirmada', invalidate: [['workdays']] })
  const total = (data.data ?? []).reduce((s, w) => s + (w.hours ?? 0), 0)
  return (
    <Stack>
      <Paper p="md">
        <Text fw={600} mb="xs">Registrar jornada</Text>
        <Group align="flex-end">
          <Select label="Empleado" data={options} value={draft.employee_id} onChange={(x) => setDraft({ ...draft, employee_id: x })} searchable w={220} />
          <DateInput label="Día" valueFormat="DD/MM/YYYY" value={draft.day} onChange={(x) => setDraft({ ...draft, day: x })} w={140} />
          <TimeInput label="Entrada" value={draft.check_in} onChange={(e) => setDraft({ ...draft, check_in: e.currentTarget.value })} />
          <TimeInput label="Salida" value={draft.check_out} onChange={(e) => setDraft({ ...draft, check_out: e.currentTarget.value })} />
          <Button onClick={() => register.mutate(undefined)} disabled={!draft.employee_id} loading={register.isPending}>Registrar</Button>
        </Group>
      </Paper>
      <Group>
        <DatePickerInput type="range" label="Período" valueFormat="DD/MM/YYYY" value={range} onChange={setRange} w={260} />
        <Select label="Empleado" data={options} value={employee} onChange={setEmployee} clearable searchable w={220} />
      </Group>
      <Paper>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Día</Table.Th><Table.Th>Empleado</Table.Th><Table.Th>Sucursal</Table.Th><Table.Th>Entrada</Table.Th><Table.Th>Salida</Table.Th><Table.Th ta="right">Horas</Table.Th><Table.Th>Control</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(data.data ?? []).map((w) => (
              <Table.Tr key={w.id}>
                <Table.Td className="num">{fdate(w.day)}</Table.Td><Table.Td>{w.employee_name}</Table.Td><Table.Td>{w.branch}</Table.Td>
                <Table.Td className="num">{ftime(w.check_in)}</Table.Td>
                <Table.Td className="num">{w.check_out ? ftime(w.check_out)
                  // The button marks the time of now: on another day it would be wrong, and "Corregir" asks for it.
                  : w.day === isoDay(dayjs()) ? <Button size="compact-xs" variant="light" onClick={() => checkOut.mutate(w.id)}>Marcar salida</Button>
                    : <Text size="xs" c="var(--bad)">Sin salida</Text>}</Table.Td>
                <Table.Td ta="right" className="num">{w.hours?.toFixed(1) ?? '—'}</Table.Td>
                <Table.Td>
                  <Group gap={4} wrap="nowrap">
                    {w.confirmed_at ? <Text size="xs" c="var(--good)" title={`${w.confirmed_by}, ${fdatetime(w.confirmed_at)}`}>Confirmada</Text>
                      : controls(w) && w.check_out ? <Button size="compact-xs" variant="light" onClick={() => confirm.mutate(w.id)}>Confirmar</Button>
                        : <Text size="xs" c="dimmed">Pendiente</Text>}
                    {controls(w) && <Button size="compact-xs" variant="subtle" onClick={() => setCorrecting(w)}>Corregir</Button>}
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
        {data.data?.length === 0 && <Empty>Sin jornadas en ese período.</Empty>}
      </Paper>
      <Text size="sm" c="dimmed">Total: {total.toFixed(1)} horas. Sirve de base para la liquidación de sueldos, que hace el estudio contable.</Text>
      {correcting && <CorrectWorkDay workday={correcting} onClose={() => setCorrecting(null)} />}
    </Stack>
  )
}

export default function Staff() {
  const { can } = useSession()
  const [branch, setBranch] = useState<string | null>('')
  const [editing, setEditing] = useState<Employee | 'new' | null>(null)
  const [shifts, setShifts] = useState<Employee | null>(null)
  const employees = useQuery({ queryKey: ['employees', branch], queryFn: () => api.get<Employee[]>('/employees', { branch_id: branch || undefined }) })
  return (
    <>
      <PageHeader title="Personal y turnos" description="Datos, turnos semanales y jornadas trabajadas del personal."
        actions={can('staff.write') && <Button leftSection={<IconPlus size={18} />} onClick={() => setEditing('new')}>Nuevo empleado</Button>} />
      <Tabs defaultValue="personal">
        <Tabs.List mb="md"><Tabs.Tab value="personal">Personal</Tabs.Tab><Tabs.Tab value="jornadas">Jornadas</Tabs.Tab></Tabs.List>
        <Tabs.Panel value="personal">
          <BranchSelect allowAll value={branch} onChange={setBranch} w={220} mb="md" />
          <Paper>
            <CardTable>
              <Table.Thead><Table.Tr><Table.Th>Empleado</Table.Th><Table.Th>Puesto</Table.Th><Table.Th>Sucursal</Table.Th><Table.Th>Turnos</Table.Th><Table.Th>Contacto</Table.Th><Table.Th /></Table.Tr></Table.Thead>
              <Table.Tbody>
                {(employees.data ?? []).map((e) => (
                  <Table.Tr key={e.id}>
                    <Table.Td fw={500}>{e.last_name}, {e.first_name}</Table.Td>
                    <Table.Td>{ROLE_LABEL[e.job]}</Table.Td>
                    <Table.Td>{e.branch.name}</Table.Td>
                    <Table.Td>
                      <Text size="sm">{e.shifts.length ? e.shifts.map((s) => `${WEEKDAYS[s.weekday].slice(0, 3)} ${ftime(s.start_time)}-${ftime(s.end_time)}`).join(', ') : 'Sin turnos'}</Text>
                    </Table.Td>
                    <Table.Td><Text size="sm" className="num" style={{ whiteSpace: 'nowrap' }}>{e.phone}</Text></Table.Td>
                    <Table.Td>
                      {can('staff.write') && (
                        <Group gap={4} wrap="nowrap" justify="flex-end">
                          <Button size="compact-sm" variant="subtle" onClick={() => setShifts(e)}>Turnos</Button>
                          <Button size="compact-sm" variant="subtle" onClick={() => setEditing(e)}>Editar</Button>
                        </Group>
                      )}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </CardTable>
          </Paper>
        </Tabs.Panel>
        <Tabs.Panel value="jornadas"><WorkDays employees={employees.data ?? []} /></Tabs.Panel>
      </Tabs>
      {editing && <EmployeeModal employee={editing === 'new' ? undefined : editing} onClose={() => setEditing(null)} />}
      {shifts && <ShiftsModal employee={shifts} onClose={() => setShifts(null)} />}
    </>
  )
}
