import { ActionIcon, Badge, Button, Group, Modal, NumberInput, Paper, Select, Stack, Table, Tabs, Text, TextInput } from '@mantine/core'
import { IconArrowDown, IconArrowUp, IconPlus, IconTrash } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import { Empty, PageHeader, useAction } from '../components'
import { fdatetime } from '../format'
import { useSession } from '../session'
import type { ClassPlan, Exercise, Intensity } from '../types'

export const INTENSITY: Record<Intensity, { label: string; color: string }> = {
  low: { label: 'Baja', color: 'green' }, medium: { label: 'Media', color: 'yellow' }, high: { label: 'Alta', color: 'red' },
}
const INTENSITY_OPTIONS = Object.entries(INTENSITY).map(([value, { label }]) => ({ value, label }))

type Line = { exercise_id: number; duration_min: number; sets: number; intensity: Intensity }

/** Planificación de clase (crear o modificar): an ordered list of exercises from the catalog;
 * each line starts with the catalog values and can be adjusted. */
function PlanEditor({ plan, catalog, onClose }: { plan?: ClassPlan; catalog: Exercise[]; onClose: () => void }) {
  const { me } = useSession()
  const [name, setName] = useState(plan?.name ?? '')
  const [teacher, setTeacher] = useState<string | null>(plan ? String(plan.teacher_id) : null)
  const [lines, setLines] = useState<Line[]>(plan?.items.map(({ exercise_id, duration_min, sets, intensity }) => ({ exercise_id, duration_min, sets, intensity: intensity as Intensity })) ?? [])
  const [adding, setAdding] = useState<string | null>(null)
  const teachers = useQuery({ queryKey: ['teachers'], queryFn: () => api.get<{ id: number; name: string }[]>('/teachers'), enabled: me.role !== 'teacher' })
  const byId = new Map(catalog.map((e) => [e.id, e]))
  const save = useAction(() => {
    const body = { name, items: lines, teacher_id: teacher ? Number(teacher) : null }
    return plan ? api.put(`/plans/${plan.id}`, body) : api.post('/plans', body)
  }, { success: 'Planificación guardada', invalidate: [['plans'], ['class'], ['classes']], onSuccess: onClose })
  const set = (i: number, line: Partial<Line>) => setLines(lines.map((l, j) => (j === i ? { ...l, ...line } : l)))
  const move = (i: number, d: number) => {
    const next = [...lines]
    ;[next[i], next[i + d]] = [next[i + d], next[i]]
    setLines(next)
  }
  const add = (id: string | null) => {
    const e = id ? byId.get(Number(id)) : undefined
    if (e) setLines([...lines, { exercise_id: e.id, duration_min: e.duration_min, sets: e.sets, intensity: e.intensity }])
    setAdding(null)
  }
  const minutes = lines.reduce((s, l) => s + (l.duration_min || 0), 0)

  return (
    <Modal opened onClose={onClose} title={plan ? 'Modificar planificación' : 'Nueva planificación'} size="xl">
      <Stack>
        <Group grow align="flex-start">
          <TextInput label="Nombre de la planificación" value={name} onChange={(e) => setName(e.currentTarget.value)} />
          {me.role !== 'teacher' && (
            <Select label="Profesor" data={(teachers.data ?? []).map((t) => ({ value: String(t.id), label: t.name }))} value={teacher} onChange={setTeacher} />
          )}
        </Group>
        <Group gap="xl">
          <Text size="sm"><b className="num">{lines.length}</b> ejercicios</Text>
          <Text size="sm">Carga estimada: <b className="num">{minutes} min</b></Text>
        </Group>
        <Table>
          <Table.Thead><Table.Tr><Table.Th>Orden</Table.Th><Table.Th>Ejercicio</Table.Th><Table.Th>Minutos</Table.Th><Table.Th>Series</Table.Th><Table.Th>Intensidad</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {lines.map((l, i) => (
              <Table.Tr key={`${l.exercise_id}-${i}`}>
                <Table.Td className="num">{i + 1}</Table.Td>
                <Table.Td>{byId.get(l.exercise_id)?.name ?? `Ejercicio ${l.exercise_id}`}</Table.Td>
                <Table.Td><NumberInput size="xs" w={70} min={1} max={120} value={l.duration_min} onChange={(v) => set(i, { duration_min: Number(v) })} /></Table.Td>
                <Table.Td><NumberInput size="xs" w={60} min={1} max={20} value={l.sets} onChange={(v) => set(i, { sets: Number(v) })} /></Table.Td>
                <Table.Td><Select size="xs" w={100} data={INTENSITY_OPTIONS} value={l.intensity} allowDeselect={false} onChange={(v) => set(i, { intensity: v as Intensity })} /></Table.Td>
                <Table.Td>
                  <Group gap={2} wrap="nowrap">
                    <ActionIcon size="sm" variant="subtle" aria-label="Subir" disabled={i === 0} onClick={() => move(i, -1)}><IconArrowUp size={14} /></ActionIcon>
                    <ActionIcon size="sm" variant="subtle" aria-label="Bajar" disabled={i === lines.length - 1} onClick={() => move(i, 1)}><IconArrowDown size={14} /></ActionIcon>
                    <ActionIcon size="sm" variant="subtle" color="red" aria-label="Quitar" onClick={() => setLines(lines.filter((_, j) => j !== i))}><IconTrash size={14} /></ActionIcon>
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {lines.length === 0 && <Text size="sm" c="dimmed">Todavía no hay ejercicios cargados.</Text>}
        <Select placeholder="Agregar ejercicio del catálogo" searchable value={adding} onChange={add}
          data={catalog.filter((e) => e.active).map((e) => ({ value: String(e.id), label: e.name }))} />
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => save.mutate(undefined)} loading={save.isPending} disabled={name.trim().length < 3 || !lines.length}>Guardar planificación</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

function PlansList({ catalog }: { catalog: Exercise[] }) {
  const { me } = useSession()
  const [editing, setEditing] = useState<ClassPlan | 'new' | null>(null)
  const plans = useQuery({ queryKey: ['plans'], queryFn: () => api.get<ClassPlan[]>('/plans') })
  const remove = useAction((id: number) => api.delete(`/plans/${id}`), { success: 'Planificación eliminada', invalidate: [['plans']] })
  return (
    <Stack>
      <Button leftSection={<IconPlus size={18} />} onClick={() => setEditing('new')} w="fit-content">Crear planificación</Button>
      <Paper withBorder>
        <Table>
          <Table.Thead><Table.Tr><Table.Th>Planificación</Table.Th>{me.role !== 'teacher' && <Table.Th>Profesor</Table.Th>}<Table.Th ta="right">Ejercicios</Table.Th><Table.Th ta="right">Duración</Table.Th><Table.Th ta="right">Clases próximas</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(plans.data ?? []).map((p) => (
              <Table.Tr key={p.id}>
                <Table.Td><Text fw={600}>{p.name}</Text><Text size="xs" c="dimmed">Modificada el {fdatetime(p.updated_at)}</Text></Table.Td>
                {me.role !== 'teacher' && <Table.Td>{p.teacher_name}</Table.Td>}
                <Table.Td ta="right" className="num">{p.items.length}</Table.Td>
                <Table.Td ta="right" className="num">{p.total_minutes} min</Table.Td>
                <Table.Td ta="right" className="num">{p.upcoming_classes}</Table.Td>
                <Table.Td>
                  <Group gap={4} justify="flex-end" wrap="nowrap">
                    <Button size="compact-sm" variant="subtle" onClick={() => setEditing(p)}>Modificar</Button>
                    <Button size="compact-sm" variant="subtle" color="red" onClick={() => remove.mutate(p.id)}>Eliminar</Button>
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {plans.data?.length === 0 && <Empty>Todavía no hay planificaciones.</Empty>}
      </Paper>
      {editing && <PlanEditor plan={editing === 'new' ? undefined : editing} catalog={catalog} onClose={() => setEditing(null)} />}
    </Stack>
  )
}

function Catalog({ catalog }: { catalog: Exercise[] }) {
  const [draft, setDraft] = useState<Exercise | null>(null)
  const save = useAction((e: Exercise) => (e.id
    ? api.patch(`/exercises/${e.id}`, { name: e.name, duration_min: e.duration_min, sets: e.sets, intensity: e.intensity })
    : api.post('/exercises', { name: e.name, duration_min: e.duration_min, sets: e.sets, intensity: e.intensity })),
  { success: 'Ejercicio guardado', invalidate: [['exercises']], onSuccess: () => setDraft(null) })
  const retire = useAction((e: Exercise) => api.patch(`/exercises/${e.id}`, { active: false }), { success: 'Ejercicio dado de baja', invalidate: [['exercises']] })
  return (
    <Stack>
      <Button leftSection={<IconPlus size={18} />} w="fit-content" onClick={() => setDraft({ id: 0, name: '', duration_min: 5, sets: 3, intensity: 'medium', active: true })}>Agregar ejercicio</Button>
      <Paper withBorder>
        <Table>
          <Table.Thead><Table.Tr><Table.Th>Nombre</Table.Th><Table.Th ta="right">Minutos</Table.Th><Table.Th ta="right">Series</Table.Th><Table.Th>Intensidad</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {catalog.map((e) => (
              <Table.Tr key={e.id}>
                <Table.Td>{e.name}</Table.Td>
                <Table.Td ta="right" className="num">{e.duration_min}</Table.Td>
                <Table.Td ta="right" className="num">{e.sets}</Table.Td>
                <Table.Td><Badge color={INTENSITY[e.intensity].color} variant="light">{INTENSITY[e.intensity].label}</Badge></Table.Td>
                <Table.Td>
                  <Group gap={4} justify="flex-end" wrap="nowrap">
                    <Button size="compact-sm" variant="subtle" onClick={() => setDraft(e)}>Modificar</Button>
                    <Button size="compact-sm" variant="subtle" color="red" onClick={() => retire.mutate(e)}>Dar de baja</Button>
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Paper>
      <Text size="xs" c="dimmed">Dar de baja un ejercicio lo saca del catálogo; las planificaciones que ya lo usan lo conservan.</Text>
      {draft && (
        <Modal opened onClose={() => setDraft(null)} title={draft.id ? 'Modificar ejercicio' : 'Nuevo ejercicio'}>
          <Stack>
            <TextInput label="Nombre del ejercicio" value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.currentTarget.value })} />
            <Group grow>
              <NumberInput label="Minutos" min={1} max={120} value={draft.duration_min} onChange={(v) => setDraft({ ...draft, duration_min: Number(v) })} />
              <NumberInput label="Series" min={1} max={20} value={draft.sets} onChange={(v) => setDraft({ ...draft, sets: Number(v) })} />
              <Select label="Intensidad" data={INTENSITY_OPTIONS} value={draft.intensity} allowDeselect={false} onChange={(v) => setDraft({ ...draft, intensity: v as Intensity })} />
            </Group>
            <Group justify="flex-end"><Button onClick={() => save.mutate(draft)} loading={save.isPending} disabled={draft.name.trim().length < 3}>Guardar</Button></Group>
          </Stack>
        </Modal>
      )}
    </Stack>
  )
}

/** Class planning, from the teacher screens of the 2026 prototype. */
export default function Plans() {
  const catalog = useQuery({ queryKey: ['exercises'], queryFn: () => api.get<Exercise[]>('/exercises') })
  return (
    <>
      <PageHeader title="Planificaciones" description="Armá la planificación de tus clases con los ejercicios del catálogo y asignala desde cada clase." />
      <Tabs defaultValue="planes" keepMounted={false}>
        <Tabs.List mb="md"><Tabs.Tab value="planes">Planificaciones</Tabs.Tab><Tabs.Tab value="catalogo">Catálogo de ejercicios</Tabs.Tab></Tabs.List>
        <Tabs.Panel value="planes"><PlansList catalog={catalog.data ?? []} /></Tabs.Panel>
        <Tabs.Panel value="catalogo"><Catalog catalog={catalog.data ?? []} /></Tabs.Panel>
      </Tabs>
    </>
  )
}
