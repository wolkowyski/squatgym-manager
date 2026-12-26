import { Anchor, Badge, Button, Checkbox, Group, Modal, Paper, Select, SimpleGrid, Stack, Table, Tabs, Text, Textarea, TextInput } from '@mantine/core'
import { DateInput } from '@mantine/dates'
import { IconAlertTriangle, IconPlus } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { BranchSelect, CardTable, Empty, PageHeader, useAction } from '../components'
import { fdate, fdatetime, MACHINE_STATUS } from '../format'
import { useSession } from '../session'
import type { Incident, Machine } from '../types'

export function ReportIncident({ machines, preset, onClose }: { machines: Machine[]; preset?: number; onClose: () => void }) {
  const [machine, setMachine] = useState<string | null>(preset ? String(preset) : null)
  const [description, setDescription] = useState('')
  const [stop, setStop] = useState(false)
  const report = useAction(() => api.post('/incidents', { machine_id: Number(machine), description, out_of_service: stop }),
    { success: 'Incidencia registrada; se avisó a mantenimiento', invalidate: [['machines'], ['machine'], ['incidents']], onSuccess: onClose })
  return (
    <Modal opened onClose={onClose} title="Reportar una incidencia">
      <Stack>
        <Select label="Máquina" searchable value={machine} onChange={setMachine} disabled={!!preset}
          data={machines.map((m) => ({ value: String(m.id), label: `${m.code}: ${m.kind} (${m.branch.name})` }))} />
        <Textarea label="Qué pasa" placeholder="Ej.: la cinta se detiene sola a los pocos minutos" autosize minRows={3} value={description} onChange={(e) => setDescription(e.currentTarget.value)} />
        <Checkbox label="Dejarla fuera de servicio hasta que se revise" checked={stop} onChange={(e) => setStop(e.currentTarget.checked)} />
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => report.mutate(undefined)} disabled={!machine || description.length < 3} loading={report.isPending}>Reportar</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

function NewMachine({ onClose }: { onClose: () => void }) {
  const { branchId } = useSession()
  const [v, setV] = useState({ code: '', kind: '', brand: '', model: '', branch_id: String(branchId), location: '',
    purchased_on: null as string | null, warranty_until: null as string | null, next_service_on: null as string | null })
  const create = useAction(() => api.post('/machines', { ...v, branch_id: Number(v.branch_id) }), { success: 'Máquina registrada', invalidate: [['machines']], onSuccess: onClose })
  const text = (k: keyof typeof v) => (e: React.ChangeEvent<HTMLInputElement>) => setV({ ...v, [k]: e.currentTarget.value })
  return (
    <Modal opened onClose={onClose} title="Registrar máquina" size="lg">
      <Stack>
        <SimpleGrid cols={2}>
          <TextInput label="Código" placeholder="Ej.: CEN-10" required value={v.code} onChange={text('code')} />
          <TextInput label="Equipo" placeholder="Ej.: Cinta de correr" required value={v.kind} onChange={text('kind')} />
          <TextInput label="Marca" value={v.brand} onChange={text('brand')} />
          <TextInput label="Modelo" value={v.model} onChange={text('model')} />
          <BranchSelect label="Sucursal" value={v.branch_id} onChange={(x) => setV({ ...v, branch_id: x ?? v.branch_id })} />
          <TextInput label="Ubicación" value={v.location} onChange={text('location')} />
          <DateInput label="Fecha de compra" valueFormat="DD/MM/YYYY" clearable value={v.purchased_on} onChange={(x) => setV({ ...v, purchased_on: x })} />
          <DateInput label="Garantía hasta" valueFormat="DD/MM/YYYY" clearable value={v.warranty_until} onChange={(x) => setV({ ...v, warranty_until: x })} />
          <DateInput label="Próximo service" valueFormat="DD/MM/YYYY" clearable value={v.next_service_on} onChange={(x) => setV({ ...v, next_service_on: x })} />
        </SimpleGrid>
        <Group justify="flex-end"><Button onClick={() => create.mutate(undefined)} disabled={!v.code || !v.kind} loading={create.isPending}>Registrar</Button></Group>
      </Stack>
    </Modal>
  )
}

export default function Machines() {
  const { can } = useSession()
  const [branch, setBranch] = useState<string | null>('')
  const [reporting, setReporting] = useState(false)
  const [creating, setCreating] = useState(false)
  const machines = useQuery({ queryKey: ['machines', branch], queryFn: () => api.get<Machine[]>('/machines', { branch_id: branch || undefined }) })
  const incidents = useQuery({ queryKey: ['incidents', branch], queryFn: () => api.get<Incident[]>('/incidents', { branch_id: branch || undefined, resolved: false }) })
  const soon = (d: string | null, days: number) => !!d && dayjs(d).diff(dayjs(), 'day') <= days

  return (
    <>
      <PageHeader title="Máquinas y equipos" description="Estado, garantía, service e incidencias de cada máquina."
        actions={<>
          {can('incidents.write') && <Button color="plate" leftSection={<IconAlertTriangle size={18} />} onClick={() => setReporting(true)}>Reportar incidencia</Button>}
          {can('machines.write') && <Button variant="default" leftSection={<IconPlus size={18} />} onClick={() => setCreating(true)}>Nueva máquina</Button>}
        </>} />
      <BranchSelect allowAll value={branch} onChange={setBranch} w={220} mb="md" />
      <Tabs defaultValue="equipos">
        <Tabs.List mb="md">
          <Tabs.Tab value="equipos">Equipos</Tabs.Tab>
          <Tabs.Tab value="incidencias">Incidencias abiertas ({incidents.data?.length ?? 0})</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="equipos">
          <Paper>
            <CardTable>
              <Table.Thead><Table.Tr><Table.Th>Código</Table.Th><Table.Th>Equipo</Table.Th><Table.Th>Sucursal</Table.Th><Table.Th>Estado</Table.Th><Table.Th>Garantía</Table.Th><Table.Th>Próximo service</Table.Th><Table.Th ta="right">Incidencias</Table.Th></Table.Tr></Table.Thead>
              <Table.Tbody>
                {(machines.data ?? []).map((m) => (
                  <Table.Tr key={m.id}>
                    <Table.Td><Anchor component={Link} to={`/maquinas/${m.id}`} className="num" fw={600}>{m.code}</Anchor></Table.Td>
                    <Table.Td>{m.kind}<Text size="xs" c="dimmed">{[m.brand, m.model].filter(Boolean).join(' ')}</Text></Table.Td>
                    <Table.Td>{m.branch.name}</Table.Td>
                    <Table.Td><Badge color={MACHINE_STATUS[m.status].color} variant="light">{MACHINE_STATUS[m.status].label}</Badge></Table.Td>
                    <Table.Td className="num" c={soon(m.warranty_until, 30) && !soon(m.warranty_until, -1) ? 'var(--bad)' : undefined}>{fdate(m.warranty_until)}</Table.Td>
                    <Table.Td className="num" c={soon(m.next_service_on, 7) ? 'var(--bad)' : undefined}>{fdate(m.next_service_on)}</Table.Td>
                    <Table.Td ta="right" className="num">{m.open_incidents || ''}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </CardTable>
          </Paper>
        </Tabs.Panel>
        <Tabs.Panel value="incidencias">
          <Paper>
            <CardTable>
              <Table.Thead><Table.Tr><Table.Th>Fecha</Table.Th><Table.Th>Máquina</Table.Th><Table.Th>Problema</Table.Th><Table.Th>Reportó</Table.Th></Table.Tr></Table.Thead>
              <Table.Tbody>
                {(incidents.data ?? []).map((i) => (
                  <Table.Tr key={i.id}>
                    <Table.Td className="num">{fdatetime(i.reported_at)}</Table.Td>
                    <Table.Td><Anchor component={Link} to={`/maquinas/${i.machine_id}`}>{i.machine}</Anchor><Text size="xs" c="dimmed">{i.branch}</Text></Table.Td>
                    <Table.Td>{i.description}</Table.Td><Table.Td>{i.reported_by}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </CardTable>
            {incidents.data?.length === 0 && <Empty>No hay incidencias abiertas.</Empty>}
          </Paper>
        </Tabs.Panel>
      </Tabs>
      {reporting && <ReportIncident machines={machines.data ?? []} onClose={() => setReporting(false)} />}
      {creating && <NewMachine onClose={() => setCreating(false)} />}
    </>
  )
}
