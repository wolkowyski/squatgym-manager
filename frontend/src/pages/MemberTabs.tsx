import { ActionIcon, Alert, Button, FileButton, Group, List, Paper, Select, SimpleGrid, Stack, Table, Text } from '@mantine/core'
import { IconFileDownload, IconTrash, IconUpload } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import { askText, Empty, useAction } from '../components'
import { ACTION_LABEL, fdate, fdatetime, fperiod, METHOD_LABEL, money } from '../format'
import { useSession } from '../session'
import type { Account, AuditEntry, CheckIn, MemberDetail, Page, Payment } from '../types'

/** What changes when something is saved from the page of a member. */
export const MEMBER_QUERIES = [['member'], ['account'], ['members'], ['member-history']]

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <Text size="sm" c="dimmed">{label}</Text>
      <Text>{children || '—'}</Text>
    </div>
  )
}

export function DataTab({ d }: { d: MemberDetail }) {
  const m = d.member
  return (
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
  )
}

export function PaymentsTab({ memberId }: { memberId: number }) {
  const { can } = useSession()
  const account = useQuery({ queryKey: ['account', memberId], queryFn: () => api.get<Account>(`/members/${memberId}/account`) })
  const voidIt = useAction(({ p, reason }: { p: Payment; reason: string }) => api.post(`/payments/${p.id}/void`, { reason }),
    { success: 'Pago anulado', invalidate: MEMBER_QUERIES })
  const askVoid = (p: Payment) => askText({ title: `Anular el pago de ${fperiod(p.period)}`, label: 'Motivo', confirm: 'Anular pago', danger: true,
    hint: 'El pago queda registrado como anulado y el mes vuelve a figurar como impago.' }, (reason) => voidIt.mutate({ p, reason }))
  return (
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
                    <Button size="compact-xs" variant="subtle" color="red" onClick={() => askVoid(p)}>Anular</Button>
                  )}
                </Group>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
      {account.data?.payments.length === 0 && <Empty>Todavía no registró pagos.</Empty>}
    </Paper>
  )
}

export function AttendanceTab({ memberId }: { memberId: number }) {
  const checkins = useQuery({ queryKey: ['checkins', 'member', memberId], queryFn: () => api.get<Page<CheckIn>>('/checkins', { member_id: memberId, limit: 50 }) })
  return (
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
  )
}

/** Declaración jurada de salud that the member completes in the portal (2026 design). */
export function HealthTab({ declaration: h }: { declaration: MemberDetail['health_declaration'] }) {
  if (!h) return <Paper withBorder p="lg"><Empty>Todavía no completó la declaración jurada de salud. La completa desde el portal del socio.</Empty></Paper>
  return (
    <Paper withBorder p="lg">
      <Stack gap="xs">
        <Text c={h.expired ? 'plate.7' : 'dimmed'} size="sm">
          Completada el {fdate(h.submitted_at)}, {h.expired ? 'venció' : 'vale hasta'} el {fdate(h.valid_until)}.
        </Text>
        {h.flagged.length > 0 ? (
          <>
            <Text fw={600}>Informó:</Text>
            {h.flagged.map((f) => <Text key={f} size="sm">• {f}</Text>)}
            {h.details && <Text size="sm">{h.details}</Text>}
          </>
        ) : <Text>No informó condiciones de salud.</Text>}
        <Text size="sm" mt="xs">Contacto de emergencia: {h.emergency_contact}, {h.emergency_phone}</Text>
        <Text size="xs" c="dimmed">Firmó: {h.signature}</Text>
      </Stack>
    </Paper>
  )
}

export function DocumentsTab({ d }: { d: MemberDetail }) {
  const { can } = useSession()
  const id = d.member.id
  const [docKind, setDocKind] = useState<string | null>('certificate')
  const upload = useAction((file: File) => {
    const form = new FormData()
    form.append('file', file)
    form.append('kind', docKind ?? 'other')
    return api.upload(`/members/${id}/documents`, form)
  }, { success: 'Documento adjuntado', invalidate: MEMBER_QUERIES })
  const removeDoc = useAction((docId: number) => api.delete(`/members/${id}/documents/${docId}`), { success: 'Documento eliminado', invalidate: MEMBER_QUERIES })
  return (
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
  )
}

export function HistoryTab({ d }: { d: MemberDetail }) {
  const { can } = useSession()
  const id = d.member.id
  const history = useQuery({ queryKey: ['member-history', id], queryFn: () => api.get<AuditEntry[]>(`/members/${id}/history`) })
  return (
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
  )
}
