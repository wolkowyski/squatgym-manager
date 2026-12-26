import { Badge, Button, Group, Modal, NumberInput, Paper, Select, Stack, Table, Text, TextInput } from '@mantine/core'
import { IconPlus, IconTrash } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import { CardTable, Empty, useAction } from '../components'
import { fdatetime } from '../format'
import { useSession } from '../session'
import type { Product, RestockOrder, RestockSuggestion } from '../types'

const STATUS = {
  requested: { label: 'Pedido', color: 'yellow' },
  received: { label: 'Recibido', color: 'green' },
  cancelled: { label: 'Cancelado', color: 'gray' },
} as const

type Line = { product_id: string | null; quantity: number }

/** CU "Generar Pedido de Reposición" (2026 design, actor Encargado): it starts from the products
 * under their minimum, and the stock goes up when the order is received. */
function NewOrder({ onClose }: { onClose: () => void }) {
  const { branchId } = useSession()
  const products = useQuery({ queryKey: ['products'], queryFn: () => api.get<Product[]>('/products') })
  const suggestions = useQuery({
    queryKey: ['restock-suggestions', branchId],
    queryFn: () => api.get<RestockSuggestion[]>('/restock/suggestions', { branch_id: branchId }),
  })
  const [lines, setLines] = useState<Line[] | null>(null)
  const [supplier, setSupplier] = useState('')
  const [notes, setNotes] = useState('')
  const current: Line[] = lines ?? (suggestions.data ?? []).map((s) => ({ product_id: String(s.product_id), quantity: s.suggested }))
  const set = (i: number, line: Partial<Line>) => setLines(current.map((l, j) => (j === i ? { ...l, ...line } : l)))
  const valid = current.filter((l) => l.product_id && l.quantity > 0)
  const save = useAction(() => api.post('/restock/orders', {
    branch_id: branchId, supplier, notes, items: valid.map((l) => ({ product_id: Number(l.product_id), quantity: l.quantity })),
  }), { success: 'Pedido generado', invalidate: [['restock-orders']], onSuccess: onClose })
  const options = (products.data ?? []).map((p) => ({ value: String(p.id), label: p.name }))
  const low = new Map((suggestions.data ?? []).map((s) => [String(s.product_id), s]))

  return (
    <Modal opened onClose={onClose} title="Nuevo pedido de reposición" size="lg">
      <Stack>
        <Text size="sm" c="dimmed">Se cargan solos los productos que están en el stock mínimo o por debajo. Podés cambiar las cantidades y sumar otros.</Text>
        {current.map((line, i) => {
          const s = line.product_id ? low.get(line.product_id) : undefined
          return (
            <Group key={i} align="flex-end" wrap="nowrap">
              <Select label={i === 0 ? 'Producto' : undefined} data={options} value={line.product_id} searchable flex={1}
                onChange={(v) => set(i, { product_id: v })} description={s ? `Hay ${s.quantity}, mínimo ${s.min_stock}` : undefined} />
              <NumberInput label={i === 0 ? 'Cantidad' : undefined} min={1} w={110} value={line.quantity} onChange={(v) => set(i, { quantity: Number(v) })} />
              <Button variant="subtle" color="red" px={8} aria-label="Quitar" onClick={() => setLines(current.filter((_, j) => j !== i))}><IconTrash size={16} /></Button>
            </Group>
          )
        })}
        <Button variant="subtle" leftSection={<IconPlus size={16} />} onClick={() => setLines([...current, { product_id: null, quantity: 1 }])} w="fit-content">Agregar producto</Button>
        <Group grow>
          <TextInput label="Proveedor" value={supplier} onChange={(e) => setSupplier(e.currentTarget.value)} />
          <TextInput label="Observaciones" value={notes} onChange={(e) => setNotes(e.currentTarget.value)} />
        </Group>
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => save.mutate(undefined)} disabled={!valid.length} loading={save.isPending}>Generar pedido</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

export default function Restock() {
  const { branchId, can } = useSession()
  const [creating, setCreating] = useState(false)
  const orders = useQuery({ queryKey: ['restock-orders', branchId], queryFn: () => api.get<RestockOrder[]>('/restock/orders', { branch_id: branchId }) })
  const receive = useAction((id: number) => api.post(`/restock/orders/${id}/receive`), {
    success: 'Pedido recibido: el stock se actualizó', invalidate: [['restock-orders'], ['stock'], ['movements'], ['restock-suggestions']],
  })
  const cancel = useAction((id: number) => api.post(`/restock/orders/${id}/cancel`), { success: 'Pedido cancelado', invalidate: [['restock-orders']] })
  const writer = can('restock.write')

  return (
    <Stack>
      {writer && <Button leftSection={<IconPlus size={18} />} onClick={() => setCreating(true)} w="fit-content">Nuevo pedido de reposición</Button>}
      <Paper>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Pedido</Table.Th><Table.Th>Productos</Table.Th><Table.Th>Proveedor</Table.Th><Table.Th>Estado</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(orders.data ?? []).map((o) => (
              <Table.Tr key={o.id}>
                <Table.Td><Text fw={600}>N.º {o.id}</Text><Text size="xs" c="dimmed">{fdatetime(o.created_at)}, {o.created_by}</Text></Table.Td>
                <Table.Td><Text size="sm">{o.items.map((i) => `${i.quantity} × ${i.product}`).join(', ')}</Text>{o.notes && <Text size="xs" c="dimmed">{o.notes}</Text>}</Table.Td>
                <Table.Td>{o.supplier ?? '—'}</Table.Td>
                <Table.Td>
                  <Badge color={STATUS[o.status].color} variant="light">{STATUS[o.status].label}</Badge>
                  {o.closed_at && <Text size="xs" c="dimmed">{fdatetime(o.closed_at)}</Text>}
                </Table.Td>
                <Table.Td>
                  {writer && o.status === 'requested' && (
                    <Group gap={4} justify="flex-end" wrap="nowrap">
                      <Button size="compact-sm" onClick={() => receive.mutate(o.id)}>Recibir</Button>
                      <Button size="compact-sm" variant="subtle" color="red" onClick={() => cancel.mutate(o.id)}>Cancelar</Button>
                    </Group>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
        {orders.data?.length === 0 && <Empty>No hay pedidos de reposición en esta sucursal.</Empty>}
      </Paper>
      <Text size="xs" c="dimmed">Al recibir un pedido, cada producto entra al stock de la sucursal como una compra.</Text>
      {creating && <NewOrder onClose={() => setCreating(false)} />}
    </Stack>
  )
}
