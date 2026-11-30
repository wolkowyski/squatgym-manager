import { Badge, Button, Code, Group, Modal, Paper, PasswordInput, Select, Stack, Switch, Table, Text, TextInput } from '@mantine/core'
import { modals } from '@mantine/modals'
import { IconPlus } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api'
import { BranchSelect, PageHeader, useAction } from '../components'
import { ROLE_LABEL } from '../format'
import { useSession } from '../session'
import type { Role, UserAccount } from '../types'

/** RU10: user accounts and roles. */
export default function Users() {
  const { me, branches } = useSession()
  const [creating, setCreating] = useState(false)
  const [v, setV] = useState({ username: '', full_name: '', role: 'secretary' as string | null, branch_id: '1' as string | null, password: '' })
  const users = useQuery({ queryKey: ['users'], queryFn: () => api.get<UserAccount[]>('/users') })
  const roles = (Object.keys(ROLE_LABEL) as Role[]).filter((r) => me.role === 'manager' || r !== 'manager').map((r) => ({ value: r, label: ROLE_LABEL[r] }))
  const create = useAction(() => api.post('/users', { ...v, branch_id: v.branch_id ? Number(v.branch_id) : null }),
    { success: 'Usuario creado; deberá cambiar la contraseña al entrar', invalidate: [['users']], onSuccess: () => setCreating(false) })
  const update = useAction(({ id, ...body }: { id: number; is_active?: boolean; role?: string }) => api.patch(`/users/${id}`, body), { success: 'Usuario actualizado', invalidate: [['users']] })
  const reset = useAction((id: number) => api.post<{ temporary_password: string }>(`/users/${id}/reset-password`), {
    onSuccess: (r) => modals.open({ title: 'Contraseña temporal', children: <Stack><Text size="sm">Pasásela a la persona. Al entrar le va a pedir que la cambie.</Text><Code fz="lg">{r.temporary_password}</Code></Stack> }),
  })
  const branchName = (id: number | null) => branches.find((b) => b.id === id)?.name ?? 'Todas'

  return (
    <>
      <PageHeader title="Usuarios y roles" description="Cada rol ve solo las funciones que le corresponden."
        actions={<Button leftSection={<IconPlus size={18} />} onClick={() => setCreating(true)}>Nuevo usuario</Button>} />
      <Paper withBorder>
        <Table>
          <Table.Thead><Table.Tr><Table.Th>Nombre</Table.Th><Table.Th>Usuario</Table.Th><Table.Th>Rol</Table.Th><Table.Th>Sucursal</Table.Th><Table.Th>Activo</Table.Th><Table.Th /></Table.Tr></Table.Thead>
          <Table.Tbody>
            {(users.data ?? []).map((u) => (
              <Table.Tr key={u.id}>
                <Table.Td fw={500}>{u.full_name}{u.must_change_password && <Badge ml={6} size="xs" color="yellow" variant="light">Contraseña temporal</Badge>}</Table.Td>
                <Table.Td className="num">{u.username}</Table.Td>
                <Table.Td>{ROLE_LABEL[u.role]}</Table.Td>
                <Table.Td>{branchName(u.branch_id)}</Table.Td>
                <Table.Td><Switch checked={u.is_active} disabled={u.id === me.id} aria-label={`Activo: ${u.full_name}`}
                  onChange={(e) => update.mutate({ id: u.id, is_active: e.currentTarget.checked })} /></Table.Td>
                <Table.Td ta="right"><Button size="compact-sm" variant="subtle" onClick={() => reset.mutate(u.id)}>Blanquear contraseña</Button></Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Paper>
      <Modal opened={creating} onClose={() => setCreating(false)} title="Nuevo usuario">
        <Stack>
          <TextInput label="Nombre y apellido" value={v.full_name} onChange={(e) => setV({ ...v, full_name: e.currentTarget.value })} />
          <TextInput label="Usuario" description="En minúsculas, sin espacios" value={v.username} onChange={(e) => setV({ ...v, username: e.currentTarget.value.toLowerCase() })} />
          <Group grow>
            <Select label="Rol" data={roles} value={v.role} onChange={(r) => setV({ ...v, role: r })} allowDeselect={false} />
            <BranchSelect label="Sucursal" value={v.branch_id} onChange={(b) => setV({ ...v, branch_id: b })} />
          </Group>
          <PasswordInput label="Contraseña inicial" description="Al menos 8 caracteres" value={v.password} onChange={(e) => setV({ ...v, password: e.currentTarget.value })} />
          <Group justify="flex-end"><Button onClick={() => create.mutate(undefined)} loading={create.isPending} disabled={!v.username || !v.full_name || v.password.length < 8}>Crear usuario</Button></Group>
        </Stack>
      </Modal>
    </>
  )
}
