import { Anchor, Box, Button, Group, List, Paper, Stack, Table, Text, TextInput, Title } from '@mantine/core'
import { IconAlertTriangle, IconCheck, IconX } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAction } from '../components'
import { fdatetime, isoDay } from '../format'
import { useSession } from '../session'
import { PLATE } from '../theme'
import type { CheckIn, Page } from '../types'

/** The answer in big letters, green or red, with the reasons. */
function Answer({ result }: { result: CheckIn | null }) {
  const ok = result?.allowed
  return (
    <Box p={{ base: 'lg', md: 36 }} style={{ background: result ? (ok ? PLATE.green : PLATE.red) : '#fff', color: result ? 'white' : undefined,
      borderRadius: 6, border: result ? 'none' : '2px dashed #c6cbd3', transition: 'background 160ms ease' }}
      role="status" aria-live="assertive">
      {!result && <Text c="dimmed" fz="lg">Ingresá un DNI para ver si el socio puede pasar.</Text>}
      {result && (
        <Group align="flex-start" justify="space-between" wrap="wrap" gap="xl">
          <Stack gap={6}>
            <Group gap="sm">
              {ok ? <IconCheck size={44} stroke={3} /> : <IconX size={44} stroke={3} />}
              <Text className="display" fz={{ base: 44, md: 64 }}>{ok ? 'Puede ingresar' : 'No puede ingresar'}</Text>
            </Group>
            <Text className="display" fz={{ base: 30, md: 40 }} fw={500}>{result.member_name}</Text>
            <Text fz="lg" opacity={0.9}>DNI {result.dni}, {result.activity}</Text>
          </Stack>
          <Stack gap="xs" maw={460}>
            {result.reasons.length > 0 && (
              <List spacing={4} size="lg" icon={<IconX size={18} />}>
                {result.reasons.map((r) => <List.Item key={r}>{r}</List.Item>)}
              </List>
            )}
            {result.warnings.length > 0 && (
              <List spacing={4} icon={<IconAlertTriangle size={16} />}>
                {result.warnings.map((w) => <List.Item key={w}>{w}</List.Item>)}
              </List>
            )}
            <Anchor component={Link} to={`/socios/${result.member_id}`} c="white" underline="always">
              Ver la ficha del socio
            </Anchor>
          </Stack>
        </Group>
      )}
    </Box>
  )
}

/*
 * RU2 / RU15: the entry turnstile. The advisor types the DNI and the screen answers
 * in big letters, green or red, with the reasons. Every attempt is recorded.
 */
export default function EntryCheck() {
  const { branchId, branches } = useSession()
  const [dni, setDni] = useState('')
  const [result, setResult] = useState<CheckIn | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const branch = branches.find((b) => b.id === branchId)

  const recent = useQuery({
    queryKey: ['checkins', 'today', branchId],
    queryFn: () => api.get<Page<CheckIn>>('/checkins', { branch_id: branchId, since: isoDay(new Date()), limit: 12 }),
  })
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

  return (
    <Stack gap="lg" maw={1100}>
      <Group justify="space-between" align="flex-end">
        <Title order={1}>Ingreso a {branch?.name ?? 'la sucursal'}</Title>
        <Text c="dimmed">Se controla la cuota y el certificado médico</Text>
      </Group>

      <form onSubmit={(e) => { e.preventDefault(); submit() }}>
        <Group align="flex-end" wrap="nowrap">
          <TextInput ref={input} label="DNI del socio" placeholder="Ej.: 38123456" value={dni} size="xl" style={{ flex: 1 }}
            onChange={(e) => setDni(e.currentTarget.value.replace(/\D/g, '').slice(0, 8))} inputMode="numeric"
            error={check.error?.message} styles={{ input: { fontFamily: '"Barlow Condensed"', fontSize: 40, height: 72, letterSpacing: 2 } }} />
          <Button type="submit" size="xl" h={72} loading={check.isPending} disabled={!/^\d{7,8}$/.test(dni)}>Controlar</Button>
        </Group>
      </form>

      <Answer result={result} />

      <Paper withBorder p="md">
        <Text fw={600} mb="xs">Últimos controles de hoy</Text>
        <Table>
          <Table.Thead><Table.Tr><Table.Th>Hora</Table.Th><Table.Th>Socio</Table.Th><Table.Th>Resultado</Table.Th><Table.Th>Motivo</Table.Th></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(recent.data?.items ?? []).map((c) => (
              <Table.Tr key={c.id}>
                <Table.Td className="num">{fdatetime(c.at).slice(11)}</Table.Td>
                <Table.Td><Anchor component={Link} to={`/socios/${c.member_id}`}>{c.member_name}</Anchor></Table.Td>
                <Table.Td c={c.allowed ? 'green.8' : 'red.8'} fw={600}>{c.allowed ? 'Ingresó' : 'Bloqueado'}</Table.Td>
                <Table.Td c="dimmed">{c.reasons.join('; ')}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
        {recent.data?.items.length === 0 && <Text c="dimmed" size="sm">Todavía no hubo ingresos hoy en esta sucursal.</Text>}
      </Paper>
    </Stack>
  )
}
