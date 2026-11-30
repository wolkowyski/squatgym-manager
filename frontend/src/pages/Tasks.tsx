import { Badge, Button, Group, Modal, Paper, SegmentedControl, Select, Stack, Table, Text, Textarea, TextInput } from '@mantine/core'
import { DateInput } from '@mantine/dates'
import { modals } from '@mantine/modals'
import { IconPlus } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import { BranchSelect, Empty, PageHeader, useAction } from '../components'
import { fdate, fdatetime, ROLE_LABEL } from '../format'
import { useSession } from '../session'
import type { Role, Task } from '../types'

const STATUS = { pending: { label: 'Pendiente', color: 'yellow' }, done: { label: 'Hecha, sin supervisar', color: 'blue' }, supervised: { label: 'Supervisada', color: 'green' } }

function NewTask({ onClose }: { onClose: () => void }) {
  const { branchId } = useSession()
  const users = useQuery({ queryKey: ['staff-users'], queryFn: () => api.get<{ id: number; name: string; role: Role }[]>('/staff-users') })
  const [v, setV] = useState({ title: '', description: '', assigned_to_id: null as string | null, branch_id: String(branchId), due_on: null as string | null })
  const create = useAction(() => api.post('/tasks', { ...v, assigned_to_id: Number(v.assigned_to_id), branch_id: Number(v.branch_id) }),
    { success: 'Tarea asignada; se avisó a la persona', invalidate: [['tasks']], onSuccess: onClose })
  return (
    <Modal opened onClose={onClose} title="Asignar tarea">
      <Stack>
        <TextInput label="Tarea" required value={v.title} onChange={(e) => setV({ ...v, title: e.currentTarget.value })} />
        <Textarea label="Detalle" value={v.description} onChange={(e) => setV({ ...v, description: e.currentTarget.value })} />
        <Select label="Responsable" required searchable value={v.assigned_to_id} onChange={(x) => setV({ ...v, assigned_to_id: x })}
          data={(users.data ?? []).map((u) => ({ value: String(u.id), label: `${u.name} (${ROLE_LABEL[u.role]})` }))} />
        <Group grow>
          <BranchSelect label="Sucursal" value={v.branch_id} onChange={(x) => setV({ ...v, branch_id: x ?? v.branch_id })} />
          <DateInput label="Vence" valueFormat="DD/MM/YYYY" clearable value={v.due_on} onChange={(x) => setV({ ...v, due_on: x })} />
        </Group>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => create.mutate(undefined)} disabled={!v.title || !v.assigned_to_id} loading={create.isPending}>Asignar</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

/** RSW 10.1.3: tasks assigned by the branch manager and the record of their supervision. */
export default function Tasks() {
  const { me, can } = useSession()
  const [status, setStatus] = useState('pending')
  const [creating, setCreating] = useState(false)
  const tasks = useQuery({ queryKey: ['tasks', status], queryFn: () => api.get<Task[]>('/tasks', { status: status === 'all' ? undefined : status }) })
  const done = useAction((id: number) => api.post(`/tasks/${id}/done`), { success: 'Tarea completada', invalidate: [['tasks']] })
  const supervise = useAction(({ id, note }: { id: number; note: string }) => api.post(`/tasks/${id}/supervise`, { note }),
    { success: 'Supervisión registrada', invalidate: [['tasks']] })
  const askSupervise = (t: Task) => {
    let note = ''
    modals.openConfirmModal({
      title: `Supervisar: ${t.title}`, labels: { confirm: 'Registrar supervisión', cancel: 'Volver' },
      children: <Textarea label="Observación" onChange={(e) => { note = e.currentTarget.value }} />,
      onConfirm: () => supervise.mutate({ id: t.id, note }),
    })
  }
  return (
    <>
      <PageHeader title="Tareas" description={can('tasks.assign') ? 'Tareas del personal y la constancia de su supervisión.' : 'Las tareas que te asignaron.'}
        actions={can('tasks.assign') && <Button leftSection={<IconPlus size={18} />} onClick={() => setCreating(true)}>Asignar tarea</Button>} />
      <SegmentedControl mb="md" value={status} onChange={setStatus}
        data={[{ value: 'pending', label: 'Pendientes' }, { value: 'done', label: 'Para supervisar' }, { value: 'supervised', label: 'Supervisadas' }, { value: 'all', label: 'Todas' }]} />
      <Paper withBorder>
        <Table>
          <Table.Thead><Table.Tr><Table.Th>Tarea</Table.Th><Table.Th>Responsable</Table.Th><Table.Th>Vence</Table.Th><Table.Th>Estado</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(tasks.data ?? []).map((t) => (
              <Table.Tr key={t.id}>
                <Table.Td><Text fw={500}>{t.title}</Text>{t.description && <Text size="sm" c="dimmed">{t.description}</Text>}
                  {t.supervision_note && <Text size="sm" c="green.8">Supervisó {t.supervised_by} el {fdatetime(t.supervised_at)}: {t.supervision_note}</Text>}</Table.Td>
                <Table.Td>{t.assigned_to}<Text size="xs" c="dimmed">{t.branch}</Text></Table.Td>
                <Table.Td className="num">{fdate(t.due_on)}</Table.Td>
                <Table.Td><Badge color={STATUS[t.status].color} variant="light">{STATUS[t.status].label}</Badge></Table.Td>
                <Table.Td ta="right">
                  {t.status === 'pending' && (t.assigned_to_id === me.id || can('tasks.assign')) && <Button size="compact-sm" onClick={() => done.mutate(t.id)}>Marcar hecha</Button>}
                  {t.status === 'done' && can('tasks.assign') && <Button size="compact-sm" variant="light" onClick={() => askSupervise(t)}>Supervisar</Button>}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {tasks.data?.length === 0 && <Empty>No hay tareas en esta lista.</Empty>}
      </Paper>
      {creating && <NewTask onClose={() => setCreating(false)} />}
    </>
  )
}
