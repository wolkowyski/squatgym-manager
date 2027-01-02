import { ActionIcon, Badge, Button, Checkbox, Grid, Group, Image, Modal, NumberInput, Paper, SegmentedControl, Select, SimpleGrid, Stack, Table, Tabs,
  Text, TextInput, ThemeIcon, UnstyledButton } from '@mantine/core'
import { DateInput } from '@mantine/dates'
import { IconBarbell, IconBottle, IconBox, IconMinus, IconPlus, IconShirt, IconTrash, type Icon } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api, ApiError } from '../api'
import { BranchSelect, CardTable, Empty, MemberPicker, PageHeader, useAction } from '../components'
import { CATEGORY_LABEL, fdate, fdatetime, money, MOVEMENT_LABEL, SALE_METHOD } from '../format'
import { PhotoField, productPicture } from '../Picture'
import { useSession } from '../session'
import type { CouponCheck, Movement, Product, StockRow } from '../types'
import Coupons from './Coupons'
import Restock from './Restock'
import Sales from './Sales'

/** Without accents or capitals, to search. */
const plain = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim()

const CATEGORY_ICON: Record<string, Icon> = { drink: IconBottle, clothing: IconShirt, supplement: IconBarbell, other: IconBox }

/** RSW 6.1.2 / 6.1.3: sale at the front desk; stock is discounted in the same transaction. */
function Sale() {
  const { branchId, branches } = useSession()
  const stock = useQuery({ queryKey: ['stock', branchId], queryFn: () => api.get<StockRow[]>('/stock', { branch_id: branchId }) })
  const [cart, setCart] = useState<Record<number, number>>({})
  const [member, setMember] = useState<number | null>(null)
  const [code, setCode] = useState('')
  const [coupon, setCoupon] = useState<CouponCheck | null>(null)
  const [couponError, setCouponError] = useState<string | null>(null)
  const [category, setCategory] = useState('')
  const [method, setMethod] = useState('cash')
  const rows = stock.data ?? []
  const categories = [...new Set(rows.map((r) => r.category))]
  const items = Object.entries(cart).filter(([, q]) => q > 0).map(([id, q]) => ({ row: rows.find((r) => r.product_id === Number(id))!, quantity: q }))
  const total = items.reduce((s, i) => s + Number(i.row.price) * i.quantity, 0)
  const sell = useAction(() => api.post<{ reference: string; total: string }>('/stock/sales', {
    branch_id: branchId, member_id: member, coupon_code: coupon?.code ?? null, method,
    items: items.map((i) => ({ product_id: i.row.product_id, quantity: i.quantity })),
  }), {
    success: (r) => `Venta ${r.reference} registrada por ${money(r.total)}`, invalidate: [['stock'], ['movements'], ['coupons']],
    onSuccess: () => { setCart({}); setMember(null); setCode(''); setCoupon(null); setMethod('cash') },
  })
  // The discount depends on the subtotal, so any change in the cart takes the coupon off.
  const add = (id: number, delta: number, max: number) => {
    setCart({ ...cart, [id]: Math.max(0, Math.min(max, (cart[id] ?? 0) + delta)) })
    setCoupon(null)
  }
  const applyCoupon = () => api.get<CouponCheck>('/coupons/check', { code, branch_id: branchId, subtotal: total.toFixed(2) })
    .then((c) => { setCoupon(c); setCouponError(null) })
    .catch((e) => { setCoupon(null); setCouponError(e instanceof ApiError ? e.message : 'No se pudo verificar el cupón') })

  return (
    <Grid gap="lg">
      <Grid.Col span={{ base: 12, md: 8 }}>
        <SegmentedControl mb="md" value={category} onChange={setCategory} aria-label="Tipo de producto"
          data={[{ value: '', label: 'Todo' }, ...categories.map((c) => ({ value: c, label: CATEGORY_LABEL[c] }))]} />
        <SimpleGrid cols={{ base: 1, xs: 2, lg: 3 }} spacing="sm">
          {rows.filter((r) => !category || r.category === category).map((r) => {
            const Mark = CATEGORY_ICON[r.category] ?? IconBox, chosen = cart[r.product_id] ?? 0, picture = productPicture(r.product, r.picture_id)
            return (
              <UnstyledButton key={r.product_id} className="product" data-chosen={chosen > 0 || undefined} disabled={r.quantity === 0} onClick={() => add(r.product_id, 1, r.quantity)}>
                {picture ? <Image src={picture} alt="" w={56} h={56} radius="md" fit="cover" /> : <ThemeIcon size={56} variant="light" color="gray" radius="md"><Mark size={30} stroke={1.5} /></ThemeIcon>}
                <div>
                  <Text fw={600} lh={1.25} pr={chosen > 0 ? 26 : 0}>{r.product}</Text>
                  <Text size="sm" c={r.low ? 'var(--bad)' : 'var(--muted)'} className="num">{r.quantity === 0 ? 'Sin stock' : `${r.low ? 'Quedan' : 'Hay'} ${r.quantity}`} en {branches.find((b) => b.id === branchId)?.name}</Text>
                </div>
                <Text className="display num" fz={28} style={{ gridColumn: '1 / -1' }} mt={6}>{money(r.price)}</Text>
                {chosen > 0 && <Badge size="xl" circle pos="absolute" top={10} right={10}>{chosen}</Badge>}
              </UnstyledButton>
            )
          })}
        </SimpleGrid>
      </Grid.Col>
      <Grid.Col span={{ base: 12, md: 4 }}>
        <Paper p="md" pos="sticky" top={80}>
          <Text fw={600} mb="sm">Venta</Text>
          {items.length === 0 && <Text size="sm" c="dimmed">Tocá un producto para agregarlo.</Text>}
          <Stack gap={6}>
            {items.map(({ row, quantity }) => (
              <Group key={row.product_id} justify="space-between" wrap="nowrap">
                <Text size="sm" style={{ flex: 1 }}>{row.product}</Text>
                <Group gap={4} wrap="nowrap">
                  <ActionIcon size="sm" variant="default" aria-label="Uno menos" onClick={() => add(row.product_id, -1, row.quantity)}><IconMinus size={12} /></ActionIcon>
                  <Text w={22} ta="center" className="num">{quantity}</Text>
                  <ActionIcon size="sm" variant="default" aria-label="Uno más" onClick={() => add(row.product_id, 1, row.quantity)}><IconPlus size={12} /></ActionIcon>
                </Group>
                <Text size="sm" w={90} ta="right" className="num">{money(Number(row.price) * quantity)}</Text>
              </Group>
            ))}
          </Stack>
          <MemberPicker mt="md" label="Socio (opcional)" value={member} onChange={(v) => setMember(v)} description="Para el informe de tendencias de compra" />
          <Group mt="md" align="flex-end" gap="xs" wrap="nowrap">
            <TextInput label="Cupón" placeholder="Código" value={code} flex={1} error={couponError}
              onChange={(e) => { setCode(e.currentTarget.value.toUpperCase()); setCoupon(null); setCouponError(null) }} />
            <Button variant="light" onClick={applyCoupon} disabled={!code || !items.length}>Aplicar</Button>
          </Group>
          {coupon && (
            <Group justify="space-between" mt="xs">
              <Text size="sm" c="var(--good)">{coupon.code}: {coupon.description}</Text>
              <Text size="sm" c="var(--good)" className="num">− {money(coupon.discount)}</Text>
            </Group>
          )}
          <Group justify="space-between" mt="md">
            <Text fw={600}>Total</Text>
            <Text className="display num" fz={32}>{money(coupon ? coupon.total : total)}</Text>
          </Group>
          <SegmentedControl fullWidth size="xs" mt="sm" value={method} onChange={setMethod} aria-label="Medio de pago"
            data={Object.entries(SALE_METHOD).map(([value, label]) => ({ value, label }))} />
          <Group grow mt="sm">
            <Button variant="default" onClick={() => setCart({})} disabled={!items.length} leftSection={<IconTrash size={16} />}>Vaciar</Button>
            <Button onClick={() => sell.mutate(undefined)} disabled={!items.length} loading={sell.isPending}>Cobrar</Button>
          </Group>
        </Paper>
      </Grid.Col>
    </Grid>
  )
}

