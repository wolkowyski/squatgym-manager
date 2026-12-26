import { ActionIcon, Anchor, Button, Group, Pagination, Paper, Table, Text } from '@mantine/core'
import { DatePickerInput } from '@mantine/dates'
import { useDisclosure } from '@mantine/hooks'
import { IconFileDownload, IconPlus } from '@tabler/icons-react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { BranchSelect, CardTable, Empty, PageHeader } from '../components'
import { fdatetime, fperiod, isoDay, METHOD_LABEL, money } from '../format'
import { useSession } from '../session'
import type { Page, Payment } from '../types'
import PaymentModal from './PaymentModal'

const PAGE = 30

export default function Payments() {
  const { can } = useSession()
  const [range, setRange] = useState<[string | null, string | null]>([isoDay(dayjs().startOf('month')), isoDay(new Date())])
  const [branch, setBranch] = useState<string | null>('')
  const [page, setPage] = useState(1)
  const [paying, pay] = useDisclosure()
  const data = useQuery({
    queryKey: ['payments', range, branch, page],
    queryFn: () => api.get<Page<Payment>>('/payments', { since: range[0], until: range[1], branch_id: branch || undefined, limit: PAGE, offset: (page - 1) * PAGE }),
    placeholderData: keepPreviousData,
  })
  const valid = (data.data?.items ?? []).filter((p) => !p.voided)

  return (
    <>
      <PageHeader title="Pagos y cuotas" description="Cobros registrados. Desde la ficha de cada socio se ve su estado de cuenta."
        actions={can('payments.write') && <Button leftSection={<IconPlus size={18} />} onClick={pay.open}>Registrar pago</Button>} />
      <Group mb="md">
        <DatePickerInput type="range" label="Fecha de cobro" valueFormat="DD/MM/YYYY" value={range} onChange={(v) => { setRange(v); setPage(1) }} w={280} />
        <BranchSelect label="Sucursal" allowAll value={branch} onChange={(v) => { setBranch(v); setPage(1) }} w={200} />
      </Group>
      <Paper>
        <CardTable>
          <Table.Thead>
            <Table.Tr><Table.Th>N.º</Table.Th><Table.Th>Fecha</Table.Th><Table.Th>Socio</Table.Th><Table.Th>Período</Table.Th><Table.Th>Medio</Table.Th>
              <Table.Th>Sucursal</Table.Th><Table.Th>Registró</Table.Th><Table.Th ta="right">Importe</Table.Th><Table.Th /></Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {(data.data?.items ?? []).map((p) => (
              <Table.Tr key={p.id} c={p.voided ? 'dimmed' : undefined}>
                <Table.Td className="num">{String(p.id).padStart(6, '0')}</Table.Td>
                <Table.Td className="num">{fdatetime(p.paid_at)}</Table.Td>
                <Table.Td><Anchor component={Link} to={`/socios/${p.member_id}`}>{p.member_name}</Anchor></Table.Td>
                <Table.Td>{fperiod(p.period)}</Table.Td>
                <Table.Td>{METHOD_LABEL[p.method] ?? p.method}</Table.Td>
                <Table.Td>{p.branch}</Table.Td>
                <Table.Td>{p.registered_by}</Table.Td>
                <Table.Td ta="right" className="num" td={p.voided ? 'line-through' : undefined}>{money(p.amount)}</Table.Td>
                <Table.Td>
                  <ActionIcon variant="subtle" aria-label="Ver comprobante" onClick={() => api.download(`/payments/${p.id}/receipt`, undefined, true)}>
                    <IconFileDownload size={18} />
                  </ActionIcon>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
        {data.isSuccess && data.data.items.length === 0 && <Empty>No hay pagos en ese período.</Empty>}
      </Paper>
      <Group justify="space-between" mt="md">
        <Text size="sm" c="dimmed">{data.data?.total ?? 0} pagos; en esta página suman {money(valid.reduce((s, p) => s + Number(p.amount), 0))}</Text>
        <Pagination total={Math.ceil((data.data?.total ?? 0) / PAGE)} value={page} onChange={setPage} />
      </Group>
      {paying && <PaymentModal opened onClose={pay.close} />}
    </>
  )
}
