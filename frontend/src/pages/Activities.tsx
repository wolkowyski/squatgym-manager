import { Alert, Button, Group, Modal, NumberInput, SegmentedControl, Stack, Table, Text, Textarea, TextInput } from '@mantine/core'
import { IconPlus } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import { CardTable, useAction } from '../components'
import { money } from '../format'
import Plate from '../Plate'
import { activityColor } from '../theme'
import type { Activity } from '../types'

const KIND = { gym: 'Sala, sin horario', group: 'Clase con cupo' }

/** "Catálogo de clases" of the prototype: what the gym offers and what each month costs. */
export default function Activities({ onClose }: { onClose: () => void }) {
  const [editing, setEditing] = useState<Partial<Activity> | null>(null)
  const list = useQuery({ queryKey: ['activities'], queryFn: () => api.get<Activity[]>('/activities') })
  const save = useAction((a: Partial<Activity>) => (a.id ? api.put(`/activities/${a.id}`, a) : api.post('/activities', a)), {
    success: 'Actividad guardada', invalidate: [['activities'], ['members'], ['member'], ['account'], ['classes']], onSuccess: () => setEditing(null),
  })
  const before = list.data?.find((a) => a.id === editing?.id)
  const dearer = before && Number(before.monthly_fee) !== Number(editing?.monthly_fee)
  return (
    <Modal opened onClose={onClose} title={editing ? (editing.id ? `Editar ${before?.name}` : 'Nueva actividad') : 'Actividades y precios'} size="lg">
      {editing ? (
        <Stack>
          <TextInput label="Nombre" required value={editing.name ?? ''} onChange={(e) => setEditing({ ...editing, name: e.currentTarget.value })} />
          <SegmentedControl value={editing.kind} onChange={(kind) => setEditing({ ...editing, kind })} aria-label="Tipo de actividad"
            data={Object.entries(KIND).map(([value, label]) => ({ value, label }))} />
          <Textarea label="Descripción" description="La lee el socio en su plan" value={editing.description ?? ''} onChange={(e) => setEditing({ ...editing, description: e.currentTarget.value })} />
          <NumberInput label="Cuota mensual" required prefix="$ " thousandSeparator="." decimalSeparator="," decimalScale={2} min={1}
            value={editing.monthly_fee ? Number(editing.monthly_fee) : ''} onChange={(v) => setEditing({ ...editing, monthly_fee: String(v) })} />
          {dearer && <Alert color="yellow">El precio nuevo vale desde ahora, también para los meses que se deben. Los pagos ya registrados no cambian.</Alert>}
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setEditing(null)}>Volver</Button>
            <Button onClick={() => save.mutate(editing)} loading={save.isPending} disabled={(editing.name ?? '').trim().length < 3 || !Number(editing.monthly_fee)}>Guardar</Button>
          </Group>
        </Stack>
      ) : (
        <Stack>
          <CardTable>
            <Table.Thead><Table.Tr><Table.Th>Actividad</Table.Th><Table.Th>Tipo</Table.Th><Table.Th ta="right">Por mes</Table.Th><Table.Th /></Table.Tr></Table.Thead>
            <Table.Tbody>
              {(list.data ?? []).map((a) => (
                <Table.Tr key={a.id}>
                  <Table.Td><Group gap="sm" wrap="nowrap"><Plate size={24} color={activityColor(a.name)} ring="var(--mantine-color-body)" /><Text fw={600}>{a.name}</Text></Group></Table.Td>
                  <Table.Td>{KIND[a.kind as keyof typeof KIND]}</Table.Td>
                  <Table.Td ta="right" className="num">{money(a.monthly_fee)}</Table.Td>
                  <Table.Td ta="right"><Button size="compact-sm" variant="subtle" onClick={() => setEditing(a)}>Editar</Button></Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </CardTable>
          <Group justify="flex-end"><Button leftSection={<IconPlus size={18} />} onClick={() => setEditing({ kind: 'group' })}>Nueva actividad</Button></Group>
        </Stack>
      )}
    </Modal>
  )
}
