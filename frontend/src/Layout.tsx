import { ActionIcon, AppShell, Badge, Burger, Group, Indicator, Menu, NavLink, Popover, ScrollArea, SegmentedControl,
  Stack, Text, UnstyledButton } from '@mantine/core'
import { useDisclosure } from '@mantine/hooks'
import { IconBarbell, IconBell, IconBox, IconCalendarEvent, IconChartBar, IconChecklist, IconDoorEnter, IconHeartbeat,
  IconHistory, IconCreditCard, IconHome, IconId, IconLogout, IconMessage, IconNotebook, IconClipboardList, IconReceipt2, IconSettings, IconUserShield,
  IconUsers, IconUsersGroup, IconTool } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from './api'
import { fdatetime, ROLE_LABEL } from './format'
import Plate from './Plate'
import { useSession } from './session'
import { PLATE } from './theme'
import type { Notification } from './types'

// Every use case of the actor Alumno in the 2026 design.
const MEMBER_NAV = [
  { to: '/', label: 'Mi estado de cuenta', icon: IconReceipt2 },
  { to: '/pagar', label: 'Realizar pago', icon: IconCreditCard },
  { to: '/plan', label: 'Mi plan', icon: IconId },
  { to: '/cronograma', label: 'Cronograma', icon: IconCalendarEvent },
  { to: '/asistencia', label: 'Mi asistencia', icon: IconHistory },
  { to: '/salud', label: 'Declaración de salud', icon: IconHeartbeat },
  { to: '/notificaciones', label: 'Avisos', icon: IconBell },
]

const NAV = [
  { to: '/', label: 'Inicio', icon: IconHome },
  { to: '/ingreso', label: 'Ingreso', icon: IconDoorEnter, permission: 'checkins.write' },
  { to: '/socios', label: 'Socios', icon: IconUsers, permission: 'members.read' },
  { to: '/pagos', label: 'Pagos y cuotas', icon: IconReceipt2, permission: 'payments.read' },
  { to: '/clases', label: 'Clases', icon: IconCalendarEvent },
  { to: '/planificaciones', label: 'Planificaciones', icon: IconClipboardList, permission: 'plans.write' },
  { to: '/stock', label: 'Kiosco y stock', icon: IconBox, permission: 'stock.read' },
  { to: '/maquinas', label: 'Máquinas', icon: IconTool },
  { to: '/personal', label: 'Personal y turnos', icon: IconUsersGroup, permission: 'staff.read' },
  { to: '/tareas', label: 'Tareas', icon: IconChecklist },
  { to: '/novedades', label: 'Novedades', icon: IconNotebook, permission: 'logbook.read' },
  { to: '/informes', label: 'Informes', icon: IconChartBar, permission: 'reports.read' },
  { to: '/mensajes', label: 'Mensajes', icon: IconMessage, permission: 'messages.send' },
  { to: '/usuarios', label: 'Usuarios', icon: IconUserShield, permission: 'users.manage' },
  { to: '/auditoria', label: 'Auditoría', icon: IconHistory, permission: 'audit.read' },
]

function NotificationBell() {
  const navigate = useNavigate()
  const notes = useQuery({
    queryKey: ['notifications'], queryFn: () => api.get<Notification[]>('/notifications', { limit: 30 }),
    refetchInterval: 60_000,
  })
  const unread = (notes.data ?? []).filter((n) => !n.read)
  return (
    <Popover width={380} position="bottom-end" shadow="md">
      <Popover.Target>
        <Indicator label={unread.length} size={16} disabled={!unread.length} color="plate" offset={4}>
          <ActionIcon variant="subtle" color="iron" size="lg" aria-label={`Notificaciones: ${unread.length} sin leer`}>
            <IconBell size={20} />
          </ActionIcon>
        </Indicator>
      </Popover.Target>
      <Popover.Dropdown p={0}>
        <ScrollArea.Autosize mah={420}>
          {unread.length === 0 && <Text c="dimmed" p="md" size="sm">No tenés avisos sin leer.</Text>}
          {unread.slice(0, 10).map((n) => (
            <UnstyledButton key={n.id} w="100%" p="sm" style={{ borderBottom: '1px solid var(--mantine-color-gray-2)' }}
              onClick={() => { api.post(`/notifications/${n.id}/read`).then(() => notes.refetch()); if (n.link) navigate(n.link) }}>
              <Text size="sm" fw={500}>{n.title}</Text>
              {n.body && <Text size="xs" c="dimmed" lineClamp={2}>{n.body}</Text>}
              <Text size="xs" c="dimmed">{fdatetime(n.created_at)}</Text>
            </UnstyledButton>
          ))}
        </ScrollArea.Autosize>
        <Group p="xs" justify="space-between">
          <UnstyledButton fz="sm" c="plate.7" onClick={() => navigate('/notificaciones')}>Ver todos</UnstyledButton>
          {unread.length > 0 && (
            <UnstyledButton fz="sm" c="dimmed" onClick={() => api.post('/notifications/read-all').then(() => notes.refetch())}>
              Marcar como leídos
            </UnstyledButton>
          )}
        </Group>
      </Popover.Dropdown>
    </Popover>
  )
}

