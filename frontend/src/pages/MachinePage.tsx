import { Badge, Button, Grid, Group, Modal, NumberInput, Paper, Select, SimpleGrid, Stack, Table, Text, Textarea, TextInput, Timeline, Title } from '@mantine/core'
import { DateInput } from '@mantine/dates'
import { modals } from '@mantine/modals'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api'
import { Empty, useAction } from '../components'
import { fdate, fdatetime, MACHINE_STATUS, money } from '../format'
import { useSession } from '../session'
import type { Incident, Machine, Maintenance } from '../types'
import { ReportIncident } from './Machines'

function MaintenanceModal({ machine, onClose }: { machine: Machine; onClose: () => void }) {
  const [v, setV] = useState({ done_on: new Date().toISOString().slice(0, 10) as string | null, kind: 'preventive' as string | null,
    description: '', cost: '' as number | string, done_by: '', next_service_on: null as string | null })
  const save = useAction(() => api.post('/maintenances', { ...v, machine_id: machine.id, cost: v.cost === '' ? null : v.cost }),
    { success: 'Mantenimiento registrado', invalidate: [['machine'], ['machines']], onSuccess: onClose })
  return (
    <Modal opened onClose={onClose} title={`Mantenimiento de ${machine.code}`}>
      <Stack>
        <SimpleGrid cols={2}>
          <DateInput label="Fecha" valueFormat="DD/MM/YYYY" value={v.done_on} onChange={(x) => setV({ ...v, done_on: x })} />
          <Select label="Tipo" value={v.kind} onChange={(x) => setV({ ...v, kind: x })} allowDeselect={false}
            data={[{ value: 'preventive', label: 'Preventivo (service)' }, { value: 'corrective', label: 'Correctivo (reparación)' }]} />
        </SimpleGrid>
        <Textarea label="Qué se hizo" value={v.description} onChange={(e) => setV({ ...v, description: e.currentTarget.value })} />
        <SimpleGrid cols={2}>
          <TextInput label="Realizado por" value={v.done_by} onChange={(e) => setV({ ...v, done_by: e.currentTarget.value })} />
          <NumberInput label="Costo" prefix="$ " thousandSeparator="." decimalSeparator="," value={v.cost} onChange={(x) => setV({ ...v, cost: x })} />
        </SimpleGrid>
        <DateInput label="Próximo service" valueFormat="DD/MM/YYYY" clearable value={v.next_service_on} onChange={(x) => setV({ ...v, next_service_on: x })} />
        <Group justify="flex-end"><Button onClick={() => save.mutate(undefined)} disabled={v.description.length < 3} loading={save.isPending}>Registrar</Button></Group>
      </Stack>
    </Modal>
  )
}

