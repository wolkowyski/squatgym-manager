import { Badge, Button, Group, Paper, SegmentedControl, SimpleGrid, Table, Text } from '@mantine/core'
import { DatePickerInput } from '@mantine/dates'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { api } from '../api'
import { BranchSelect, CardTable, Empty } from '../components'
import { fdatetime, isoDay, money, SALE_METHOD } from '../format'
import { useSession } from '../session'
import type { SalesHistory } from '../types'

/** History of sales by day and by shift (TPI 1 2026), with what there has to be in the till for each way of paying. */
export default function Sales() {
  const { branchId } = useSession()
  const today = isoDay(dayjs())
  const [range, setRange] = useState<[string | null, string | null]>([today, today])
  const [shift, setShift] = useState('')
  const [branch, setBranch] = useState<string | null>(String(branchId))
  const ready = !!range[0] && !!range[1]
  const data = useQuery({
    queryKey: ['stock', 'sales', range, shift, branch], enabled: ready,
    queryFn: () => api.get<SalesHistory>('/stock/sales', { since: range[0], until: range[1], shift: shift || undefined, branch_id: branch || undefined }),
  })
  const d = data.data
  return (
    <>
      <Group mb="md">
        <DatePickerInput type="range" allowSingleDateInRange aria-label="Días" valueFormat="DD/MM/YYYY" value={range} onChange={setRange} w={230} maxDate={today} />
        <Button variant="default" onClick={() => setRange([today, today])}>Hoy</Button>
        <SegmentedControl value={shift} onChange={setShift} aria-label="Turno"
          data={[{ value: '', label: 'Todo el día' }, { value: 'morning', label: 'Mañana (7 a 15)' }, { value: 'afternoon', label: 'Tarde (15 a 23)' }]} />
        <BranchSelect allowAll value={branch} onChange={setBranch} w={200} />
      </Group>
      {d && (
        <SimpleGrid cols={{ base: 2, sm: 3, lg: 5 }} spacing="sm" mb="md">
          <Paper p="md">
            <Text size="sm" c="var(--muted)">{d.count === 1 ? '1 venta' : `${d.count} ventas`}</Text>
            <Text className="display num" fz={30}>{money(d.total)}</Text>
          </Paper>
          {Object.entries(d.by_method).map(([method, amount]) => (
            <Paper key={method} p="md">
              <Text size="sm" c="var(--muted)">{SALE_METHOD[method] ?? 'Sin medio de pago'}</Text>
              <Text className="display num" fz={30}>{money(amount)}</Text>
            </Paper>
          ))}
        </SimpleGrid>
      )}
      <Paper>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Fecha</Table.Th><Table.Th>Productos</Table.Th><Table.Th>Cliente</Table.Th><Table.Th>Pago</Table.Th><Table.Th>Vendió</Table.Th><Table.Th ta="right">Total</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(d?.items ?? []).map((s) => (
              <Table.Tr key={s.reference}>
                <Table.Td className="num">{fdatetime(s.at)}<Text size="xs" c="dimmed">{s.reference}</Text></Table.Td>
                <Table.Td>{s.products}</Table.Td>
                <Table.Td>{s.member_name ?? <Text span c="dimmed" size="sm">Sin identificar</Text>}</Table.Td>
                <Table.Td>{s.method && <Badge variant="light" color="gray">{SALE_METHOD[s.method]}</Badge>}</Table.Td>
                <Table.Td>{s.user}<Text size="xs" c="dimmed">{s.branch}</Text></Table.Td>
                <Table.Td ta="right" className="num" fw={600}>{money(s.total)}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
        {d?.count === 0 && <Empty>No hubo ventas en esos días.</Empty>}
        {d && d.items.length < d.count && <Text size="sm" c="dimmed" p="md">Se muestran las últimas {d.items.length}. Los totales son de todas.</Text>}
      </Paper>
    </>
  )
}