export default function Layout({ children }: { children: ReactNode }) {
  const { me, can, branches, branchId, setBranchId, logout } = useSession()
  const [opened, { toggle, close }] = useDisclosure()
  const location = useLocation()
  const isMember = me.role === 'member'
  const items = isMember ? MEMBER_NAV : NAV.filter((item) => !item.permission || can(item.permission))

  const branchPicker = !isMember && branches.length > 1 && (
    <SegmentedControl size="xs" value={String(branchId)} onChange={(v) => setBranchId(Number(v))}
      data={branches.map((b) => ({ value: String(b.id), label: b.name }))} />
  )

  return (
    <AppShell header={{ height: 60 }} navbar={{ width: 236, breakpoint: 'sm', collapsed: { mobile: !opened } }} padding="lg">
      <AppShell.Header px="md" style={{ borderBottom: `3px solid ${PLATE.red}` }}>
        <Group h="100%" justify="space-between" wrap="nowrap">
          <Group gap="sm" wrap="nowrap">
            <Burger opened={opened} onClick={toggle} hiddenFrom="sm" size="sm" aria-label="Abrir menú" />
            <Plate />
            <Text className="display" fz={26} c="iron.9">SquatGym</Text>
          </Group>
          <Group gap="md" wrap="nowrap">
            {branchPicker && (
              <Group gap={6} visibleFrom="xs" wrap="nowrap">
                <Text size="sm" c="dimmed">Sucursal</Text>
                {branchPicker}
              </Group>
            )}
            <NotificationBell />
            <Menu position="bottom-end" width={220}>
              <Menu.Target>
                <UnstyledButton aria-label="Menú de usuario">
                  <Stack gap={0} align="flex-end">
                    <Text size="sm" fw={600} lh={1.2}>{me.full_name}</Text>
                    <Text size="xs" c="dimmed" lh={1.2}>{ROLE_LABEL[me.role]}</Text>
                  </Stack>
                </UnstyledButton>
              </Menu.Target>
              <Menu.Dropdown>
                <Menu.Item component={Link} to="/mi-cuenta" leftSection={<IconSettings size={16} />}>Mi cuenta</Menu.Item>
                <Menu.Item color="red" leftSection={<IconLogout size={16} />} onClick={logout}>Cerrar sesión</Menu.Item>
              </Menu.Dropdown>
            </Menu>
          </Group>
        </Group>
      </AppShell.Header>

      <AppShell.Navbar p="sm" bg="iron.9" style={{ borderRight: 0 }}>
        {/* The header of a phone has no room for it. */}
        {branchPicker && <AppShell.Section hiddenFrom="xs" mb="sm">{branchPicker}</AppShell.Section>}
        <AppShell.Section grow component={ScrollArea}>
          {items.map(({ to, label, icon: Icon }) => {
            const active = to === '/' ? location.pathname === '/' : location.pathname.startsWith(to)
            return (
              <NavLink key={to} component={Link} to={to} label={label} onClick={close} active={active}
                leftSection={<Icon size={19} stroke={1.6} />} variant="filled" color="plate"
                styles={{ root: { borderRadius: 4, color: active ? undefined : '#d6dae1' }, label: { fontSize: 15 } }} />
            )
          })}
        </AppShell.Section>
        <AppShell.Section>
          <Group gap={8} p="xs">
            <IconBarbell size={16} color="#8a94a4" />
            <Text size="xs" c="#8a94a4">{isMember ? `Socio de ${me.branch_name}` : me.branch_name ? `Cuenta de ${me.branch_name}` : 'Todas las sucursales'}</Text>
          </Group>
          {me.must_change_password && (
            <Badge color="yellow" variant="filled" fullWidth component={Link} to="/mi-cuenta" style={{ cursor: 'pointer' }}>
              Cambiá tu contraseña
            </Badge>
          )}
        </AppShell.Section>
      </AppShell.Navbar>

      <AppShell.Main>{children}</AppShell.Main>
    </AppShell>
  )
}