export default function MachinePage() {
  const id = Number(useParams().id)
  const { can } = useSession()
  const [reporting, setReporting] = useState(false)
  const [maintaining, setMaintaining] = useState(false)
  const data = useQuery({ queryKey: ['machine', id], queryFn: () => api.get<{ machine: Machine; incidents: Incident[]; maintenances: Maintenance[] }>(`/machines/${id}`) })
  const notes = useAction((technical_notes: string) => api.patch(`/machines/${id}`, { technical_notes }), { success: 'Notas guardadas', invalidate: [['machine']] })
  const resolve = useAction(({ incident, resolution }: { incident: number; resolution: string }) => api.post(`/incidents/${incident}/resolve`, { resolution }),
    { success: 'Incidencia resuelta', invalidate: [['machine'], ['machines'], ['incidents']] })
  const [draftNotes, setDraftNotes] = useState<string | null>(null)
  if (!data.data) return null
  const { machine: m, incidents, maintenances } = data.data
  const status = MACHINE_STATUS[m.status]

  const askResolve = (incident: Incident) => {
    let resolution = ''
    modals.openConfirmModal({
      title: 'Resolver incidencia', labels: { confirm: 'Marcar como resuelta', cancel: 'Volver' },
      children: <Textarea label="Qué se hizo" onChange={(e) => { resolution = e.currentTarget.value }} />,
      onConfirm: () => resolve.mutate({ incident: incident.id, resolution }),
    })
  }

  return (
    <>
      <Group justify="space-between" align="flex-start" mb="lg">
        <Stack gap={2}>
          <Group gap="sm"><Title order={1}>{m.code}: {m.kind}</Title><Badge color={status.color} size="lg" variant="light">{status.label}</Badge></Group>
          <Text c="dimmed">{[m.brand, m.model].filter(Boolean).join(' ')}, {m.location} ({m.branch.name})</Text>
        </Stack>
        <Group>
          {can('incidents.write') && <Button color="plate" onClick={() => setReporting(true)}>Reportar incidencia</Button>}
          {can('machines.write') && <Button variant="default" onClick={() => setMaintaining(true)}>Registrar mantenimiento</Button>}
        </Group>
      </Group>
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 4 }}>
          <Paper withBorder p="lg">
            <Stack gap="sm">
              <div><Text size="sm" c="dimmed">Compra</Text><Text>{fdate(m.purchased_on)}</Text></div>
              <div><Text size="sm" c="dimmed">Garantía hasta</Text><Text>{fdate(m.warranty_until)}</Text></div>
              <div><Text size="sm" c="dimmed">Próximo service</Text><Text>{fdate(m.next_service_on)}</Text></div>
              <Textarea label="Notas técnicas" autosize minRows={3} value={draftNotes ?? m.technical_notes ?? ''} readOnly={!can('machines.write')}
                onChange={(e) => setDraftNotes(e.currentTarget.value)} />
              {draftNotes !== null && <Button size="xs" onClick={() => notes.mutate(draftNotes)}>Guardar notas</Button>}
            </Stack>
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 8 }}>
          <Paper withBorder p="md" mb="lg">
            <Text fw={600} mb="sm">Incidencias</Text>
            {incidents.length === 0 && <Empty>Sin incidencias registradas.</Empty>}
            <Timeline bulletSize={14} lineWidth={2} color="plate">
              {incidents.map((i) => (
                <Timeline.Item key={i.id} title={i.description} color={i.resolved ? 'green' : 'plate'}>
                  <Text size="sm" c="dimmed">{fdatetime(i.reported_at)}, reportó {i.reported_by}</Text>
                  {i.resolved ? <Text size="sm" c="green.8">Resuelta el {fdate(i.resolved_at)}: {i.resolution}</Text>
                    : can('machines.write') && <Button mt={4} size="compact-xs" variant="light" onClick={() => askResolve(i)}>Resolver</Button>}
                </Timeline.Item>
              ))}
            </Timeline>
          </Paper>
          <Paper withBorder>
            <Table>
              <Table.Thead><Table.Tr><Table.Th>Fecha</Table.Th><Table.Th>Mantenimiento</Table.Th><Table.Th>Realizó</Table.Th><Table.Th ta="right">Costo</Table.Th></Table.Tr></Table.Thead>
              <Table.Tbody>
                {maintenances.map((x) => (
                  <Table.Tr key={x.id}>
                    <Table.Td className="num">{fdate(x.done_on)}</Table.Td>
                    <Table.Td>{x.kind === 'preventive' ? 'Service' : 'Reparación'}: {x.description}</Table.Td>
                    <Table.Td>{x.done_by}</Table.Td><Table.Td ta="right" className="num">{x.cost ? money(x.cost) : ''}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
            {maintenances.length === 0 && <Empty>Sin mantenimientos registrados.</Empty>}
          </Paper>
        </Grid.Col>
      </Grid>
      {reporting && <ReportIncident machines={[m]} preset={m.id} onClose={() => setReporting(false)} />}
      {maintaining && <MaintenanceModal machine={m} onClose={() => setMaintaining(false)} />}
    </>
  )
}
