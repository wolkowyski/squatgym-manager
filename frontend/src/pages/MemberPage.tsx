import { Badge, Box, Button, Grid, Group, List, Paper, Stack, Tabs, Text, Title } from '@mantine/core'
import { useDisclosure } from '@mantine/hooks'
import { modals } from '@mantine/modals'
import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { api } from '../api'
import { AccountStateBadge, TwoTone, useAction } from '../components'
import { fdate, fperiod, money } from '../format'
import Months from '../Months'
import { useSession } from '../session'
import type { MemberDetail } from '../types'
import MemberForm from './MemberForm'
import { AttendanceTab, DataTab, DocumentsTab, HealthTab, HistoryTab, MEMBER_QUERIES, PaymentsTab } from './MemberTabs'
import PaymentModal from './PaymentModal'

/** Whether the member can come in, why not, and what they owe. */
function Summary({ d }: { d: MemberDetail }) {
  const owed = d.fees.overdue
  return (
    <>
      <Paper p="lg" bg={d.access.allowed ? 'var(--good-soft)' : 'var(--bad-soft)'}>
        <Text className="display" fz={34} c={d.access.allowed ? 'var(--good)' : 'var(--bad)'}>
          {d.access.allowed ? 'Habilitado para ingresar' : 'No puede ingresar'}
        </Text>
        {(d.access.blocks.length > 0 || d.access.warnings.length > 0) && (
          <List size="sm" mt="sm" spacing={4}>
            {[...d.access.blocks, ...d.access.warnings].map((r) => <List.Item key={r}>{r}</List.Item>)}
          </List>
        )}
      </Paper>
      {d.member.status === 'active' && (
        <Paper p="lg" mt="md">
          <Group justify="space-between">
            <Text size="sm" c="dimmed">Deuda</Text>
            <AccountStateBadge state={d.account_state} size="sm" />
          </Group>
          <Text className="display num" fz={44} c={owed.length ? 'var(--bad)' : 'var(--good)'}>{money(d.fees.debt)}</Text>
          <Text size="sm" c="dimmed" mt={4}>
            {owed.length ? `Meses vencidos: ${owed.map(fperiod).join(', ')}` : d.fees.paid_until ? `Pagó hasta ${fperiod(d.fees.paid_until)}` : 'Sin pagos todavía'}
          </Text>
          {d.fees.next_due && <Text size="sm" c="dimmed">Próximo vencimiento: {fdate(d.fees.next_due)}</Text>}
          <Box mt="lg"><Months months={d.months} /></Box>
          {d.account_state.name === 'Moroso' && d.account_state.allows_entry && d.account_state.last_day_allowed && (
            <Text size="sm" fw={600} mt={4}>Puede ingresar hasta el {fdate(d.account_state.last_day_allowed)}</Text>
          )}
        </Paper>
      )}
    </>
  )
}

export default function MemberPage() {
  const id = Number(useParams().id)
  const { can } = useSession()
  const [editing, edit] = useDisclosure()
  const [paying, pay] = useDisclosure()
  const detail = useQuery({ queryKey: ['member', id], queryFn: () => api.get<MemberDetail>(`/members/${id}`) })
  const status = useAction((body: { status: string; reason?: string }) => api.post(`/members/${id}/status`, body),
    { success: 'Estado actualizado', invalidate: MEMBER_QUERIES })
  // 2026 design: the member can see the account and pay online from the portal.
  const portal = useAction(() => api.post<{ username: string; temporary_password: string }>(`/members/${id}/portal-access`), {
    invalidate: MEMBER_QUERIES, onSuccess: (r) => modals.open({
      title: 'Acceso al portal del socio',
      children: (
        <Stack gap="xs">
          <Text size="sm">Pasale estos datos al socio. Al ingresar va a tener que cambiar la contraseña.</Text>
          <Text>Usuario: <b>{r.username}</b></Text>
          <Text>Contraseña temporal: <b style={{ fontFamily: 'monospace' }}>{r.temporary_password}</b></Text>
        </Stack>
      ),
    }),
  })

  const d = detail.data
  if (!d) return null
  const m = d.member

  return (
    <>
      <Group justify="space-between" align="flex-start" mb="lg" wrap="wrap">
        <Stack gap={4}>
          <Title order={1}><TwoTone>{`${m.first_name} ${m.last_name}`}</TwoTone></Title>
          <Group gap="xs">
            <Text c="dimmed">DNI {m.dni}, {m.activity.name} en {m.branch.name}</Text>
            {m.status === 'inactive' && <Badge color="gray">De baja</Badge>}
          </Group>
        </Stack>
        <Group>
          {can('payments.write') && m.status === 'active' && <Button onClick={pay.open}>Registrar pago</Button>}
          {can('members.write') && <Button variant="default" onClick={edit.open}>Editar datos</Button>}
          {can('members.write') && m.status === 'active' && (
            <Button variant="default" loading={portal.isPending} onClick={() => portal.mutate(undefined)}>
              {d.portal_username ? 'Nueva clave del portal' : 'Dar acceso al portal'}
            </Button>
          )}
          {can('members.write') && (m.status === 'active'
            ? <Button variant="subtle" color="red" onClick={() => modals.openConfirmModal({
              title: 'Dar de baja al socio', children: <Text size="sm">Deja de generar cuotas. Se puede reinscribir más adelante.</Text>,
              labels: { confirm: 'Dar de baja', cancel: 'Volver' }, confirmProps: { color: 'red' },
              onConfirm: () => status.mutate({ status: 'inactive' }) })}>Dar de baja</Button>
            : <Button variant="light" onClick={() => status.mutate({ status: 'active', reason: 'Reinscripción' })}>Reinscribir</Button>)}
        </Group>
      </Group>

      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 4 }}>
          <Summary d={d} />
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 8 }}>
          <Tabs defaultValue="datos" keepMounted={false}>
            <Tabs.List mb="md">
              <Tabs.Tab value="datos">Datos</Tabs.Tab>
              {can('payments.read') && <Tabs.Tab value="pagos">Pagos</Tabs.Tab>}
              {can('checkins.read') && <Tabs.Tab value="asistencia">Asistencia</Tabs.Tab>}
              <Tabs.Tab value="salud" c={d.health_declaration?.flagged.length ? 'var(--bad)' : undefined}>Salud</Tabs.Tab>
              <Tabs.Tab value="documentos">Documentos ({d.documents.length})</Tabs.Tab>
              <Tabs.Tab value="historial">Historial</Tabs.Tab>
            </Tabs.List>

            <Tabs.Panel value="datos"><DataTab d={d} /></Tabs.Panel>
            <Tabs.Panel value="pagos"><PaymentsTab memberId={id} /></Tabs.Panel>
            <Tabs.Panel value="asistencia"><AttendanceTab memberId={id} /></Tabs.Panel>
            <Tabs.Panel value="salud"><HealthTab declaration={d.health_declaration} /></Tabs.Panel>
            <Tabs.Panel value="documentos"><DocumentsTab d={d} /></Tabs.Panel>
            <Tabs.Panel value="historial"><HistoryTab d={d} /></Tabs.Panel>
          </Tabs>
        </Grid.Col>
      </Grid>
      {editing && <MemberForm member={m} opened onClose={edit.close} onSaved={() => {}} />}
      {paying && <PaymentModal memberId={id} opened onClose={pay.close} />}
    </>
  )
}
