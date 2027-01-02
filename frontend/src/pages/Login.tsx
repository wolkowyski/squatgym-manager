import { Alert, Box, Button, Group, Paper, PasswordInput, SimpleGrid, Stack, Text, TextInput, Title, UnstyledButton } from '@mantine/core'
import { useForm } from '@mantine/form'
import { IconArrowLeft } from '@tabler/icons-react'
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

export default function Login({ onLogin, onCover }: { onLogin: () => void; onCover: () => void }) {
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
      <Box bg={'var(--panel)'} p={{ base: 'xl', md: 56 }} style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', overflow: 'hidden' }}>
        <Group gap="sm"><Plate size={38} ring={'var(--panel)'} /><Text className="display" fz={32} c="white">SquatGym</Text></Group>
        <Box my="xl">
          <Text className="display" c="white" fz={{ base: 50, md: 84 }} maw={560} lh={0.95}>
            Dos sucursales, una sola planilla.
          </Text>
          <Text c="var(--panel-ink)" fz="lg" maw={470} mt="lg">
            Socios, cuotas, ingreso, clases, kiosco y máquinas de French y de Laprida, en el mismo sistema.
          </Text>
          {/* A bar loaded with the four plates that identify the activities. It goes off the edge, like a real one. */}
          <Box visibleFrom="sm" mt={56} mr={-120} aria-hidden="true">
            <svg viewBox="0 0 620 170" style={{ width: '100%', display: 'block' }}>
              <rect x="0" y="78" width="620" height="14" rx="7" fill="#A5ADBA" />
              <rect x="150" y="68" width="16" height="34" rx="3" fill="#C6CBD3" />
              {[[PLATE.red, 170, 60], [PLATE.blue, 146, 50], [PLATE.yellow, 116, 42], [PLATE.green, 88, 34]].reduce<{ x: number; plates: React.ReactNode[] }>(({ x, plates }, [color, tall, wide]) => ({
                x: x + Number(wide) + 7,
                plates: [...plates, <g key={color} className="barbell-plate" style={{ '--from': '90px', animationDelay: `${plates.length * 110}ms` } as React.CSSProperties}>
                  <rect x={x} y={85 - Number(tall) / 2} width={wide} height={tall} rx={9} fill={String(color)} />
                  <rect x={x + Number(wide) - 8} y={95 - Number(tall) / 2} width={8} height={Number(tall) - 20} rx={3} fill="#000" opacity={0.16} />
                </g>],
              }), { x: 172, plates: [] }).plates}
            </svg>
          </Box>
        </Box>
        <Text c="var(--panel-ink)" size="sm">
          Implementación de la ERS del TPI de Análisis de Sistemas de Información (UTN FRRe). Escenario y datos ficticios.
        </Text>
      </Box>

      <Stack justify="center" p={{ base: 'lg', md: 56 }} maw={560} w="100%" mx="auto">
        <UnstyledButton onClick={onCover} fz="sm" c="var(--muted)"><Group gap={6}><IconArrowLeft size={16} />Volver a la portada</Group></UnstyledButton>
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
          <Paper p="md" mt="md">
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
