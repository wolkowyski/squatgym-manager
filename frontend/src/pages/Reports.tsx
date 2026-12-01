import { Button, Group, Paper, ScrollArea, Select, Stack, Table, Tabs, Text } from '@mantine/core'
import { DatePickerInput } from '@mantine/dates'
import { IconFileSpreadsheet, IconFileTypePdf } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { BranchSelect, Empty, PageHeader } from '../components'
import { fdatetime, isoDay } from '../format'
import type { Activity, Report } from '../types'

const KINDS = [
  { value: 'attendance', label: 'Asistencia de socios' },
  { value: 'payments', label: 'Pagos de cuotas' },
  { value: 'debtors', label: 'Socios con cuota vencida' },
  { value: 'sales', label: 'Ventas del kiosco' },
  { value: 'purchase_trends', label: 'Tendencias de compra de socios' },
  { value: 'transfers', label: 'Transferencias entre sucursales' },
  { value: 'classes', label: 'Clases y asistencia por actividad' },
  { value: 'machines', label: 'Estado y mantenimiento de equipos' },
  { value: 'staff', label: 'Asistencia y desempeño del personal' },
  { value: 'sales_by_branch', label: 'Cantidad de ventas por sucursal (layout del TPI 1)' },
  { value: 'monthly_classes', label: 'Clases del período (layout del TPI 1)' },
]
const LABEL = Object.fromEntries(KINDS.map((k) => [k.value, k.label]))

/** RU8: reports with filters by dates, branch and activity, exported to Excel (CSV) or PDF. */
export default function Reports() {
  const [params] = useSearchParams()
  const [kind, setKind] = useState<string | null>(params.get('tipo') === 'asistencia' ? 'attendance' : 'debtors')
  const [range, setRange] = useState<[string | null, string | null]>([isoDay(dayjs().subtract(29, 'day')), isoDay(new Date())])
  const [branch, setBranch] = useState<string | null>('')
  const [activity, setActivity] = useState<string | null>(null)
  const activities = useQuery({ queryKey: ['activities'], queryFn: () => api.get<Activity[]>('/activities') })
  const filters = { since: range[0], until: range[1], branch_id: branch || undefined, activity_id: activity }
  const report = useQuery({ queryKey: ['report', kind, filters], queryFn: () => api.get<Report>(`/reports/${kind}`, filters), enabled: !!kind && !!range[0] && !!range[1] })
  const history = useQuery({ queryKey: ['report-history', report.dataUpdatedAt], queryFn: () => api.get<{ id: number; at: string; title: string; format: string; user: string }[]>('/reports/history', { limit: 30 }) })
  const r = report.data

  return (
    <>
      <PageHeader title="Informes" description="Elegí el informe y los filtros. Cada informe generado queda registrado." />
      <Tabs defaultValue="informe">
        <Tabs.List mb="md"><Tabs.Tab value="informe">Generar</Tabs.Tab><Tabs.Tab value="historial">Historial</Tabs.Tab></Tabs.List>
        <Tabs.Panel value="informe">
          <Group mb="md" align="flex-end" wrap="wrap">
            <Select label="Informe" data={KINDS} value={kind} onChange={setKind} w={320} allowDeselect={false} />
            <DatePickerInput type="range" label="Período" valueFormat="DD/MM/YYYY" value={range} onChange={setRange} w={260} />
            <BranchSelect label="Sucursal" allowAll value={branch} onChange={setBranch} w={200} />
            <Select label="Actividad" clearable placeholder="Todas" value={activity} onChange={setActivity} w={170}
              data={(activities.data ?? []).map((a) => ({ value: String(a.id), label: a.name }))} />
            <Button variant="default" leftSection={<IconFileSpreadsheet size={18} />} onClick={() => api.download(`/reports/${kind}`, { ...filters, format: 'csv' })}>Excel (CSV)</Button>
            <Button variant="default" leftSection={<IconFileTypePdf size={18} />} onClick={() => api.download(`/reports/${kind}`, { ...filters, format: 'pdf' })}>PDF</Button>
          </Group>
          {r && (
            <Paper withBorder>
              <Stack gap={0} p="md" pb="xs">
                <Text className="display" fz={26}>{r.title}</Text>
                <Text size="sm" c="dimmed">{r.subtitle}</Text>
              </Stack>
              <ScrollArea>
                <Table>
                  <Table.Thead><Table.Tr>{r.columns.map((c) => <Table.Th key={c}>{c}</Table.Th>)}</Table.Tr></Table.Thead>
                  <Table.Tbody>
                    {r.rows.slice(0, 300).map((row, i) => (
                      <Table.Tr key={i} fw={r.emphasis.includes(i) ? 700 : undefined} bg={r.emphasis.includes(i) ? 'gray.0' : undefined}>
                        {row.map((v, j) => <Table.Td key={j} className="num">{v}</Table.Td>)}
                      </Table.Tr>
                    ))}
                  </Table.Tbody>
                  {r.totals && <Table.Tfoot><Table.Tr>{r.totals.map((v, j) => <Table.Th key={j} className="num">{v}</Table.Th>)}</Table.Tr></Table.Tfoot>}
                </Table>
              </ScrollArea>
              {r.rows.length === 0 && <Empty>Sin datos para esos filtros.</Empty>}
              {r.rows.length > 300 && <Text size="sm" c="dimmed" p="md">Se muestran 300 de {r.rows.length} filas; el archivo exportado tiene todas.</Text>}
            </Paper>
          )}
        </Tabs.Panel>
        <Tabs.Panel value="historial">
          <Paper withBorder>
            <Table>
              <Table.Thead><Table.Tr><Table.Th>Fecha</Table.Th><Table.Th>Informe</Table.Th><Table.Th>Formato</Table.Th><Table.Th>Generó</Table.Th></Table.Tr></Table.Thead>
              <Table.Tbody>
                {(history.data ?? []).map((h) => (
                  <Table.Tr key={h.id}><Table.Td className="num">{fdatetime(h.at)}</Table.Td><Table.Td>{LABEL[(h as unknown as { kind: string }).kind] ?? h.title}</Table.Td>
                    <Table.Td>{h.format === 'json' ? 'Pantalla' : h.format.toUpperCase()}</Table.Td><Table.Td>{h.user}</Table.Td></Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Paper>
        </Tabs.Panel>
      </Tabs>
    </>
  )
}
