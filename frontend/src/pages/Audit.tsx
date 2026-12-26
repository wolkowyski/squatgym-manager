import { Code, Group, Pagination, Paper, Select, Table, Text } from '@mantine/core'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import { CardTable, PageHeader } from '../components'
import { ACTION_LABEL, ENTITY_LABEL, fdatetime } from '../format'
import type { AuditEntry, Page } from '../types'

const PAGE = 50

function summary(entry: AuditEntry): string {
  if (!entry.detail) return ''
  if (entry.action === 'update') return Object.entries(entry.detail).map(([k, v]) => {
    const [before, after] = v as [unknown, unknown]
    return `${k}: ${before ?? '—'} → ${after ?? '—'}`
  }).join('; ')
  return Object.entries(entry.detail).map(([k, v]) => `${k}: ${typeof v === 'object' ? JSON.stringify(v) : v}`).join('; ')
}

/** RNF 1.5: who did what and when. */
export default function Audit() {
  const [entity, setEntity] = useState<string | null>(null)
  const [action, setAction] = useState<string | null>(null)
  const [page, setPage] = useState(1)
  const data = useQuery({
    queryKey: ['audit', entity, action, page], placeholderData: keepPreviousData,
    queryFn: () => api.get<Page<AuditEntry>>('/audit', { entity, action, limit: PAGE, offset: (page - 1) * PAGE }),
  })
  return (
    <>
      <PageHeader title="Auditoría" description="Registro de las acciones importantes: altas, cambios, anulaciones, ingresos y búsquedas." />
      <Group mb="md">
        <Select placeholder="Qué" aria-label="Qué" clearable value={entity} onChange={(v) => { setEntity(v); setPage(1) }} w={200}
          data={Object.entries(ENTITY_LABEL).map(([value, label]) => ({ value, label }))} />
        <Select placeholder="Acción" aria-label="Acción" clearable value={action} onChange={(v) => { setAction(v); setPage(1) }} w={220} searchable
          data={Object.entries(ACTION_LABEL).map(([value, label]) => ({ value, label }))} />
      </Group>
      <Paper>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Fecha</Table.Th><Table.Th>Usuario</Table.Th><Table.Th>Acción</Table.Th><Table.Th>Sobre</Table.Th><Table.Th>Detalle</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(data.data?.items ?? []).map((e) => (
              <Table.Tr key={e.id}>
                <Table.Td className="num" style={{ whiteSpace: 'nowrap' }}>{fdatetime(e.at)}</Table.Td>
                <Table.Td>{e.user ?? 'Sistema'}</Table.Td>
                <Table.Td>{ACTION_LABEL[e.action] ?? e.action}</Table.Td>
                <Table.Td>{ENTITY_LABEL[e.entity] ?? e.entity}{e.entity_id ? ` #${e.entity_id}` : ''}</Table.Td>
                <Table.Td>{summary(e) && <Code block={false} style={{ whiteSpace: 'normal' }}>{summary(e)}</Code>}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
      </Paper>
      <Group justify="space-between" mt="md">
        <Text size="sm" c="dimmed">{data.data?.total ?? 0} registros</Text>
        <Pagination total={Math.ceil((data.data?.total ?? 0) / PAGE)} value={page} onChange={setPage} />
      </Group>
    </>
  )
}
