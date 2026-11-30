import { Button, Group, Modal, Select, SimpleGrid, Stack, Textarea, TextInput } from '@mantine/core'
import { DateInput } from '@mantine/dates'
import { useForm } from '@mantine/form'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api'
import { BranchSelect, useAction } from '../components'
import { isoDay, money } from '../format'
import { useSession } from '../session'
import type { Activity, Member, MemberDetail } from '../types'

interface Values {
  first_name: string
  last_name: string
  dni: string
  birth_date: Date | null
  phone: string
  email: string
  address: string
  activity_id: string | null
  branch_id: string
  medical_certificate_until: Date | null
  notes: string
}

/** RSW 1.1.1 / 1.1.3: registration and edition of a member. */
export default function MemberForm({ member, opened, onClose, onSaved }: {
  member?: Member
  opened: boolean
  onClose: () => void
  onSaved: (detail: MemberDetail) => void
}) {
  const { branchId } = useSession()
  const activities = useQuery({ queryKey: ['activities'], queryFn: () => api.get<Activity[]>('/activities') })
  const form = useForm<Values>({
    initialValues: {
      first_name: member?.first_name ?? '', last_name: member?.last_name ?? '', dni: member?.dni ?? '',
      birth_date: member?.birth_date ? new Date(member.birth_date + 'T00:00') : null, phone: member?.phone ?? '',
      email: member?.email ?? '', address: member?.address ?? '',
      activity_id: member ? String(member.activity.id) : null, branch_id: String(member?.branch.id ?? branchId),
      medical_certificate_until: member?.medical_certificate_until ? new Date(member.medical_certificate_until + 'T00:00') : null,
      notes: member?.notes ?? '',
    },
    validate: {
      first_name: (v) => (v.trim() ? null : 'Completá el nombre'),
      last_name: (v) => (v.trim() ? null : 'Completá el apellido'),
      dni: (v) => (/^\d{7,8}$/.test(v) ? null : 'El DNI tiene 7 u 8 números, sin puntos'),
      activity_id: (v) => (v ? null : 'Elegí la actividad'),
      email: (v) => (!v || /^\S+@\S+\.\S+$/.test(v) ? null : 'El correo no es válido'),
    },
  })
  const save = useAction((values: Values) => {
    const body = {
      ...values, activity_id: Number(values.activity_id), branch_id: Number(values.branch_id),
      birth_date: values.birth_date ? isoDay(values.birth_date) : null,
      medical_certificate_until: values.medical_certificate_until ? isoDay(values.medical_certificate_until) : null,
      email: values.email || null, phone: values.phone || null, address: values.address || null, notes: values.notes || null,
    }
    return member ? api.patch<MemberDetail>(`/members/${member.id}`, body) : api.post<MemberDetail>('/members', body)
  }, {
    success: member ? 'Cambios guardados' : 'Socio registrado',
    invalidate: [['members'], ['member']],
    onSuccess: (detail) => { onSaved(detail); onClose() },
  })

  return (
    <Modal opened={opened} onClose={onClose} title={member ? 'Editar socio' : 'Nuevo socio'} size="lg">
      <form onSubmit={form.onSubmit((v) => save.mutate(v))}>
        <Stack>
          <SimpleGrid cols={{ base: 1, sm: 2 }}>
            <TextInput label="Nombre" required {...form.getInputProps('first_name')} />
            <TextInput label="Apellido" required {...form.getInputProps('last_name')} />
            <TextInput label="DNI" required inputMode="numeric" {...form.getInputProps('dni')} />
            <DateInput label="Fecha de nacimiento" valueFormat="DD/MM/YYYY" clearable {...form.getInputProps('birth_date')} />
            <TextInput label="Teléfono" {...form.getInputProps('phone')} />
            <TextInput label="Correo" {...form.getInputProps('email')} />
          </SimpleGrid>
          <TextInput label="Domicilio" {...form.getInputProps('address')} />
          <SimpleGrid cols={{ base: 1, sm: 3 }}>
            <Select label="Actividad" required {...form.getInputProps('activity_id')}
              data={(activities.data ?? []).map((a) => ({ value: String(a.id), label: `${a.name} (${money(a.monthly_fee)})` }))} />
            <BranchSelect label="Sucursal" {...form.getInputProps('branch_id')} />
            <DateInput label="Certificado médico hasta" valueFormat="DD/MM/YYYY" clearable
              {...form.getInputProps('medical_certificate_until')} />
          </SimpleGrid>
          <Textarea label="Observaciones" autosize minRows={2} {...form.getInputProps('notes')} />
          <Group justify="flex-end">
            <Button variant="default" onClick={onClose}>Cancelar</Button>
            <Button type="submit" loading={save.isPending}>{member ? 'Guardar cambios' : 'Registrar socio'}</Button>
          </Group>
        </Stack>
      </form>
    </Modal>
  )
}