function StockTable() {
  const { can } = useSession()
  const [branch, setBranch] = useState<string | null>('')
  const [alerts, setAlerts] = useState(false)
  const [text, setText] = useState('')
  const [category, setCategory] = useState<string | null>(null)
  const [modal, setModal] = useState<{ kind: Move; row: StockRow } | null>(null)
  const data = useQuery({ queryKey: ['stock', 'table', branch, alerts], queryFn: () => api.get<StockRow[]>('/stock', { branch_id: branch || undefined, only_alerts: alerts || undefined }) })
  const rows = (data.data ?? []).filter((r) => (!category || r.category === category) && plain(r.product).includes(plain(text)))
  return (
    <>
      <Group mb="md">
        <BranchSelect allowAll value={branch} onChange={setBranch} w={220} />
        <Select placeholder="Todas las categorías" aria-label="Categoría" clearable value={category} onChange={setCategory} w={200}
          data={Object.entries(CATEGORY_LABEL).map(([value, label]) => ({ value, label }))} />
        <TextInput placeholder="Buscar producto" aria-label="Buscar producto" value={text} onChange={(e) => setText(e.currentTarget.value)} w={200} />
        <Checkbox label="Solo stock bajo o por vencer" checked={alerts} onChange={(e) => setAlerts(e.currentTarget.checked)} />
      </Group>
      <Paper>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Producto</Table.Th><Table.Th>Categoría</Table.Th><Table.Th>Sucursal</Table.Th><Table.Th ta="right">Cantidad</Table.Th><Table.Th>Vence</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {rows.map((r) => (
              <Table.Tr key={`${r.product_id}-${r.branch_id}`}>
                <Table.Td fw={500}>{r.product}</Table.Td>
                <Table.Td>{CATEGORY_LABEL[r.category]}</Table.Td>
                <Table.Td>{r.branch}</Table.Td>
                <Table.Td ta="right" className="num">
                  <Group gap={6} justify="flex-end" className="cell-end">{r.low && <Badge color="red" variant="light" size="sm">Stock bajo</Badge>}{r.quantity}</Group>
                </Table.Td>
                <Table.Td className="num" c={r.expiring ? 'var(--bad)' : undefined}>{fdate(r.expires_on)}</Table.Td>
                <Table.Td ta="right">
                  {can('stock.write') && (
                    <Group gap={4} justify="flex-end" wrap="nowrap" className="cell-end">
                      <Button size="compact-sm" variant="subtle" onClick={() => setModal({ kind: 'purchase', row: r })}>Ingreso</Button>
                      <Button size="compact-sm" variant="subtle" onClick={() => setModal({ kind: 'transfer', row: r })}>Transferir</Button>
                      <Button size="compact-sm" variant="subtle" onClick={() => setModal({ kind: 'count', row: r })}>Contar</Button>
                    </Group>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
        {data.isSuccess && rows.length === 0 && <Empty>No hay productos con esos filtros.</Empty>}
      </Paper>
      {modal && <MoveModal {...modal} onClose={() => setModal(null)} />}
    </>
  )
}

type Move = 'purchase' | 'transfer' | 'count'

/** The units that come in, the ones that go to the other branch, and the ones that are really on the shelf. */
function MoveModal({ kind, row, onClose }: { kind: Move; row: StockRow; onClose: () => void }) {
  const { branches } = useSession()
  const [quantity, setQuantity] = useState<number | string>(kind === 'count' ? row.quantity : 1)
  const [expires, setExpires] = useState<string | null>(null)
  const [reason, setReason] = useState('')
  const other = branches.find((b) => b.id !== row.branch_id)
  const place = { branch_id: row.branch_id, product_id: row.product_id }
  const { title, confirm, done, send } = {
    purchase: { title: `Ingreso de ${row.product} en ${row.branch}`, confirm: 'Registrar ingreso', done: 'Ingreso registrado',
      send: () => api.post('/stock/purchases', { ...place, quantity, expires_on: expires }) },
    transfer: { title: `Transferir ${row.product} de ${row.branch} a ${other?.name}`, confirm: 'Transferir', done: `Se transfirieron ${quantity} a ${other?.name}`,
      send: () => api.post('/stock/transfers', { product_id: row.product_id, from_branch_id: row.branch_id, to_branch_id: other?.id, quantity }) },
    count: { title: `Contar ${row.product} en ${row.branch}`, confirm: 'Guardar conteo', done: 'Conteo guardado',
      send: () => api.post('/stock/counts', { ...place, counted: quantity, reason: reason || null }) },
  }[kind]
  const move = useAction(send, { success: done, invalidate: [['stock'], ['movements'], ['notifications']], onSuccess: onClose })
  const difference = Number(quantity) - row.quantity
  return (
    <Modal opened onClose={onClose} title={title}>
      <Stack>
        <NumberInput label={kind === 'count' ? 'Unidades que hay de verdad' : 'Cantidad'} min={kind === 'count' ? 0 : 1} max={kind === 'transfer' ? row.quantity : undefined} allowDecimal={false}
          value={quantity} onChange={setQuantity} description={kind === 'transfer' ? `Disponibles: ${row.quantity}` : kind === 'count' ? `El sistema tiene ${row.quantity}` : undefined} />
        {kind === 'purchase' && <DateInput label="Vencimiento (si corresponde)" valueFormat="DD/MM/YYYY" clearable value={expires} onChange={setExpires} />}
        {kind === 'count' && difference !== 0 && quantity !== '' && (
          <>
            <TextInput label="Motivo (opcional)" placeholder="Ej.: se rompió una botella" maxLength={60} value={reason} onChange={(e) => setReason(e.currentTarget.value)} />
            <Text size="sm" c="var(--warn)">{difference < 0 ? `Faltan ${-difference}` : `Sobran ${difference}`}. El stock se corrige y se avisa a los encargados.</Text>
          </>
        )}
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => move.mutate(undefined)} loading={move.isPending} disabled={quantity === ''}>{confirm}</Button>
        </Group>
      </Stack>
    </Modal>
  )
}

function Movements() {
  const [branch, setBranch] = useState<string | null>('')
  const [kind, setKind] = useState<string | null>(null)
  const data = useQuery({ queryKey: ['movements', branch, kind], queryFn: () => api.get<Movement[]>('/stock/movements', { branch_id: branch || undefined, kind, limit: 200 }) })
  return (
    <>
      <Group mb="md">
        <BranchSelect allowAll value={branch} onChange={setBranch} w={220} />
        <Select placeholder="Tipo de movimiento" aria-label="Tipo de movimiento" clearable value={kind} onChange={setKind} w={240}
          data={Object.entries(MOVEMENT_LABEL).map(([value, label]) => ({ value, label }))} />
      </Group>
      <Paper>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Fecha</Table.Th><Table.Th>Movimiento</Table.Th><Table.Th>Producto</Table.Th><Table.Th>Sucursal</Table.Th><Table.Th ta="right">Cantidad</Table.Th><Table.Th>Socio</Table.Th><Table.Th>Responsable</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(data.data ?? []).map((m) => (
              <Table.Tr key={m.id}>
                <Table.Td className="num">{fdatetime(m.at)}</Table.Td><Table.Td>{MOVEMENT_LABEL[m.kind]}{m.kind === 'adjustment' && m.reference && <Text size="xs" c="dimmed">{m.reference}</Text>}</Table.Td><Table.Td>{m.product}</Table.Td>
                <Table.Td>{m.branch}</Table.Td><Table.Td ta="right" className="num" c={m.quantity < 0 ? 'var(--bad)' : 'var(--good)'}>{m.quantity > 0 ? `+${m.quantity}` : m.quantity}</Table.Td>
                <Table.Td>{m.member_name ?? ''}</Table.Td><Table.Td>{m.user}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
      </Paper>
    </>
  )
}

function Products() {
  const { can } = useSession()
  const [editing, setEditing] = useState<Partial<Product> | null>(null)
  const data = useQuery({ queryKey: ['products'], queryFn: () => api.get<Product[]>('/products') })
  const save = useAction((p: Partial<Product>) => (p.id ? api.patch(`/products/${p.id}`, p) : api.post('/products', p)),
    { success: 'Producto guardado', invalidate: [['products'], ['stock']], onSuccess: () => setEditing(null) })
  return (
    <>
      {can('stock.write') && <Button mb="md" leftSection={<IconPlus size={16} />} onClick={() => setEditing({ category: 'drink', min_stock: 5, perishable: false })}>Nuevo producto</Button>}
      <Paper>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Producto</Table.Th><Table.Th>Categoría</Table.Th><Table.Th ta="right">Precio</Table.Th><Table.Th ta="right">Stock mínimo</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(data.data ?? []).map((p) => (
              <Table.Tr key={p.id}>
                <Table.Td>{p.name}</Table.Td><Table.Td>{CATEGORY_LABEL[p.category]}</Table.Td>
                <Table.Td ta="right" className="num">{money(p.price)}</Table.Td><Table.Td ta="right" className="num">{p.min_stock}</Table.Td>
                <Table.Td ta="right">{can('stock.write') && <Button size="compact-sm" variant="subtle" onClick={() => setEditing(p)}>Editar</Button>}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
      </Paper>
      {editing && (
        <Modal opened onClose={() => setEditing(null)} title={editing.id ? 'Editar producto' : 'Nuevo producto'}>
          <Stack>
            <TextInput label="Nombre" value={editing.name ?? ''} onChange={(e) => setEditing({ ...editing, name: e.currentTarget.value })} />
            <Select label="Categoría" value={editing.category} allowDeselect={false} onChange={(v) => setEditing({ ...editing, category: v as Product['category'] })}
              data={Object.entries(CATEGORY_LABEL).map(([value, label]) => ({ value, label }))} />
            <Group grow>
              <NumberInput label="Precio" prefix="$ " thousandSeparator="." decimalSeparator="," value={editing.price ? Number(editing.price) : ''} onChange={(v) => setEditing({ ...editing, price: String(v) })} />
              <NumberInput label="Stock mínimo" min={0} value={editing.min_stock} onChange={(v) => setEditing({ ...editing, min_stock: Number(v) })} />
            </Group>
            {editing.id && <PhotoField path={`/products/${editing.id}`} src={productPicture(editing.name ?? '', editing.picture_id ?? null)} hasPhoto={!!editing.picture_id}
              invalidate={[['products'], ['stock']]} onChange={(picture_id) => setEditing({ ...editing, picture_id })} />}
            <Checkbox label="Tiene vencimiento" checked={!!editing.perishable} onChange={(e) => setEditing({ ...editing, perishable: e.currentTarget.checked })} />
            <Group justify="flex-end"><Button onClick={() => save.mutate(editing)} loading={save.isPending}>Guardar</Button></Group>
          </Stack>
        </Modal>
      )}
    </>
  )
}

export default function StockPage() {
  const { can, branchId } = useSession()
  return (
    <>
      <PageHeader title="Kiosco y stock" description="Ventas de bebidas, suplementos e indumentaria, y el stock de cada sucursal." />
      <Tabs defaultValue={can('stock.sell') ? 'venta' : 'stock'} keepMounted={false}>
        <Tabs.List mb="md">
          {can('stock.sell') && <Tabs.Tab value="venta">Vender</Tabs.Tab>}
          <Tabs.Tab value="ventas">Ventas</Tabs.Tab>
          <Tabs.Tab value="stock">Stock</Tabs.Tab>
          <Tabs.Tab value="reposicion">Pedidos de reposición</Tabs.Tab>
          <Tabs.Tab value="cupones">Cupones</Tabs.Tab>
          <Tabs.Tab value="movimientos">Movimientos</Tabs.Tab>
          <Tabs.Tab value="productos">Productos</Tabs.Tab>
        </Tabs.List>
        {/* Another branch has other units: the sale starts again. */}
        <Tabs.Panel value="venta"><Sale key={branchId} /></Tabs.Panel>
        <Tabs.Panel value="ventas"><Sales /></Tabs.Panel>
        <Tabs.Panel value="stock"><StockTable /></Tabs.Panel>
        <Tabs.Panel value="reposicion"><Restock /></Tabs.Panel>
        <Tabs.Panel value="cupones"><Coupons /></Tabs.Panel>
        <Tabs.Panel value="movimientos"><Movements /></Tabs.Panel>
        <Tabs.Panel value="productos"><Products /></Tabs.Panel>
      </Tabs>
    </>
  )
}
