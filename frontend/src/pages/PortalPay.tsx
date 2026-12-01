import { Alert, Button, Grid, Group, Paper, PasswordInput, Radio, SimpleGrid, Stack, Stepper, Table, Text, TextInput, Title } from '@mantine/core'
import { IconCreditCard, IconFileDownload, IconInfoCircle } from '@tabler/icons-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { AccountStateBadge, PageHeader } from '../components'
import { fperiod, money } from '../format'
import type { Card, PortalAccount, PortalPaymentResult } from '../types'

type Method = 'debit' | 'credit'
const METHODS: { value: Method | 'qr' | 'transfer'; label: string; available: boolean }[] = [
  { value: 'debit', label: 'Tarjeta de débito', available: true },
  { value: 'credit', label: 'Tarjeta de crédito', available: true },
  { value: 'qr', label: 'Código QR', available: false },
  { value: 'transfer', label: 'Transferencia', available: false },
]
const EMPTY: Card = { number: '', holder: '', expiry: '', cvv: '' }

/** Groups the card number in blocks of four while typing. */
const groupDigits = (value: string) => value.replace(/\D/g, '').slice(0, 19).replace(/(\d{4})(?=\d)/g, '$1 ')
const formatExpiry = (value: string) => {
  const digits = value.replace(/\D/g, '').slice(0, 4)
  return digits.length > 2 ? `${digits.slice(0, 2)}/${digits.slice(2)}` : digits
}

