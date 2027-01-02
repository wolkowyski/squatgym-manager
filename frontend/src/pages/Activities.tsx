import { Alert, Button, Group, Image, Modal, NumberInput, Paper, SegmentedControl, SimpleGrid, Stack, Text, Textarea, TextInput } from '@mantine/core'
import { IconPlus } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import { useAction } from '../components'
import { dayList, money } from '../format'
import { activityPicture, PhotoField } from '../Picture'
import Plate from '../Plate'
import { activityColor } from '../theme'
import type { Activity, Gym } from '../types'

const KIND = { gym: 'Sala, sin horario', group: 'Clase con cupo' }

/** "Catálogo de clases" of the prototype: what the gym offers and what each month costs. */
export default function Activities({ onClose }: { onClose: () => void }) {
  const [editing, setEditing] = useState<Partial<Activity> | null>(null)
  const list = useQuery({ queryKey: ['activities'], queryFn: () => api.get<Activity[]>('/activities') })
  const gym = useQuery({ queryKey: ['gym'], queryFn: () => api.get<Gym>('/gym') })
  const days = Object.fromEntries((gym.data?.activities ?? []).map((a) => [a.id, dayList(a.days)]))
  const save = useAction((a: Partial<Activity>) => (a.id ? api.put(`/activities/${a.id}`, a) : api.post('/activities', a)), {
    success: 'Actividad guardada', invalidate: [['activities'], ['gym'], ['members'], ['member'], ['account'], ['classes']], onSuccess: () => setEditing(null),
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
          {editing.id && <PhotoField path={`/activities/${editing.id}`} src={activityPicture(editing.name ?? '', editing.picture_id ?? null)} hasPhoto={!!editing.picture_id}
            invalidate={[['activities'], ['gym']]} onChange={(picture_id) => setEditing({ ...editing, picture_id })} />}
          {dearer && <Alert color="yellow">El precio nuevo vale desde ahora, también para los meses que se deben. Los pagos ya registrados no cambian.</Alert>}
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setEditing(null)}>Volver</Button>
            <Button onClick={() => save.mutate(editing)} loading={save.isPending} disabled={(editing.name ?? '').trim().length < 3 || !Number(editing.monthly_fee)}>Guardar</Button>
          </Group>
        </Stack>
      ) : (
        <Stack>
          <SimpleGrid cols={{ base: 1, xs: 2 }}>
            {(list.data ?? []).map((a) => (
              <Paper key={a.id} withBorder className="lift" style={{ overflow: 'hidden' }}>
                <Image src={activityPicture(a.name, a.picture_id)} alt="" h={130} fit="cover" />
                <Stack p="md" gap={6}>
                  <Group gap="sm" wrap="nowrap"><Plate size={24} color={activityColor(a.name)} ring="var(--mantine-color-body)" /><Text fw={600} fz="lg">{a.name}</Text></Group>
                  <Text size="sm" c="var(--muted)">{KIND[a.kind as keyof typeof KIND]}{days[a.id] && `: ${days[a.id]}`}</Text>
                  <Group justify="space-between" wrap="nowrap">
                    <Text className="num"><Text span fw={600}>{money(a.monthly_fee)}</Text> <Text span size="sm" c="var(--muted)">por mes</Text></Text>
                    <Button size="compact-sm" variant="subtle" onClick={() => setEditing(a)}>Editar</Button>
                  </Group>
                </Stack>
              </Paper>
            ))}
          </SimpleGrid>
          <Group justify="flex-end"><Button leftSection={<IconPlus size={18} />} onClick={() => setEditing({ kind: 'group' })}>Nueva actividad</Button></Group>
        </Stack>
      )}
    </Modal>
  )
}
