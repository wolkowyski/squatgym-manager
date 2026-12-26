import { ActionIcon, Anchor, Box, Button, Group, List, Paper, Stack, Table, Text, TextInput, Title, Tooltip } from '@mantine/core'
import { useFullscreenElement } from '@mantine/hooks'
import { IconAlertTriangle, IconCheck, IconMaximize, IconMinimize, IconX } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { CardTable, useAction } from '../components'
import { fdatetime, isoDay } from '../format'
import { useSession } from '../session'
import { PLATE } from '../theme'
import type { CheckIn, Page } from '../types'
import PaymentModal from './PaymentModal'

/** The answer in big letters, green or red, with the reasons. Whoever can charge fees does it from here. */
function Answer({ result, onCharge }: { result: CheckIn | null; onCharge?: () => void }) {
  if (!result) {
    return (
      <Box p={{ base: 'lg', md: 40 }} style={{ borderRadius: 10, border: '2px dashed var(--mantine-color-dimmed)' }} role="status">
        <Text c="var(--muted)" fz="lg">Escribí un DNI, o pasá el lector por el carnet del socio, para saber si puede entrar.</Text>
      </Box>
    )
  }
  const { allowed: ok, reasons, warnings } = result
  const owes = reasons.some((r) => r.startsWith('Cuota vencida'))
  return (
    <Box p={{ base: 'lg', md: 40 }} c="#fff" bg={ok ? '#1F7A47' : PLATE.red} style={{ borderRadius: 10 }} role="status" aria-live="assertive">
      <Group align="flex-start" justify="space-between" gap="xl">
        <div>
          <Group gap="sm" wrap="nowrap">
            {ok ? <IconCheck size={56} stroke={3} /> : <IconX size={56} stroke={3} />}
            <Text className="display" fz={{ base: 46, md: 72 }}>{ok ? 'Puede ingresar' : 'No puede ingresar'}</Text>
          </Group>
          <Text className="display" fz={{ base: 32, md: 44 }} fw={500} mt="sm">{result.member_name}</Text>
          <Text fz="lg">DNI {result.dni}, {result.activity}</Text>
        </div>
        <Stack gap="sm" maw={460}>
          {reasons.length > 0 && <List spacing={4} size="xl" icon={<IconX size={20} />}>{reasons.map((r) => <List.Item key={r}>{r}</List.Item>)}</List>}
          {warnings.length > 0 && <List spacing={4} icon={<IconAlertTriangle size={17} />}>{warnings.map((w) => <List.Item key={w}>{w}</List.Item>)}</List>}
          <Group mt="xs">
            {owes && onCharge && <Button color="dark" size="md" onClick={onCharge}>Cobrar la cuota</Button>}
            <Anchor component={Link} to={`/socios/${result.member_id}`} c="#fff" underline="always">Ver la ficha</Anchor>
          </Group>
        </Stack>
      </Group>
    </Box>
  )
}

/*
 * RU2 / RU15: the entry turnstile. The advisor types the DNI (or reads the card of the member) and the screen
 * answers. Every attempt is recorded.
 */
export default function EntryCheck() {
  const { branchId, branches, can } = useSession()
  const [dni, setDni] = useState('')
  const [result, setResult] = useState<CheckIn | null>(null)
  const [charging, setCharging] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const { ref: screen, toggle, fullscreen } = useFullscreenElement()
  const branch = branches.find((b) => b.id === branchId)

  const today = { branch_id: branchId, since: isoDay(new Date()) }
  const recent = useQuery({ queryKey: ['checkins', 'today', branchId], queryFn: () => api.get<Page<CheckIn>>('/checkins', { ...today, limit: 12 }) })
  const blocked = useQuery({ queryKey: ['checkins', 'blocked', branchId], queryFn: () => api.get<Page<CheckIn>>('/checkins', { ...today, allowed: false, limit: 1 }) })
  const check = useAction((value: string) => api.post<CheckIn>('/checkins', { dni: value, branch_id: branchId }), {
    invalidate: [['checkins']],
    onSuccess: (r) => { setResult(r); setDni('') },
  })
  const submit = () => {
    if (!/^\d{7,8}$/.test(dni)) return
    setResult(null)  // the green light of the previous person must not stay for the next one
    check.mutate(dni)
  }
  useEffect(() => input.current?.focus(), [result, branchId])
  const notIn = blocked.data?.total ?? 0

  return (
    <Stack gap="lg" ref={screen} bg="var(--page)" p={fullscreen ? 40 : 0}>
      <Group justify="space-between" align="flex-end">
        <div>
          <Title order={1}>Ingreso a {branch?.name ?? 'la sucursal'}</Title>
          <Text c="var(--muted)" className="num">Se controla la cuota y el certificado médico. Hoy entraron {(recent.data?.total ?? 0) - notIn} y {notIn} no pudieron.</Text>
        </div>
        <Tooltip label={fullscreen ? 'Salir de pantalla completa' : 'Pantalla completa, para el mostrador'}>
          <ActionIcon variant="default" size="xl" onClick={toggle} aria-label="Pantalla completa">{fullscreen ? <IconMinimize size={20} /> : <IconMaximize size={20} />}</ActionIcon>
        </Tooltip>
      </Group>

      <form onSubmit={(e) => { e.preventDefault(); submit() }}>
        <Group align="flex-end" wrap="nowrap">
          <TextInput ref={input} label="DNI del socio" placeholder="38123456" value={dni} size="xl" style={{ flex: 1 }}
            onChange={(e) => setDni(e.currentTarget.value.replace(/\D/g, '').slice(0, 8))} inputMode="numeric"
            error={check.error?.message} styles={{ input: { fontFamily: '"Barlow Condensed"', fontSize: 'clamp(30px, 8vw, 44px)', height: 78, letterSpacing: 1 } }} />
          <Button type="submit" size="xl" h={78} px={{ base: 'md', sm: 40 }} loading={check.isPending} disabled={!/^\d{7,8}$/.test(dni)}>Controlar</Button>
        </Group>
      </form>

      <Answer result={result} onCharge={can('payments.write') ? () => setCharging(true) : undefined} />

      <Paper p="lg">
        <Text fw={600} fz="lg" mb="xs">Últimos controles de hoy</Text>
        <CardTable>
          <Table.Thead><Table.Tr><Table.Th>Socio</Table.Th><Table.Th>Hora</Table.Th><Table.Th>Resultado</Table.Th><Table.Th>Motivo</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(recent.data?.items ?? []).map((c) => (
              <Table.Tr key={c.id}>
                <Table.Td><Anchor component={Link} to={`/socios/${c.member_id}`} fw={500}>{c.member_name}</Anchor></Table.Td>
                <Table.Td className="num">{fdatetime(c.at).slice(11)}</Table.Td>
                <Table.Td c={c.allowed ? 'var(--good)' : 'var(--bad)'} fw={600}>{c.allowed ? 'Ingresó' : 'Bloqueado'}</Table.Td>
                <Table.Td c="var(--muted)">{c.reasons.join('; ')}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </CardTable>
        {recent.data?.items.length === 0 && <Text c="var(--muted)" size="sm">Todavía no hubo ingresos hoy en esta sucursal.</Text>}
      </Paper>
      {/* Once the fee is paid, the member is checked again: that is what everybody is waiting for. */}
      {charging && result && <PaymentModal memberId={result.member_id} opened onClose={() => setCharging(false)} onPaid={() => { setResult(null); check.mutate(result.dni) }} />}
    </Stack>
  )
}
