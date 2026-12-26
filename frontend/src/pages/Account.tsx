import { Alert, Button, Grid, Group, Paper, PasswordInput, Stack, Switch, Text, TextInput, Title } from '@mantine/core'
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, tokenStore } from '../api'
import { PageHeader, useAction } from '../components'
import { ROLE_LABEL } from '../format'
import { useSession } from '../session'

/** "Mi perfil" of the prototype 2026: where the gym finds each employee. A member changes theirs at the front desk. */
function Contact() {
  const { me } = useSession()
  const [v, setV] = useState({ phone: me.phone ?? '', email: me.email ?? '' })
  const save = useAction(() => api.put('/auth/profile', { phone: v.phone || null, email: v.email || null }), { success: 'Datos guardados', invalidate: [['me'], ['employees']] })
  return (
    <Paper p="lg">
      <Title order={3} mb="md">Mis datos</Title>
      <Stack>
        <Group grow align="flex-start">
          <TextInput label="Teléfono" value={v.phone} onChange={(e) => setV({ ...v, phone: e.currentTarget.value })} />
          <TextInput label="Correo" type="email" value={v.email} onChange={(e) => setV({ ...v, email: e.currentTarget.value })} />
        </Group>
        <Button variant="default" onClick={() => save.mutate(undefined)} loading={save.isPending} disabled={v.phone === (me.phone ?? '') && v.email === (me.email ?? '')}>Guardar mis datos</Button>
      </Stack>
    </Paper>
  )
}

/** RSW 10.1.5 (password change) and RSW 9.1.4 / 11.1.3 (notification preferences). */
export default function Account() {
  const { me } = useSession()
  const queryClient = useQueryClient()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [repeat, setRepeat] = useState('')
  // The new password closes every session; the answer has the token of this one.
  const change = useAction(() => api.post<{ access_token: string }>('/auth/password', { current_password: current, new_password: next }), {
    success: 'Contraseña actualizada', onSuccess: (r) => { tokenStore.set(r.access_token); setCurrent(''); setNext(''); setRepeat(''); queryClient.invalidateQueries({ queryKey: ['me'] }) },
  })
  const prefs = useAction((p: { email: boolean; in_app: boolean }) => api.put('/auth/preferences', p), {
    success: 'Preferencias guardadas', onSuccess: () => queryClient.invalidateQueries({ queryKey: ['me'] }),
  })
  const mismatch = repeat.length > 0 && next !== repeat
  return (
    <>
      <PageHeader title="Mi cuenta" description={`${me.full_name}, ${ROLE_LABEL[me.role]}${me.branch_name ? ` en ${me.branch_name}` : ''}`} />
      {me.must_change_password && <Alert color="yellow" mb="lg">Estás usando una contraseña temporal. Cambiala antes de seguir.</Alert>}
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 6 }}>
          <Paper p="lg">
            <Title order={3} mb="md">Cambiar contraseña</Title>
            <Stack>
              <PasswordInput label="Contraseña actual" value={current} onChange={(e) => setCurrent(e.currentTarget.value)} />
              <PasswordInput label="Contraseña nueva" description="Al menos 8 caracteres" value={next} onChange={(e) => setNext(e.currentTarget.value)} />
              <PasswordInput label="Repetila" value={repeat} onChange={(e) => setRepeat(e.currentTarget.value)} error={mismatch ? 'No coinciden' : undefined} />
              <Button onClick={() => change.mutate(undefined)} disabled={!current || next.length < 8 || next !== repeat} loading={change.isPending}>Cambiar contraseña</Button>
            </Stack>
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 6 }}>
          <Stack gap="lg">
          {me.employee_id && <Contact />}
          <Paper p="lg">
            <Title order={3} mb="md">Avisos</Title>
            <Stack>
              <Switch label="Ver avisos en el sistema" checked={me.preferences.in_app} onChange={(e) => prefs.mutate({ ...me.preferences, in_app: e.currentTarget.checked })} />
              <Switch label="Recibir además una copia por correo" checked={me.preferences.email} onChange={(e) => prefs.mutate({ ...me.preferences, email: e.currentTarget.checked })} />
              <Text size="sm" c="dimmed">El envío de correos está simulado: las copias quedan en la bandeja de Mensajes.</Text>
            </Stack>
          </Paper>
          </Stack>
        </Grid.Col>
      </Grid>
    </>
  )
}
