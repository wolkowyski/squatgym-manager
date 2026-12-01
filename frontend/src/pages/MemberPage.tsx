import { ActionIcon, Alert, Badge, Button, FileButton, Grid, Group, List, Paper, Select, SimpleGrid, Stack, Table, Tabs,
  Text, Textarea, Title } from '@mantine/core'
import { useDisclosure } from '@mantine/hooks'
import { modals } from '@mantine/modals'
import { IconFileDownload, IconTrash, IconUpload } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api'
import { AccountStateBadge, Empty, useAction } from '../components'
import { ACTION_LABEL, fdate, fdatetime, fperiod, METHOD_LABEL, money } from '../format'
import { useSession } from '../session'
import type { Account, AuditEntry, CheckIn, MemberDetail, Page, Payment } from '../types'
import MemberForm from './MemberForm'
import PaymentModal from './PaymentModal'

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <Text size="sm" c="dimmed">{label}</Text>
      <Text>{children || '—'}</Text>
    </div>
  )
}

function voidPayment(payment: Payment, onVoid: (reason: string) => void) {
  let reason = ''
  modals.openConfirmModal({
    title: `Anular el pago de ${fperiod(payment.period)}`,
    children: (
      <Stack>
        <Text size="sm">El pago queda registrado como anulado y el mes vuelve a figurar como impago.</Text>
        <Textarea label="Motivo" required onChange={(e) => { reason = e.currentTarget.value }} />
      </Stack>
    ),
    labels: { confirm: 'Anular pago', cancel: 'Volver' },
    confirmProps: { color: 'red' },
    onConfirm: () => onVoid(reason),
  })
}

