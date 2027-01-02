import { Alert, Badge, Button, Grid, Paper, SegmentedControl, Select, Spoiler, Stack, Text, Textarea, TextInput } from '@mantine/core'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { BranchSelect, Empty, MemberPicker, PageHeader, useAction } from '../components'
import { fdatetime } from '../format'
import { useSession } from '../session'
import type { Message } from '../types'

const AUDIENCES = [
  { value: 'members:all', label: 'Todos los socios activos' },
  { value: 'members:branch', label: 'Socios de una sucursal' },
  { value: 'members:overdue', label: 'Socios con cuota vencida' },
  { value: 'member', label: 'Un socio' },
  { value: 'staff:all', label: 'Todo el personal' },
  { value: 'staff:teacher', label: 'Profesores' },
  { value: 'staff:advisor', label: 'Asesores de turno' },
]
const CHANNEL = { whatsapp: 'WhatsApp', email: 'Correo', system: 'Sistema' }

/** RU9: messages to members and staff. WhatsApp and e-mail are simulated: they go to this outbox. */
export default function Messages() {
  const { branchId } = useSession()
  const inside = useSearchParams()[0].get('canal') === 'system'
  const [v, setV] = useState({ channel: inside ? 'system' : 'whatsapp', audience: (inside ? 'staff:all' : 'members:overdue') as string | null, branch_id: String(branchId) as string | null, member_id: null as number | null, subject: '', body: '' })
  const outbox = useQuery({ queryKey: ['messages'], queryFn: () => api.get<Message[]>('/messages') })
  const send = useAction(() => api.post<Message>('/messages', { ...v, branch_id: v.audience === 'members:branch' ? Number(v.branch_id) : null }),
    { success: (m) => `Mensaje ${m.status === 'delivered' ? 'entregado a' : 'registrado para'} ${m.recipients.length} ${m.recipients.length === 1 ? 'persona' : 'personas'}`, invalidate: [['messages'], ['notifications']], onSuccess: () => setV({ ...v, subject: '', body: '' }) })
  return (
    <>
      <PageHeader title="Mensajes" description="Avisos a socios y personal: cambios de horario, eventos, recordatorios de cuota." />
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Paper p="md">
            <Stack>
              <SegmentedControl value={v.channel} onChange={(c) => setV({ ...v, channel: c })}
                data={[{ value: 'whatsapp', label: 'WhatsApp' }, { value: 'email', label: 'Correo' }, { value: 'system', label: 'Sistema' }]} />
              <Select label="Para" data={AUDIENCES} value={v.audience} onChange={(a) => setV({ ...v, audience: a })} allowDeselect={false} />
              {v.audience === 'members:branch' && <BranchSelect label="Sucursal" value={v.branch_id} onChange={(b) => setV({ ...v, branch_id: b })} />}
              {v.audience === 'member' && <MemberPicker value={v.member_id} onChange={(m) => setV({ ...v, member_id: m })} />}
              <TextInput label="Asunto" value={v.subject} onChange={(e) => setV({ ...v, subject: e.currentTarget.value })} />
              <Textarea label="Mensaje" autosize minRows={4} value={v.body} onChange={(e) => setV({ ...v, body: e.currentTarget.value })} />
              <Alert color="gray" p="xs">{v.channel === 'system' ? 'Les aparece en la campana a los que tienen usuario en el sistema.' : 'El envío por WhatsApp y correo está simulado: el mensaje queda en la bandeja con sus destinatarios.'}</Alert>
              <Button onClick={() => send.mutate(undefined)} loading={send.isPending} disabled={v.subject.length < 3 || v.body.length < 3}>Enviar</Button>
            </Stack>
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 7 }}>
          <Stack gap="sm">
            {(outbox.data ?? []).map((m) => (
              <Paper key={m.id} withBorder p="md">
                <Text component="div" fw={600}>{m.subject} <Badge ml={6} variant="light" color={m.channel === 'whatsapp' ? 'green' : 'blue'}>{CHANNEL[m.channel]}</Badge></Text>
                <Text size="sm" c="dimmed">{fdatetime(m.created_at)}, {m.sent_by}, {m.recipients.length} destinatarios ({m.status === 'simulated' ? 'envío simulado' : 'entregado'})</Text>
                <Text size="sm" mt={6}>{m.body}</Text>
                <Spoiler maxHeight={0} showLabel="Ver destinatarios" hideLabel="Ocultar" mt={4}>
                  <Text size="xs" c="dimmed">{m.recipients.map((r) => `${r.name} (${r.contact})`).join(', ')}</Text>
                </Spoiler>
              </Paper>
            ))}
            {outbox.data?.length === 0 && <Empty>Todavía no se enviaron mensajes.</Empty>}
          </Stack>
        </Grid.Col>
      </Grid>
    </>
  )
}
