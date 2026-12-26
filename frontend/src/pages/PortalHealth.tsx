import { Alert, Button, Checkbox, Group, Paper, SegmentedControl, Stack, Text, Textarea, TextInput, Title } from '@mantine/core'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api, ApiError } from '../api'
import { PageHeader } from '../components'
import { fdate } from '../format'
import { useSession } from '../session'
import type { HealthDeclaration, HealthForm } from '../types'

function Current({ declaration: current, onEdit }: { declaration: HealthDeclaration; onEdit: () => void }) {
  return (
    <Paper withBorder p="lg" maw={720}>
      <Alert color="green" title="Declaración vigente">
        La completaste el {fdate(current.submitted_at)} y vale hasta el {fdate(current.valid_until)}.
      </Alert>
      {current.flagged.length > 0 ? (
        <Stack gap={4} mt="md">
          <Text fw={600}>Informaste:</Text>
          {current.flagged.map((f) => <Text key={f} size="sm">• {f}</Text>)}
          {current.details && <Text size="sm" mt={4}>{current.details}</Text>}
        </Stack>
      ) : <Text mt="md">No informaste ninguna condición de salud.</Text>}
      <Text size="sm" mt="md">Contacto de emergencia: {current.emergency_contact}, {current.emergency_phone}</Text>
      <Button variant="light" mt="lg" onClick={onEdit}>Actualizar la declaración</Button>
    </Paper>
  )
}

/** CU "Completar Declaración Jurada de Salud" (2026 design, actor Alumno). */
export default function PortalHealth() {
  const { me } = useSession()
  const queryClient = useQueryClient()
  const form = useQuery({ queryKey: ['portal-health'], queryFn: () => api.get<HealthForm>('/portal/health-declaration') })
  const [answers, setAnswers] = useState<Record<string, boolean | undefined>>({})
  const [details, setDetails] = useState('')
  const [contact, setContact] = useState('')
  const [phone, setPhone] = useState('')
  const [signature, setSignature] = useState('')
  const [accepted, setAccepted] = useState(false)
  const [editing, setEditing] = useState(false)

  const current = form.data?.current
  useEffect(() => {
    if (current) {
      setAnswers(current.answers)
      setDetails(current.details ?? '')
      setContact(current.emergency_contact)
      setPhone(current.emergency_phone)
    }
  }, [current])

  const submit = useMutation({
    mutationFn: () => api.post<HealthDeclaration>('/portal/health-declaration', {
      answers, details, emergency_contact: contact, emergency_phone: phone, signature, accepted,
    }),
    onSuccess: () => {
      setEditing(false)
      setAccepted(false)
      setSignature('')
      queryClient.invalidateQueries({ queryKey: ['portal-health'] })
      queryClient.invalidateQueries({ queryKey: ['portal-plan'] })
      queryClient.invalidateQueries({ queryKey: ['notifications'] })
    },
  })
  const fields = submit.error instanceof ApiError ? submit.error.fields : {}

  if (!form.data) return null
  const anyYes = Object.values(answers).some(Boolean)
  const complete = form.data.questions.every((q) => answers[q.key] !== undefined)
  const showForm = !current || current.expired || editing

  return (
    <>
      <PageHeader title="Declaración jurada de salud" description="La completás una vez por año. Ayuda a que los profesores sepan qué tener en cuenta cuando entrenás." />
      {current && !showForm && <Current declaration={current} onEdit={() => setEditing(true)} />}
      {showForm && (
        <Paper withBorder p="lg" maw={720}>
          {current?.expired && <Alert color="yellow" mb="md">Tu declaración venció el {fdate(current.valid_until)}. Completá una nueva.</Alert>}
          {submit.error && <Alert color="red" mb="md" title="Revisá la declaración">{submit.error.message}</Alert>}
          <Stack gap="sm">
            {form.data.questions.map((q) => (
              <Group key={q.key} justify="space-between" wrap="nowrap" gap="md">
                <Text size="sm">{q.text}</Text>
                <SegmentedControl size="xs" data={[{ value: 'no', label: 'No' }, { value: 'yes', label: 'Sí' }]}
                  value={answers[q.key] === undefined ? '' : answers[q.key] ? 'yes' : 'no'}
                  onChange={(v) => setAnswers((a) => ({ ...a, [q.key]: v === 'yes' }))} />
              </Group>
            ))}
            {fields.answers && <Text c="red" size="sm">{fields.answers}</Text>}
            {anyYes && (
              <Textarea label="Contanos el detalle" description="Qué te pasa o pasó, desde cuándo y si estás en tratamiento." autosize minRows={2}
                value={details} onChange={(e) => setDetails(e.currentTarget.value)} error={fields.details} />
            )}
            <Title order={4} mt="sm">Contacto de emergencia</Title>
            <Group grow align="flex-start">
              <TextInput label="Nombre" value={contact} onChange={(e) => setContact(e.currentTarget.value)} />
              <TextInput label="Teléfono" inputMode="tel" value={phone} onChange={(e) => setPhone(e.currentTarget.value)} />
            </Group>
            <TextInput label="Firmá con tu nombre completo" placeholder={me.full_name} value={signature}
              onChange={(e) => setSignature(e.currentTarget.value)} />
            <Checkbox label="Declaro que los datos son verdaderos y que voy a avisar si mi salud cambia."
              checked={accepted} onChange={(e) => setAccepted(e.currentTarget.checked)} error={fields.accepted} />
            <Group justify="flex-end" mt="sm">
              {editing && <Button variant="default" onClick={() => setEditing(false)}>Cancelar</Button>}
              <Button loading={submit.isPending} disabled={!complete || !accepted || !signature || !contact || !phone}
                onClick={() => submit.mutate()}>Enviar declaración</Button>
            </Group>
          </Stack>
        </Paper>
      )}
    </>
  )
}
