import { Badge, Button, Group, Modal, NumberInput, Paper, SegmentedControl, Stack, Table, Text, TextInput } from '@mantine/core'
import { DateInput, DatePickerInput } from '@mantine/dates'
import { IconPlus } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { api } from '../api'
import { BranchSelect, CardTable, Empty, useAction } from '../components'
import { fdate, isoDay, money } from '../format'
import { useSession } from '../session'
import type { Coupon } from '../types'

const STATUS_COLOR: Record<Coupon['status'], string> = {
  vigente: 'green', programado: 'blue', vencido: 'gray', agotado: 'orange', inactivo: 'gray',
}

const value = (c: Coupon) => (c.kind === 'percent' ? `${Number(c.value)} %` : money(c.value))

function NewCoupon({ onClose }: { onClose: () => void }) {
  const [code, setCode] = useState('')
  const [description, setDescription] = useState('')
  const [kind, setKind] = useState<'percent' | 'amount'>('percent')
  const [amount, setAmount] = useState<number | string>(10)
  const [range, setRange] = useState<[string | null, string | null]>([isoDay(dayjs()), isoDay(dayjs().add(30, 'day'))])
  const [branch, setBranch] = useState<string | null>('')
  const [maxUses, setMaxUses] = useState<number | string>('')
  const save = useAction(() => api.post('/coupons', {
    code, description, kind, value: String(amount), valid_from: range[0], valid_until: range[1],
    branch_id: branch ? Number(branch) : null, max_uses: maxUses === '' ? null : Number(maxUses),
  }), { success: 'Cupón creado', invalidate: [['coupons']], onSuccess: onClose })
  return (
    <Modal opened onClose={onClose} title="Nuevo cupón">
      <Stack>
        <TextInput label="Código" description="Letras, números y guiones; es lo que dicta el socio en la caja" value={code}
          onChange={(e) => setCode(e.currentTarget.value.toUpperCase())} />
        <TextInput label="Descripción" value={description} onChange={(e) => setDescription(e.currentTarget.value)} />
        <SegmentedControl data={[{ value: 'percent', label: 'Porcentaje' }, { value: 'amount', label: 'Monto fijo' }]}
          value={kind} onChange={(v) => setKind(v as 'percent' | 'amount')} />
        <NumberInput label={kind === 'percent' ? 'Porcentaje de descuento' : 'Descuento en pesos'} min={1} max={kind === 'percent' ? 100 : undefined}
          suffix={kind === 'percent' ? ' %' : undefined} prefix={kind === 'amount' ? '$ ' : undefined} thousandSeparator="." decimalSeparator=","
          value={amount} onChange={setAmount} />
        <DatePickerInput type="range" label="Vigencia" valueFormat="DD/MM/YYYY" value={range} onChange={setRange} />
        <Group grow>
          <BranchSelect allowAll label="Sucursal" value={branch} onChange={setBranch} />
          <NumberInput label="Usos máximos" placeholder="Sin límite" min={1} value={maxUses} onChange={setMaxUses} />
        </Group>
        <Group justify="flex-end">
          <Button onClick={() => save.mutate(undefined)} loading={save.isPending}
            disabled={code.length < 4 || description.length < 3 || !amount || !range[0] || !range[1]}>Crear cupón</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

/** What can change once the coupon exists: until when, and how many times. The discount stays as it was announced. */
function EditCoupon({ coupon, onClose }: { coupon: Coupon; onClose: () => void }) {
  const [until, setUntil] = useState<string | null>(coupon.valid_until)
  const [maxUses, setMaxUses] = useState<number | string>(coupon.max_uses ?? '')
  const save = useAction(() => api.patch(`/coupons/${coupon.id}`, { valid_until: until, max_uses: maxUses === '' ? null : Number(maxUses) }),
    { success: 'Cupón actualizado', invalidate: [['coupons']], onSuccess: onClose })
  return (
    <Modal opened onClose={onClose} title={`Cambiar ${coupon.code}`}>
      <Stack>
        <DateInput label="Vale hasta" valueFormat="DD/MM/YYYY" minDate={coupon.valid_from} value={until} onChange={setUntil} />
        <NumberInput label="Usos máximos" placeholder="Sin límite" min={1} value={maxUses} onChange={setMaxUses} description={`Se usó ${coupon.uses} ${coupon.uses === 1 ? 'vez' : 'veces'}`} />
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => save.mutate(undefined)} loading={save.isPending} disabled={!until}>Guardar</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

/** Cupones del kiosco (TPI 1 2026 and the Cupones screen of the prototype). */
export default function Coupons() {
  const { can } = useSession()
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<Coupon | null>(null)
  const coupons = useQuery({ queryKey: ['coupons'], queryFn: () => api.get<Coupon[]>('/coupons') })
  const toggle = useAction((c: Coupon) => api.patch(`/coupons/${c.id}`, { active: !c.active }), { invalidate: [['coupons']] })
  const writer = can('coupons.write')
  return (
    <Stack>
      {writer && <Button leftSection={<IconPlus size={18} />} onClick={() => setCreating(true)} w="fit-content">Nuevo cupón</Button>}
      <Paper>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Código</Table.Th><Table.Th>Descuento</Table.Th><Table.Th>Vigencia</Table.Th><Table.Th>Sucursal</Table.Th><Table.Th ta="right">Usos</Table.Th><Table.Th ta="right">Descontado</Table.Th><Table.Th>Estado</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(coupons.data ?? []).map((c) => (
              <Table.Tr key={c.id}>
                <Table.Td><Text ff="monospace" fw={600}>{c.code}</Text><Text size="xs" c="dimmed">{c.description}</Text></Table.Td>
                <Table.Td className="num">{value(c)}</Table.Td>
                <Table.Td className="num">{fdate(c.valid_from)} al {fdate(c.valid_until)}</Table.Td>
                <Table.Td>{c.branch ?? 'Ambas'}</Table.Td>
                <Table.Td ta="right" className="num">{c.uses}{c.max_uses ? ` de ${c.max_uses}` : ''}</Table.Td>
                <Table.Td ta="right" className="num">{money(c.discounted)}</Table.Td>
                <Table.Td><Badge color={STATUS_COLOR[c.status]} variant="light">{c.status}</Badge></Table.Td>
                <Table.Td>
                  {writer && (
                    <Group gap={4} wrap="nowrap">
                      <Button size="compact-sm" variant="subtle" onClick={() => setEditing(c)}>Cambiar</Button>
                      <Button size="compact-sm" variant="subtle" onClick={() => toggle.mutate(c)}>{c.active ? 'Desactivar' : 'Activar'}</Button>
                    </Group>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
        {coupons.data?.length === 0 && <Empty>No hay cupones.</Empty>}
      </Paper>
      <Text size="xs" c="dimmed">El descuento se reparte entre los productos de la venta, así los informes de ventas muestran lo que se cobró de verdad.</Text>
      {editing && <EditCoupon coupon={editing} onClose={() => setEditing(null)} />}
      {creating && <NewCoupon onClose={() => setCreating(false)} />}
    </Stack>
  )
}
