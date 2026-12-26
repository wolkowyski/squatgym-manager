import { Button, Group, Modal, NumberInput, Select, Stack, Text } from '@mantine/core'
import { MonthPickerInput } from '@mantine/dates'
import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api } from '../api'
import { BranchSelect, MemberPicker, useAction } from '../components'
import { fperiod, isoDay, METHOD_LABEL, money } from '../format'
import { useSession } from '../session'
import type { Account, Payment } from '../types'

/** RSW 3.1.1: registers the payment of one month. Suggests the oldest month owed. */
export default function PaymentModal({ memberId, opened, onClose, onPaid }: {
  memberId?: number
  opened: boolean
  onClose: () => void
  /** Instead of opening the receipt, which stays in the page of the member. */
  onPaid?: () => void
}) {
  const { branchId } = useSession()
  const [member, setMember] = useState<number | null>(memberId ?? null)
  const [period, setPeriod] = useState<string | null>(null)
  const [method, setMethod] = useState<string | null>('cash')
  const [amount, setAmount] = useState<number | string>('')
  const [branch, setBranch] = useState<string | null>(String(branchId))
  const account = useQuery({
    queryKey: ['account', member], queryFn: () => api.get<Account>(`/members/${member}/account`), enabled: !!member,
  })
  useEffect(() => {
    if (!account.data) return
    const owed = [...account.data.fees.overdue, ...account.data.fees.pending]
    setPeriod(owed[0] ?? isoDay(new Date()))
    setAmount(Number(account.data.monthly_fee))
  }, [account.data])

  const pay = useAction(() => api.post<Payment>('/payments', {
    member_id: member, period, method, amount: amount === '' ? null : amount, branch_id: Number(branch),
  }), {
    success: (p) => `Pago de ${fperiod(p.period)} registrado`,
    invalidate: [['payments'], ['account'], ['member'], ['members']],
    onSuccess: (p) => { onClose(); if (onPaid) onPaid(); else api.download(`/payments/${p.id}/receipt`, undefined, true) },
  })
  const owed = account.data ? [...account.data.fees.overdue, ...account.data.fees.pending] : []

  return (
    <Modal opened={opened} onClose={onClose} title="Registrar pago">
      <Stack>
        {!memberId && <MemberPicker value={member} onChange={(id) => setMember(id)} required />}
        {account.data && (
          <Text size="sm" c={owed.length ? 'var(--bad)' : 'dimmed'}>
            {owed.length ? `Adeuda: ${owed.map(fperiod).join(', ')}` : 'No adeuda meses: el pago adelanta un mes.'}
          </Text>
        )}
        <MonthPickerInput label="Mes que paga" valueFormat="MMMM YYYY" value={period} onChange={setPeriod} required />
        <Group grow>
          <Select label="Medio de pago" data={Object.entries(METHOD_LABEL).map(([value, label]) => ({ value, label }))}
            value={method} onChange={setMethod} allowDeselect={false} />
          <NumberInput label="Importe" prefix="$ " thousandSeparator="." decimalSeparator="," decimalScale={2}
            value={amount} onChange={setAmount} min={1} description={account.data ? `Cuota: ${money(account.data.monthly_fee)}` : undefined} />
        </Group>
        <BranchSelect label="Sucursal donde se cobra" value={branch} onChange={setBranch} />
        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancelar</Button>
          <Button onClick={() => pay.mutate(undefined)} loading={pay.isPending} disabled={!member || !period || !method}>
            {onPaid ? 'Registrar pago' : 'Registrar y ver comprobante'}
          </Button>
        </Group>
      </Stack>
    </Modal>
  )
}
