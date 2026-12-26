import { Alert, Button, Grid, Group, Modal, Paper, PasswordInput, Radio, SimpleGrid, Stack, Stepper, Table, Text, TextInput, Title } from '@mantine/core'
import { IconCreditCard, IconFileDownload, IconInfoCircle } from '@tabler/icons-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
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

/** Steps 1 to 3: the fees that are overdue and the total. */
function Summary({ a, onNext }: { a: PortalAccount; onNext: () => void }) {
  return (
    <Paper p="lg" maw={640}>
      <Group justify="space-between" mb="md">
        <Title order={3}>{a.member_name}</Title>
        <AccountStateBadge state={a.account_state} />
      </Group>
      {Number(a.amount_due) > 0 ? (
        <>
          <Table>
            <Table.Thead><Table.Tr><Table.Th>Actividad</Table.Th><Table.Th>Mes</Table.Th><Table.Th ta="right">Importe</Table.Th></Table.Tr></Table.Thead>
            <Table.Tbody>
              {a.fees.overdue.map((p) => (
                <Table.Tr key={p}><Table.Td>{a.activity}</Table.Td><Table.Td>{fperiod(p)}</Table.Td><Table.Td ta="right" className="num">{money(a.fees.overdue_fee)}</Table.Td></Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
          {Number(a.fees.overdue_fee) > Number(a.monthly_fee) && <Text size="sm" c="var(--muted)" mt="sm">La cuota es de {money(a.monthly_fee)}. Los meses vencidos llevan recargo.</Text>}
          <Group justify="space-between" mt="md">
            <Text fw={600}>Total a pagar</Text>
            <Text className="display num" fz={36} c="var(--bad)">{money(a.amount_due)}</Text>
          </Group>
          <Button mt="md" size="md" onClick={onNext}>Continuar con el pago</Button>
        </>
      ) : (
        // The account is "Al día": there is nothing to pay.
        <Alert color="green" title="Cuenta al día">No tenés cuotas vencidas para pagar.
          <Button component={Link} to="/" variant="subtle" ml="xs" size="compact-sm">Volver</Button>
        </Alert>
      )}
    </Paper>
  )
}

/** Step 14: what was paid, with its receipts. */
function Approved({ result }: { result: PortalPaymentResult }) {
  return (
    <Paper p="lg" maw={640} style={{ borderLeft: '6px solid #2E8B57' }}>
      <Text className="display" fz={36} c="var(--good)">Pago aprobado</Text>
      <AccountStateBadge state={result.account_state} />
      <SimpleGrid cols={2} mt="md" spacing="xs" style={{ gridTemplateColumns: '140px 1fr' }}>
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
        <Button component={Link} to="/">Aceptar</Button>
      </Group>
    </Paper>
  )
}

/** CU "Realizar Pago" (final TPI2): amount due, payment method and card, confirmation,
 * and the payment made. Step numbers are the ones of the use case description. */
export default function PortalPay() {
  const queryClient = useQueryClient()
  const account = useQuery({ queryKey: ['portal-account'], queryFn: () => api.get<PortalAccount>('/portal/account') })
  const [step, setStep] = useState(0)
  const [method, setMethod] = useState<Method>('debit')
  const [card, setCard] = useState<Card>(EMPTY)
  const [confirming, setConfirming] = useState(false)
  const [result, setResult] = useState<PortalPaymentResult | null>(null)
  const pay = useMutation({
    mutationFn: () => api.post<PortalPaymentResult>('/portal/payments', { method, card }),
    onSuccess: (r) => {
      setResult(r)
      setCard(EMPTY)
      setStep(2)
      queryClient.invalidateQueries({ queryKey: ['portal-account'] })
    },
    // 12.a (422) keeps the data to correct it (back to step 8). 12.b (402) clears the card
    // so the member picks the payment method again (back to step 5).
    onError: (error) => { if (error instanceof ApiError && error.status === 402) setCard({ ...EMPTY, holder: card.holder }) },
    onSettled: () => setConfirming(false),
  })
  const fields = pay.error instanceof ApiError ? pay.error.fields : {}
  const set = (key: keyof Card) => (value: string) => setCard((c) => ({ ...c, [key]: value }))

  const a = account.data
  if (!a) return null

  return (
    <>
      <PageHeader title="Realizar pago" description="Pagá las cuotas vencidas con tarjeta y la cuenta queda habilitada en el momento." />
      {/* Once approved, every step shows as completed. */}
      <Stepper active={step === 2 ? 3 : step} className="steps" mb="xl" allowNextStepsSelect={false} onStepClick={(s) => s < step && step < 2 && setStep(s)}>
        <Stepper.Step label="Resumen" description="Qué vas a pagar" />
        <Stepper.Step label="Medio de pago" description="Datos de la tarjeta" />
        <Stepper.Step label="Pago realizado" description="Comprobante" />
      </Stepper>

      {step === 0 && <Summary a={a} onNext={() => setStep(1)} />}

      {step === 1 && (
        <Grid gap="lg">
          <Grid.Col span={{ base: 12, md: 7 }}>
            <Paper p="lg">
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
                  <Button size="md" disabled={!card.number || !card.holder || !card.expiry || !card.cvv}
                    onClick={() => setConfirming(true)}>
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
          {/* Steps 9 and 10: the system asks for confirmation and the member accepts. */}
          <Modal opened={confirming} onClose={() => !pay.isPending && setConfirming(false)} title="Confirmá el pago" centered>
            <Text>
              Vas a pagar <b>{money(a.amount_due)}</b> ({a.fees.overdue.map(fperiod).join(', ')}) con la{' '}
              {method === 'debit' ? 'tarjeta de débito' : 'tarjeta de crédito'} terminada en <b>{card.number.replace(/\D/g, '').slice(-4)}</b>.
            </Text>
            <Group justify="flex-end" mt="lg">
              <Button variant="default" disabled={pay.isPending} onClick={() => setConfirming(false)}>Cancelar</Button>
              <Button loading={pay.isPending} onClick={() => pay.mutate()}>Confirmar pago</Button>
            </Group>
          </Modal>
        </Grid>
      )}

      {step === 2 && result && <Approved result={result} />}
    </>
  )
}