export default function MemberPage() {
  const id = Number(useParams().id)
  const { can } = useSession()
  const [editing, edit] = useDisclosure()
  const [paying, pay] = useDisclosure()
  const [docKind, setDocKind] = useState<string | null>('certificate')
  const detail = useQuery({ queryKey: ['member', id], queryFn: () => api.get<MemberDetail>(`/members/${id}`) })
  const account = useQuery({ queryKey: ['account', id], queryFn: () => api.get<Account>(`/members/${id}/account`), enabled: can('payments.read') })
  const checkins = useQuery({ queryKey: ['checkins', 'member', id], queryFn: () => api.get<Page<CheckIn>>('/checkins', { member_id: id, limit: 50 }), enabled: can('checkins.read') })
  const history = useQuery({ queryKey: ['member-history', id], queryFn: () => api.get<AuditEntry[]>(`/members/${id}/history`) })

  const invalidate = [['member'], ['account'], ['members'], ['member-history']]
  const voidIt = useAction(({ p, reason }: { p: Payment; reason: string }) => api.post(`/payments/${p.id}/void`, { reason }),
    { success: 'Pago anulado', invalidate })
  const status = useAction((body: { status: string; reason?: string }) => api.post(`/members/${id}/status`, body),
    { success: 'Estado actualizado', invalidate })
  const upload = useAction((file: File) => {
    const form = new FormData()
    form.append('file', file)
    form.append('kind', docKind ?? 'other')
    return api.upload(`/members/${id}/documents`, form)
  }, { success: 'Documento adjuntado', invalidate })
  const removeDoc = useAction((docId: number) => api.delete(`/members/${id}/documents/${docId}`), { success: 'Documento eliminado', invalidate })
  // 2026 design: the member can see the account and pay online from the portal.
  const portal = useAction(() => api.post<{ username: string; temporary_password: string }>(`/members/${id}/portal-access`), {
    invalidate, onSuccess: (r) => modals.open({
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
  const owed = [...d.fees.overdue]

  return (
    <>
      <Group justify="space-between" align="flex-start" mb="lg" wrap="wrap">
        <Stack gap={4}>
          <Title order={1}>{m.first_name} {m.last_name}</Title>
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
          <Paper p="lg" style={{ background: d.access.allowed ? '#e7f4ec' : '#fbe7ea', borderLeft: `6px solid ${d.access.allowed ? '#2E8B57' : '#C8102E'}` }}>
            <Text className="display" fz={34} c={d.access.allowed ? 'green.9' : 'plate.8'}>
              {d.access.allowed ? 'Habilitado para ingresar' : 'No puede ingresar'}
            </Text>
            {(d.access.blocks.length > 0 || d.access.warnings.length > 0) && (
              <List size="sm" mt="sm" spacing={4}>
                {[...d.access.blocks, ...d.access.warnings].map((r) => <List.Item key={r}>{r}</List.Item>)}
              </List>
            )}
          </Paper>
          {m.status === 'active' && (
            <Paper withBorder p="lg" mt="md">
              <Group justify="space-between">
                <Text size="sm" c="dimmed">Deuda</Text>
                <AccountStateBadge state={d.account_state} size="sm" />
              </Group>
              <Text className="display num" fz={44} c={owed.length ? 'plate.7' : 'green.8'}>{money(d.fees.debt)}</Text>
              <Text size="sm" c="dimmed" mt={4}>
                {owed.length ? `Meses vencidos: ${owed.map(fperiod).join(', ')}` : d.fees.paid_until ? `Pagó hasta ${fperiod(d.fees.paid_until)}` : 'Sin pagos todavía'}
              </Text>
              {d.fees.next_due && <Text size="sm" c="dimmed">Próximo vencimiento: {fdate(d.fees.next_due)}</Text>}
              {d.account_state.name === 'Moroso' && d.account_state.allows_entry && d.account_state.last_day_allowed && (
                <Text size="sm" fw={600} mt={4}>Puede ingresar hasta el {fdate(d.account_state.last_day_allowed)}</Text>
              )}
            </Paper>
          )}
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 8 }}>
          <Tabs defaultValue="datos" keepMounted={false}>
            <Tabs.List mb="md">
              <Tabs.Tab value="datos">Datos</Tabs.Tab>
              {can('payments.read') && <Tabs.Tab value="pagos">Pagos</Tabs.Tab>}
              {can('checkins.read') && <Tabs.Tab value="asistencia">Asistencia</Tabs.Tab>}
              <Tabs.Tab value="salud" c={d.health_declaration?.flagged.length ? 'plate.7' : undefined}>Salud</Tabs.Tab>
              <Tabs.Tab value="documentos">Documentos ({d.documents.length})</Tabs.Tab>
              <Tabs.Tab value="historial">Historial</Tabs.Tab>
            </Tabs.List>

            <Tabs.Panel value="datos">
              <Paper withBorder p="lg">
                <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
                  <Fact label="Fecha de nacimiento">{fdate(m.birth_date)}</Fact>
                  <Fact label="Teléfono">{m.phone}</Fact>
                  <Fact label="Correo">{m.email}</Fact>
                  <Fact label="Domicilio">{m.address}</Fact>
                  <Fact label="Socio desde">{fdate(m.joined_on)}</Fact>
                  <Fact label="Certificado médico hasta">{m.medical_certificate_until ? fdate(m.medical_certificate_until) : 'No presentó'}</Fact>
                  <Fact label="Cuota mensual">{money(m.activity.monthly_fee)}</Fact>
                  <Fact label="Usuario del portal">{d.portal_username ?? 'Sin acceso'}</Fact>
                  <Fact label="Observaciones">{m.notes}</Fact>
                </SimpleGrid>
              </Paper>
            </Tabs.Panel>

            <Tabs.Panel value="pagos">
              <Paper withBorder>
                <Table>
                  <Table.Thead><Table.Tr><Table.Th>Período</Table.Th><Table.Th>Fecha</Table.Th><Table.Th>Medio</Table.Th><Table.Th ta="right">Importe</Table.Th><Table.Th /></Table.Tr></Table.Thead>
                  <Table.Tbody>
                    {(account.data?.payments ?? []).map((p) => (
                      <Table.Tr key={p.id} c={p.voided ? 'dimmed' : undefined} td={p.voided ? 'line-through' : undefined}>
                        <Table.Td>{fperiod(p.period)}</Table.Td>
                        <Table.Td className="num">{fdatetime(p.paid_at)}</Table.Td>
                        <Table.Td>{METHOD_LABEL[p.method] ?? p.method}{p.transaction_id ? ' (en línea)' : ''}</Table.Td>
                        <Table.Td ta="right" className="num">{money(p.amount)}</Table.Td>
                        <Table.Td>
                          <Group gap={4} justify="flex-end" wrap="nowrap">
                            {p.voided && <Text size="xs" td="none">Anulado: {p.void_reason}</Text>}
                            <ActionIcon variant="subtle" aria-label="Ver comprobante" onClick={() => api.download(`/payments/${p.id}/receipt`, undefined, true)}>
                              <IconFileDownload size={18} />
                            </ActionIcon>
                            {!p.voided && can('payments.void') && (
                              <Button size="compact-xs" variant="subtle" color="red" onClick={() => voidPayment(p, (reason) => voidIt.mutate({ p, reason }))}>Anular</Button>
                            )}
                          </Group>
                        </Table.Td>
                      </Table.Tr>
                    ))}
                  </Table.Tbody>
                </Table>
                {account.data?.payments.length === 0 && <Empty>Todavía no registró pagos.</Empty>}
              </Paper>
            </Tabs.Panel>

            <Tabs.Panel value="asistencia">
              <Paper withBorder>
                <Table>
                  <Table.Thead><Table.Tr><Table.Th>Fecha y hora</Table.Th><Table.Th>Sucursal</Table.Th><Table.Th>Resultado</Table.Th><Table.Th>Registró</Table.Th></Table.Tr></Table.Thead>
                  <Table.Tbody>
                    {(checkins.data?.items ?? []).map((c) => (
                      <Table.Tr key={c.id}>
                        <Table.Td className="num">{fdatetime(c.at)}</Table.Td>
                        <Table.Td>{c.branch}</Table.Td>
                        <Table.Td c={c.allowed ? 'green.8' : 'plate.7'}>{c.allowed ? 'Ingresó' : `Bloqueado: ${c.reasons.join('; ')}`}</Table.Td>
                        <Table.Td>{c.registered_by}</Table.Td>
                      </Table.Tr>
                    ))}
                  </Table.Tbody>
                </Table>
                {checkins.data?.items.length === 0 && <Empty>Sin ingresos registrados.</Empty>}
              </Paper>
            </Tabs.Panel>

            {/* Declaración jurada de salud that the member completes in the portal (2026 design). */}
            <Tabs.Panel value="salud">
              <Paper withBorder p="lg">
                {!d.health_declaration ? (
                  <Empty>Todavía no completó la declaración jurada de salud. La completa desde el portal del socio.</Empty>
                ) : (
                  <Stack gap="xs">
                    <Text c={d.health_declaration.expired ? 'plate.7' : 'dimmed'} size="sm">
                      Completada el {fdate(d.health_declaration.submitted_at)},{' '}
                      {d.health_declaration.expired ? 'venció' : 'vale hasta'} el {fdate(d.health_declaration.valid_until)}.
                    </Text>
                    {d.health_declaration.flagged.length > 0 ? (
                      <>
                        <Text fw={600}>Informó:</Text>
                        {d.health_declaration.flagged.map((f) => <Text key={f} size="sm">• {f}</Text>)}
                        {d.health_declaration.details && <Text size="sm">{d.health_declaration.details}</Text>}
                      </>
                    ) : <Text>No informó condiciones de salud.</Text>}
                    <Text size="sm" mt="xs">Contacto de emergencia: {d.health_declaration.emergency_contact}, {d.health_declaration.emergency_phone}</Text>
                    <Text size="xs" c="dimmed">Firmó: {d.health_declaration.signature}</Text>
                  </Stack>
                )}
              </Paper>
            </Tabs.Panel>

            <Tabs.Panel value="documentos">
              <Paper withBorder p="md">
                {can('members.write') && (
                  <Group mb="md" align="flex-end">
                    <Select label="Tipo" value={docKind} onChange={setDocKind} w={200} allowDeselect={false}
                      data={[{ value: 'certificate', label: 'Certificado médico' }, { value: 'authorization', label: 'Autorización' }, { value: 'other', label: 'Otro' }]} />
                    <FileButton onChange={(f) => f && upload.mutate(f)} accept="application/pdf,image/png,image/jpeg">
                      {(props) => <Button {...props} leftSection={<IconUpload size={16} />} loading={upload.isPending}>Adjuntar archivo</Button>}
                    </FileButton>
                    <Text size="xs" c="dimmed">PDF, JPG o PNG de hasta 5 MB.</Text>
                  </Group>
                )}
                {d.documents.length === 0 && <Empty>No hay documentos adjuntos.</Empty>}
                <Stack gap={6}>
                  {d.documents.map((doc) => (
                    <Group key={doc.id} justify="space-between">
                      <Button variant="subtle" onClick={() => api.download(`/members/${id}/documents/${doc.id}`, undefined, true)}>{doc.filename}</Button>
                      <Group gap="xs">
                        <Text size="sm" c="dimmed">{fdatetime(doc.uploaded_at)}</Text>
                        {can('members.write') && (
                          <ActionIcon color="red" variant="subtle" aria-label="Eliminar documento" onClick={() => removeDoc.mutate(doc.id)}><IconTrash size={16} /></ActionIcon>
                        )}
                      </Group>
                    </Group>
                  ))}
                </Stack>
              </Paper>
            </Tabs.Panel>

            <Tabs.Panel value="historial">
              <Paper withBorder p="md">
                <Text fw={600} mb="xs">Altas y bajas</Text>
                <List size="sm" mb="md">
                  {d.status_history.map((s, i) => (
                    <List.Item key={i}>{fdate(s.at)}: {s.status === 'active' ? 'Alta' : 'Baja'}{s.reason ? ` (${s.reason})` : ''}</List.Item>
                  ))}
                </List>
                <Text fw={600} mb="xs">Cambios registrados</Text>
                {history.data?.length === 0 && <Text size="sm" c="dimmed">Sin cambios registrados.</Text>}
                <Stack gap={6}>
                  {(history.data ?? []).map((h) => (
                    <Text key={h.id} size="sm">
                      <Text span c="dimmed" className="num">{fdatetime(h.at)}</Text> {h.user ?? 'Sistema'}: {ACTION_LABEL[h.action] ?? h.action}
                      {h.action === 'update' && h.detail && `: ${Object.keys(h.detail).join(', ')}`}
                    </Text>
                  ))}
                </Stack>
                {!can('members.write') && <Alert mt="md" color="gray">Solo secretaría, encargados y gerencia pueden modificar datos.</Alert>}
              </Paper>
            </Tabs.Panel>
          </Tabs>
        </Grid.Col>
      </Grid>
      {editing && <MemberForm member={m} opened onClose={edit.close} onSaved={() => {}} />}
      {paying && <PaymentModal memberId={id} opened onClose={pay.close} />}
    </>
  )
}
