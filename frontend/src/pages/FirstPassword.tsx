import { Center, Group, Paper, Text, Title, UnstyledButton } from '@mantine/core'
import Plate from '../Plate'
import { useSession } from '../session'
import { PasswordForm } from './Account'

/** Whoever comes in with a temporary password picks their own before anything else: somebody else knows that one. */
export default function FirstPassword() {
  const { me, logout } = useSession()
  return (
    <Center mih="100vh" p="md">
      <Paper p={{ base: 'lg', sm: 'xl' }} w="100%" maw={440}>
        <Group gap="sm" mb="lg"><Plate size={34} ring="var(--mantine-color-body)" /><Text className="display" fz={30}>SquatGym</Text></Group>
        <Title order={2} mb={6}>Elegí tu contraseña</Title>
        <Text c="var(--muted)" mb="lg">{me.full_name}, entraste con una contraseña temporal que conoce otra persona. Cambiala por una tuya para seguir.</Text>
        <PasswordForm />
        <UnstyledButton mt="lg" fz="sm" c="var(--muted)" onClick={logout}>Salir y entrar con otro usuario</UnstyledButton>
      </Paper>
    </Center>
  )
}