/** CU "Realizar Pago" (2026 design): summary, payment method and card, receipt. */
export default function PortalPay() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const account = useQuery({ queryKey: ['portal-account'], queryFn: () => api.get<PortalAccount>('/portal/account') })
  const [step, setStep] = useState(0)
  const [method, setMethod] = useState<Method>('debit')
  const [card, setCard] = useState<Card>(EMPTY)
  const [result, setResult] = useState<PortalPaymentResult | null>(null)
  const pay = useMutation({
    mutationFn: () => api.post<PortalPaymentResult>('/portal/payments', { method, card }),
    onSuccess: (r) => {
      setResult(r)
      setCard(EMPTY)
      setStep(2)
      queryClient.invalidateQueries({ queryKey: ['portal-account'] })
    },
    // 13.a: a rejected payment asks for another card.
    onError: (error) => { if (error instanceof ApiError && error.status === 402) setCard({ ...EMPTY, holder: card.holder }) },
  })
  const fields = pay.error instanceof ApiError ? pay.error.fields : {}
  const set = (key: keyof Card) => (value: string) => setCard((c) => ({ ...c, [key]: value }))

  const a = account.data
  if (!a) return null
  const owes = Number(a.amount_due) > 0

  return (
    <>
      <PageHeader title="Realizar pago" description="Pagá las cuotas vencidas con tarjeta y la cuenta queda habilitada en el momento." />
      <Stepper active={step} mb="xl" allowNextStepsSelect={false} onStepClick={(s) => s < step && step < 2 && setStep(s)}>
        <Stepper.Step label="Resumen" description="Qué vas a pagar" />
        <Stepper.Step label="Medio de pago" description="Datos de la tarjeta" />
        <Stepper.Step label="Comprobante" description="Pago aprobado" />
      </Stepper>

      {step === 0 && (
        <Paper withBorder p="lg" maw={640}>
          <Group justify="space-between" mb="md">
            <Title order={3}>{a.member_name}</Title>
            <AccountStateBadge name={a.account_state.name} />
          </Group>
          {owes ? (
            <>
              <Table>
                <Table.Thead><Table.Tr><Table.Th>Actividad</Table.Th><Table.Th>Mes</Table.Th><Table.Th ta="right">Importe</Table.Th></Table.Tr></Table.Thead>
                <Table.Tbody>
                  {a.fees.overdue.map((p) => (
                    <Table.Tr key={p}><Table.Td>{a.activity}</Table.Td><Table.Td>{fperiod(p)}</Table.Td><Table.Td ta="right" className="num">{money(a.monthly_fee)}</Table.Td></Table.Tr>
                  ))}
                </Table.Tbody>
              </Table>
              <Group justify="space-between" mt="md">
                <Text fw={600}>Total a pagar</Text>
                <Text className="display num" fz={36} c="plate.7">{money(a.amount_due)}</Text>
              </Group>
              <Button mt="md" size="md" onClick={() => setStep(1)}>Continuar con el pago</Button>
            </>
          ) : (
            // 3.a: the account has no debt.
            <Alert color="green" title="Cuenta al día">No tenés cuotas vencidas para pagar.
              <Button component={Link} to="/" variant="subtle" ml="xs" size="compact-sm">Volver</Button>
            </Alert>
          )}
        </Paper>
      )}

      {step === 1 && (
        <Grid gap="lg">
          <Grid.Col span={{ base: 12, md: 7 }}>
            <Paper withBorder p="lg">
              <Radio.Group label="Medio de pago" value={method} onChange={(v) => setMethod(v as Method)} mb="lg">
                <SimpleGrid cols={{ base: 1, xs: 2 }} mt="xs" spacing="xs">
                  {METHODS.map((m) => (
                    <Radio.Card key={m.value} value={m.value} disabled={!m.available} p="sm" radius="sm"
                      style={{ opacity: m.available ? 1 : 0.55 }}>
                      <Group wrap="nowrap" gap="sm">
                        <Radio.Indicator disabled={!m.available} />
                        <div>
                          <Text fw={600} size="sm">{m.label}</Text>
                          {!m.available && <Text size="xs" c="dimmed">Por ahora, solo en recepción</Text>}
                        </div>
                      </Group>
                    </Radio.Card>
                  ))}
                </SimpleGrid>
              </Radio.Group>

              {pay.error && (
                <Alert color="red" mb="md" title={pay.error instanceof ApiError && pay.error.status === 402 ? 'Pago rechazado' : 'Revisá los datos'}>
                  {pay.error.message}
                </Alert>
              )}
              <Stack>
                <TextInput label="Número de tarjeta" inputMode="numeric" autoComplete="cc-number" leftSection={<IconCreditCard size={18} />}
                  value={card.number} onChange={(e) => set('number')(groupDigits(e.currentTarget.value))} error={fields.number} />
                <TextInput label="Nombre como figura en la tarjeta" autoComplete="cc-name" value={card.holder}
                  onChange={(e) => set('holder')(e.currentTarget.value)} error={fields.holder} />
                <Group grow align="flex-start">
                  <TextInput label="Vencimiento" placeholder="MM/AA" inputMode="numeric" autoComplete="cc-exp" value={card.expiry}
                    onChange={(e) => set('expiry')(formatExpiry(e.currentTarget.value))} error={fields.expiry} />
                  <PasswordInput label="Código de seguridad" inputMode="numeric" autoComplete="cc-csc" maxLength={4} value={card.cvv}
                    onChange={(e) => set('cvv')(e.currentTarget.value.replace(/\D/g, ''))} error={fields.cvv} />
                </Group>
                <Group justify="space-between" mt="sm">
                  <Button variant="default" onClick={() => setStep(0)}>Volver</Button>
                  <Button size="md" loading={pay.isPending} disabled={!card.number || !card.holder || !card.expiry || !card.cvv}
                    onClick={() => pay.mutate()}>
                    Pagar {money(a.amount_due)}
                  </Button>
                </Group>
              </Stack>
            </Paper>
          </Grid.Col>
          <Grid.Col span={{ base: 12, md: 5 }}>
            <Alert color="blue" icon={<IconInfoCircle />} title="Entidad financiera simulada">
              <Text size="sm">Esta versión no cobra de verdad: no ingreses una tarjeta real. Podés probar con:</Text>
              <Text size="sm" ff="monospace" mt="xs">4242 4242 4242 4242: aprobada</Text>
              <Text size="sm" ff="monospace">4000 0000 0000 9995: fondos insuficientes</Text>
              <Text size="sm" ff="monospace">4000 0000 0000 0002: rechazada por el banco</Text>
              <Text size="sm" mt="xs">Con cualquier nombre, un vencimiento futuro y cualquier código.</Text>
            </Alert>
          </Grid.Col>
        </Grid>
      )}

      {step === 2 && result && (
        <Paper withBorder p="lg" maw={640} style={{ borderLeft: '6px solid #2E8B57' }}>
          <Text className="display" fz={36} c="green.9">Pago aprobado</Text>
          <AccountStateBadge name={result.account_state.name} />
          <SimpleGrid cols={2} mt="md" spacing="xs">
            <Text c="dimmed" size="sm">Importe</Text><Text className="num">{money(result.amount)}</Text>
            <Text c="dimmed" size="sm">Meses</Text><Text>{result.payments.map((p) => fperiod(p.period)).join(', ')}</Text>
            <Text c="dimmed" size="sm">Tarjeta</Text><Text>terminada en {result.card_last4}</Text>
            <Text c="dimmed" size="sm">Transacción</Text><Text ff="monospace">{result.transaction_id}</Text>
            <Text c="dimmed" size="sm">Autorización</Text><Text ff="monospace">{result.authorization_code}</Text>
          </SimpleGrid>
          <Group mt="lg">
            {result.payments.map((p) => (
              <Button key={p.id} variant="light" leftSection={<IconFileDownload size={16} />}
                onClick={() => api.download(`/portal/payments/${p.id}/receipt`, undefined, true)}>
                Comprobante {fperiod(p.period)}
              </Button>
            ))}
            <Button onClick={() => navigate('/')}>Aceptar</Button>
          </Group>
        </Paper>
      )}
    </>
  )
}
