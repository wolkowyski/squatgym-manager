import { Alert, Box, Button, Group, Paper, PasswordInput, SimpleGrid, Stack, Text, TextInput, Title, UnstyledButton } from '@mantine/core'
import { useForm } from '@mantine/form'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import Plate from '../Plate'
import { PLATE } from '../theme'

const DEMO_USERS = [
  { username: 'gerencia', who: 'Gerencia', note: 'panel de ambas sucursales, informes, usuarios' },
  { username: 'encargado', who: 'Encargada (Centro)', note: 'clases, personal, tareas, anulaciones' },
  { username: 'secretaria', who: 'Secretaría', note: 'socios, pagos, kiosco, mensajes' },
  { username: 'asesor', who: 'Asesor de turno', note: 'control de ingreso e incidencias' },
  { username: 'profesora', who: 'Profesora', note: 'sus clases y la asistencia' },
  { username: 'mantenimiento', who: 'Mantenimiento', note: 'máquinas, incidencias y service' },
  { username: 'socio', who: 'Socio', note: 'su estado de cuenta y el pago en línea (diseño 2026)' },
]

export default function Login({ onLogin }: { onLogin: () => void }) {
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const health = useQuery({ queryKey: ['health'], queryFn: () => api.get<{ demo: boolean }>('/health') })
  const form = useForm({ initialValues: { username: '', password: '' } })

  const submit = async (values: { username: string; password: string }) => {
    setLoading(true)
    setError(null)
    try {
      await api.login(values.username, values.password)
      onLogin()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <SimpleGrid cols={{ base: 1, md: 2 }} spacing={0} mih="100vh">
      <Box bg="iron.9" p={{ base: 'xl', md: 56 }} style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
        <Group gap="sm"><Plate size={34} /><Text className="display" fz={30} c="white">SquatGym</Text></Group>
        <Stack gap="lg" my="xl">
          <Text className="display" c="white" fz={{ base: 48, md: 72 }} maw={520}>
            Dos sucursales, una sola planilla.
          </Text>
          <Text c="#c6cbd3" fz="lg" maw={460}>
            Socios, cuotas, ingreso, clases, kiosco y máquinas de French y de Laprida, en el mismo sistema.
          </Text>
          <Group gap={10} aria-hidden="true">
            {[PLATE.red, PLATE.blue, PLATE.yellow, PLATE.green].map((c, i) => <Plate key={c} size={64 - i * 10} color={c} ring="#2A2E35" />)}
          </Group>
        </Stack>
        <Text c="#8a94a4" size="sm">
          Implementación de la ERS del TPI de Análisis de Sistemas de Información (UTN FRRe). Escenario y datos ficticios.
        </Text>
      </Box>

      <Stack justify="center" p={{ base: 'lg', md: 56 }} maw={560} w="100%" mx="auto">
        <Title order={2}>Iniciar sesión</Title>
        <form onSubmit={form.onSubmit(submit)}>
          <Stack>
            <TextInput label="Usuario" autoComplete="username" required {...form.getInputProps('username')} />
            <PasswordInput label="Contraseña" autoComplete="current-password" required {...form.getInputProps('password')} />
            {error && <Alert color="red">{error}</Alert>}
            <Button type="submit" loading={loading} size="md">Entrar</Button>
          </Stack>
        </form>

        {health.data?.demo && (
          <Paper withBorder p="md" mt="md">
            <Text fw={600} mb={4}>Usuarios de prueba</Text>
            <Text size="sm" c="dimmed" mb="sm">Todos usan la contraseña <b>squatgym</b>. Elegí uno para completar el formulario.</Text>
            <Stack gap={4}>
              {DEMO_USERS.map((u) => (
                <UnstyledButton key={u.username} onClick={() => form.setValues({ username: u.username, password: 'squatgym' })}
                  p={6} style={{ borderRadius: 4 }} className="demo-user">
                  <Text size="sm"><b>{u.who}</b> <Text span c="dimmed">({u.username}): {u.note}</Text></Text>
                </UnstyledButton>
              ))}
            </Stack>
          </Paper>
        )}
      </Stack>
    </SimpleGrid>
  )
}
