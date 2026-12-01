import { ActionIcon, Alert, Button, Grid, Group, Paper, Stack, Table, Text, Title } from '@mantine/core'
import { IconFileDownload } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { AccountStateBadge, Empty, PageHeader } from '../components'
import { fdate, fdatetime, fperiod, METHOD_LABEL, money } from '../format'
import type { PortalAccount as PortalAccountData } from '../types'

const stateText = (s: PortalAccountData['account_state']) =>
  s.name === 'Al día' ? 'Tu cuota está al día y podés ingresar al gimnasio.'
    : s.allows_entry ? 'Tenés una cuota vencida. Todavía podés ingresar, pero pagala antes de la fecha que figura abajo.'
      : 'Tenés una cuota vencida y no podés ingresar hasta pagarla.'

/** Account status of the member (2026 design, actor Alumno). */
export default function PortalAccount() {
  const account = useQuery({ queryKey: ['portal-account'], queryFn: () => api.get<PortalAccountData>('/portal/account') })
  const a = account.data
  if (!a) return null
  const state = a.account_state
  const owes = Number(a.amount_due) > 0

  return (
    <>
      <PageHeader title="Mi estado de cuenta" description={`${a.member_name}, ${a.activity} en ${a.branch}`} />
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Paper withBorder p="lg">
            <AccountStateBadge state={state} size="lg" />
            <Text mt="sm">{stateText(state)}</Text>
            <Text size="sm" c="dimmed" mt="lg">Total a pagar</Text>
            <Text className="display num" fz={48} c={owes ? 'plate.7' : 'green.8'}>{money(a.amount_due)}</Text>
            {owes ? (
              <Stack gap={4} mt="xs">
                <Text size="sm">Meses vencidos: {a.fees.overdue.map(fperiod).join(', ')}</Text>
                {state.allows_entry && state.last_day_allowed && (
                  <Text size="sm" fw={600}>Podés ingresar hasta el {fdate(state.last_day_allowed)}</Text>
                )}
                <Button component={Link} to="/pagar" mt="md" size="md">Realizar pago</Button>
              </Stack>
            ) : (
              <Alert color="green" mt="md" title="Cuenta al día">
                No tenés nada para pagar.{a.fees.next_due && ` La próxima cuota vence el ${fdate(a.fees.next_due)}.`}
              </Alert>
            )}
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Paper withBorder p="lg">
            <Title order={3} mb="sm">Actividad contratada</Title>
            <Group justify="space-between">
              <Text>{a.activity}</Text>
              <Text className="num">{money(a.monthly_fee)} por mes</Text>
            </Group>
            {a.fees.pending.length > 0 && (
              <Text size="sm" c="dimmed" mt="xs">
                {fperiod(a.fees.pending[0])} todavía no venció{a.fees.next_due ? `: vence el ${fdate(a.fees.next_due)}` : ''}.
              </Text>
            )}
          </Paper>
          <Paper withBorder mt="md">
            <Title order={3} p="lg" pb="xs">Mis pagos</Title>
            <Table>
              <Table.Thead><Table.Tr><Table.Th>Período</Table.Th><Table.Th>Fecha</Table.Th><Table.Th>Medio</Table.Th><Table.Th ta="right">Importe</Table.Th><Table.Th /></Table.Tr></Table.Thead>
              <Table.Tbody>
                {a.payments.filter((p) => !p.voided).map((p) => (
                  <Table.Tr key={p.id}>
                    <Table.Td>{fperiod(p.period)}</Table.Td>
                    <Table.Td className="num">{fdatetime(p.paid_at)}</Table.Td>
                    <Table.Td>{METHOD_LABEL[p.method] ?? p.method}{p.card_last4 ? ` ···· ${p.card_last4}` : ''}</Table.Td>
                    <Table.Td ta="right" className="num">{money(p.amount)}</Table.Td>
                    <Table.Td>
                      <ActionIcon variant="subtle" aria-label={`Comprobante de ${fperiod(p.period)}`}
                        onClick={() => api.download(`/portal/payments/${p.id}/receipt`, undefined, true)}>
                        <IconFileDownload size={18} />
                      </ActionIcon>
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
            {a.payments.length === 0 && <Empty>Todavía no hay pagos.</Empty>}
          </Paper>
        </Grid.Col>
      </Grid>
    </>
  )
}
