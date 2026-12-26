import { ActionIcon, Badge, Button, Group, Modal, Paper, SegmentedControl, Select, Stack, Table, Text, Textarea, TextInput } from '@mantine/core'
import { DateInput } from '@mantine/dates'
import { modals } from '@mantine/modals'
import { IconPencil, IconPlus, IconTrash } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import { askText, BranchSelect, CardTable, Empty, PageHeader, useAction } from '../components'
import { fdate, fdatetime, ROLE_LABEL } from '../format'
import { useSession } from '../session'
import type { Role, Task } from '../types'

const STATUS = { pending: { label: 'Pendiente', color: 'yellow' }, done: { label: 'Hecha, sin supervisar', color: 'blue' }, supervised: { label: 'Supervisada', color: 'green' } }

/** A manager assigns tasks to anyone. The rest write down their own ("Mis tareas del día", prototype 2026). */
function TaskForm({ task, onClose }: { task?: Task; onClose: () => void }) {
  const { me, can, branchId } = useSession()
  const assigns = can('tasks.assign') && !task
  const users = useQuery({ queryKey: ['staff-users'], queryFn: () => api.get<{ id: number; name: string; role: Role }[]>('/staff-users'), enabled: assigns })
  const [v, setV] = useState({ title: task?.title ?? '', description: task?.description ?? '', due_on: task?.due_on ?? null as string | null,
    assigned_to_id: assigns ? null : String(me.id) as string | null, branch_id: String(branchId) })
  const { title, description, due_on } = v
  const save = useAction(() => (task ? api.patch(`/tasks/${task.id}`, { title, description, due_on })
    : api.post('/tasks', { ...v, assigned_to_id: Number(v.assigned_to_id), branch_id: Number(v.branch_id) })), {
    success: task ? 'Tarea guardada' : assigns && Number(v.assigned_to_id) !== me.id ? 'Tarea asignada; se avisó a la persona' : 'Tarea anotada',
    invalidate: [['tasks']], onSuccess: onClose,
  })
  const label = task ? 'Guardar' : assigns ? 'Asignar' : 'Anotar'
  return (
    <Modal opened onClose={onClose} title={task ? 'Editar tarea' : assigns ? 'Asignar tarea' : 'Anotar una tarea'}>
      <Stack>
        <TextInput label="Tarea" required value={title} onChange={(e) => setV({ ...v, title: e.currentTarget.value })} />
        <Textarea label="Detalle" value={description} onChange={(e) => setV({ ...v, description: e.currentTarget.value })} />
        {assigns && (
          <Select label="Responsable" required searchable value={v.assigned_to_id} onChange={(x) => setV({ ...v, assigned_to_id: x })}
            data={(users.data ?? []).map((u) => ({ value: String(u.id), label: `${u.name} (${ROLE_LABEL[u.role]})` }))} />
        )}
        <Group grow>
          {assigns && <BranchSelect label="Sucursal" value={v.branch_id} onChange={(x) => setV({ ...v, branch_id: x ?? v.branch_id })} />}
          <DateInput label="Vence" valueFormat="DD/MM/YYYY" clearable value={due_on} onChange={(x) => setV({ ...v, due_on: x })} />
        </Group>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => save.mutate(undefined)} disabled={title.trim().length < 3 || !v.assigned_to_id} loading={save.isPending}>{label}</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

/** RSW 10.1.3: tasks assigned by the branch manager and the record of their supervision. */
export default function Tasks() {
  const { me, can } = useSession()
  const [status, setStatus] = useState('pending')
  const [editing, setEditing] = useState<Task | 'new' | null>(null)
  const tasks = useQuery({ queryKey: ['tasks', status], queryFn: () => api.get<Task[]>('/tasks', { status: status === 'all' ? undefined : status }) })
  const done = useAction((id: number) => api.post(`/tasks/${id}/done`), { success: 'Tarea completada', invalidate: [['tasks']] })
  const remove = useAction((id: number) => api.delete(`/tasks/${id}`), { success: 'Tarea borrada', invalidate: [['tasks']] })
  const askRemove = (t: Task) => modals.openConfirmModal({ title: 'Borrar la tarea', children: <Text size="sm">{t.title}</Text>,
    labels: { confirm: 'Borrar', cancel: 'Volver' }, confirmProps: { color: 'red' }, onConfirm: () => remove.mutate(t.id) })
  const supervise = useAction(({ id, note }: { id: number; note: string }) => api.post(`/tasks/${id}/supervise`, { note }),
    { success: 'Supervisión registrada', invalidate: [['tasks']] })
  const askSupervise = (t: Task) => askText({ title: `Supervisar: ${t.title}`, label: 'Observación', confirm: 'Registrar supervisión', optional: true },
    (note) => supervise.mutate({ id: t.id, note }))
  return (
    <>
      <PageHeader title="Tareas" description={can('tasks.assign') ? 'Tareas del personal y la constancia de su supervisión.' : 'Las que te asignaron y las que anotaste vos.'}
        actions={<Button leftSection={<IconPlus size={18} />} onClick={() => setEditing('new')}>{can('tasks.assign') ? 'Asignar tarea' : 'Anotar tarea'}</Button>} />
      <SegmentedControl mb="md" value={status} onChange={setStatus}
        data={[{ value: 'pending', label: 'Pendientes' }, { value: 'done', label: 'Para supervisar' }, { value: 'supervised', label: 'Supervisadas' }, { value: 'all', label: 'Todas' }]} />
      <Paper>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Tarea</Table.Th><Table.Th>Responsable</Table.Th><Table.Th>Vence</Table.Th><Table.Th>Estado</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(tasks.data ?? []).map((t) => (
              <Table.Tr key={t.id}>
                <Table.Td><Text fw={500}>{t.title}</Text>{t.description && <Text size="sm" c="dimmed">{t.description}</Text>}
                  {t.supervision_note && <Text size="sm" c="var(--good)">Supervisó {t.supervised_by} el {fdatetime(t.supervised_at)}: {t.supervision_note}</Text>}</Table.Td>
                <Table.Td>{t.assigned_to}<Text size="xs" c="dimmed">{t.branch}</Text></Table.Td>
                <Table.Td className="num">{fdate(t.due_on)}</Table.Td>
                <Table.Td><Badge color={STATUS[t.status].color} variant="light">{STATUS[t.status].label}</Badge></Table.Td>
                <Table.Td ta="right">
                  <Group gap={4} justify="flex-end" wrap="nowrap" className="cell-end">
                  {t.status === 'pending' && (t.created_by_id === me.id || can('tasks.assign')) && (
                    <>
                      <ActionIcon variant="subtle" color="gray" aria-label={`Editar: ${t.title}`} onClick={() => setEditing(t)}><IconPencil size={17} /></ActionIcon>
                      <ActionIcon variant="subtle" color="gray" aria-label={`Borrar: ${t.title}`} onClick={() => askRemove(t)}><IconTrash size={17} /></ActionIcon>
                    </>
                  )}
                  {t.status === 'pending' && (t.assigned_to_id === me.id || can('tasks.assign')) && <Button size="compact-sm" onClick={() => done.mutate(t.id)}>Marcar hecha</Button>}
                  {t.status === 'done' && can('tasks.assign') && <Button size="compact-sm" variant="light" onClick={() => askSupervise(t)}>Supervisar</Button>}
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
        {tasks.data?.length === 0 && <Empty>No hay tareas en esta lista.</Empty>}
      </Paper>
      {editing && <TaskForm task={editing === 'new' ? undefined : editing} onClose={() => setEditing(null)} />}
    </>
  )
}
