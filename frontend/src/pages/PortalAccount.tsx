import { ActionIcon, Alert, Badge, Box, Button, Grid, Group, Paper, Stack, Table, Text, Title } from '@mantine/core'
import { IconFileDownload } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { Link } from 'react-router-dom'
import { api } from '../api'
import Barcode from '../Barcode'
import { AccountStateBadge, CardTable, Empty, PageHeader } from '../components'
import { fdate, fdatetime, fperiod, METHOD_LABEL, money } from '../format'
import Months from '../Months'
import Plate from '../Plate'
import { activityColor } from '../theme'
import type { PortalAccount as PortalAccountData } from '../types'

const stateText = (s: PortalAccountData['account_state']) =>
  s.name === 'Al día' ? 'Tu cuota está al día y podés ingresar al gimnasio.'
    : s.allows_entry ? 'Tenés una cuota vencida. Todavía podés ingresar, pero pagala antes de la fecha que figura abajo.'
      : 'Tenés una cuota vencida y no podés ingresar hasta pagarla.'

/** The card of the member. The barcode is their ID: the reader of the front desk types it in the entry control. */
function MemberCard({ a }: { a: PortalAccountData }) {
  const { allowed, blocks } = a.access
  return (
    <Paper p="lg" c="#fff" radius="lg" maw={460} style={{ position: 'relative', overflow: 'hidden', background: 'var(--panel)' }}>
      <Box pos="absolute" top={-76} right={-76}><Plate size={210} color={activityColor(a.activity)} ring={'var(--panel)'} /></Box>
      <Text className="display" fz={26}>SquatGym</Text>
      <Text className="display" fz={38} mt={64} maw="80%" pos="relative">{a.member_name}</Text>
      <Text c="var(--panel-ink)" mt={4} pos="relative">{a.activity} en {a.branch}, socio desde {dayjs(a.joined_on).format('MMMM [de] YYYY')}</Text>
      <Box mt="lg"><Barcode value={a.dni} /></Box>
      <Group justify="space-between" mt="sm">
        <Text className="num" fz="lg" style={{ letterSpacing: 2 }}>{a.dni}</Text>
        <Badge size="lg" color={allowed ? 'green' : 'plate'} variant="filled">{allowed ? 'Podés ingresar' : 'No podés ingresar'}</Badge>
      </Group>
      {blocks.length > 0 && <Text size="sm" mt="xs" c="#F5A3AD">{blocks.join('. ')}</Text>}
    </Paper>
  )
}

/** Account status of the member (2026 design, actor Alumno). */
export default function PortalAccount() {
  const account = useQuery({ queryKey: ['portal-account'], queryFn: () => api.get<PortalAccountData>('/portal/account') })
  const a = account.data
  if (!a) return null
  const state = a.account_state
  const owes = Number(a.amount_due) > 0

  return (
    <>
      <PageHeader title="Mi estado de cuenta" description="Mostrá el código en la entrada, o decí tu DNI." />
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Stack gap="lg">
          <MemberCard a={a} />
          <Paper p="lg">
            <AccountStateBadge state={state} size="lg" />
            <Text mt="sm">{stateText(state)}</Text>
            <Text size="sm" c="dimmed" mt="lg">Total a pagar</Text>
            <Text className="display num" fz={48} c={owes ? 'var(--bad)' : 'var(--good)'}>{money(a.amount_due)}</Text>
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
          </Stack>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Paper p="lg">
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
          <Paper p="lg" mt="md">
            <Title order={3} mb="md">Los últimos doce meses</Title>
            <Months months={a.months} />
          </Paper>
          <Paper mt="md">
            <Title order={3} p="lg" pb="xs">Mis pagos</Title>
            <CardTable>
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
            </CardTable>
            {a.payments.length === 0 && <Empty>Todavía no hay pagos.</Empty>}
          </Paper>
        </Grid.Col>
      </Grid>
    </>
  )
}
