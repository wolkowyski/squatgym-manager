import { Anchor, Badge, Button, Group, Pagination, Paper, SegmentedControl, Table, Text, TextInput, Tooltip } from '@mantine/core'
import { useDebouncedValue, useDisclosure } from '@mantine/hooks'
import { IconPlus, IconSearch } from '@tabler/icons-react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { BranchSelect, CardTable, Empty, PageHeader } from '../components'
import { fdate, isoDay, money } from '../format'
import { useSession } from '../session'
import type { MemberRow, Page } from '../types'
import MemberForm from './MemberForm'

const FILTERS = [
  { value: 'activos', label: 'Activos' },
  { value: 'bloqueados', label: 'No pueden ingresar' },
  { value: 'morosos', label: 'Cuota vencida' },
  { value: 'por_vencer', label: 'Cuota por vencer' },
  { value: 'sin_certificado', label: 'Certificado' },
  { value: 'ausentes', label: 'No vienen' },
  { value: 'bajas', label: 'Bajas' },
]
const PAGE = 25

export default function Members() {
  const { can } = useSession()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState('')
  const [debounced] = useDebouncedValue(q, 300)
  const [branch, setBranch] = useState<string | null>('')
  const [page, setPage] = useState(1)
  const [formOpen, form] = useDisclosure()
  const estado = params.get('estado') ?? 'activos'

  const data = useQuery({
    queryKey: ['members', debounced, estado, branch, page],
    queryFn: () => api.get<Page<MemberRow>>('/members', { q: debounced, estado, branch_id: branch || undefined, limit: PAGE, offset: (page - 1) * PAGE }),
    placeholderData: keepPreviousData,
  })
  const rows = data.data?.items ?? []
  const today = isoDay(dayjs())  // on its last day the certificate still counts

  return (
    <>
      <PageHeader title="Socios" description="Buscá por apellido, nombre o DNI. La información es la misma en las dos sucursales."
        actions={can('members.write') && <Button leftSection={<IconPlus size={18} />} onClick={form.open}>Nuevo socio</Button>} />
      <Group mb="md" wrap="wrap">
        <TextInput placeholder="Buscar socio" aria-label="Buscar socio" leftSection={<IconSearch size={16} />} value={q} w={280}
          onChange={(e) => { setQ(e.currentTarget.value); setPage(1) }} />
        <BranchSelect allowAll value={branch} onChange={(v) => { setBranch(v); setPage(1) }} w={200} />
        <SegmentedControl value={estado} data={FILTERS} onChange={(v) => { setParams({ estado: v }); setPage(1) }} />
      </Group>
      <Paper>
        <CardTable>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Socio</Table.Th><Table.Th>DNI</Table.Th><Table.Th>Actividad</Table.Th><Table.Th>Sucursal</Table.Th>
              <Table.Th>Cuota</Table.Th><Table.Th>Certificado</Table.Th><Table.Th>Ingreso</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {rows.map((m) => (
              <Table.Tr key={m.id} style={{ cursor: 'pointer' }} onClick={() => navigate(`/socios/${m.id}`)}>
                <Table.Td><Anchor component={Link} to={`/socios/${m.id}`} fw={500}>{m.last_name}, {m.first_name}</Anchor></Table.Td>
                <Table.Td className="num">{m.dni}</Table.Td>
                <Table.Td>{m.activity}{estado === 'ausentes' && <Text size="xs" c="dimmed">{m.last_visit ? `Vino por última vez el ${fdate(m.last_visit)}` : 'Todavía no vino'}</Text>}</Table.Td>
                <Table.Td>{m.branch}</Table.Td>
                <Table.Td className="num">
                  {m.status === 'inactive' ? <Text c="dimmed" size="sm">De baja</Text>
                    : m.fee_up_to_date ? <Text c="var(--good)" size="sm">Al día</Text>
                      : <Text c="var(--bad)" size="sm" fw={600}>Debe {money(m.debt)}</Text>}
                </Table.Td>
                <Table.Td className="num" c={!m.medical_certificate_until || m.medical_certificate_until < today ? 'var(--bad)' : undefined}>
                  {m.medical_certificate_until ? fdate(m.medical_certificate_until) : 'No presentó'}
                </Table.Td>
                <Table.Td>
                  <Tooltip label={[...m.access.blocks, ...m.access.warnings].join('. ') || 'Todo en orden'} multiline w={260}>
                    <Badge color={m.access.allowed ? (m.access.warnings.length ? 'yellow' : 'green') : 'red'} variant="light">
                      {m.access.allowed ? (m.access.warnings.length ? 'Con avisos' : 'Habilitado') : 'Bloqueado'}
                    </Badge>
                  </Tooltip>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
        {data.isSuccess && rows.length === 0 && <Empty>No hay socios con esos filtros.</Empty>}
      </Paper>
      <Group justify="space-between" mt="md">
        <Text size="sm" c="dimmed">{data.data?.total ?? 0} socios</Text>
        <Pagination total={Math.ceil((data.data?.total ?? 0) / PAGE)} value={page} onChange={setPage} />
      </Group>
      {formOpen && <MemberForm opened onClose={form.close} onSaved={(d) => navigate(`/socios/${d.member.id}`)} />}
    </>
  )
}
