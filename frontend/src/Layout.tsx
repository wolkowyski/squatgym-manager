import { ActionIcon, AppShell, Avatar, Box, Burger, Group, Indicator, Menu, Popover, ScrollArea, SegmentedControl, Stack, Text,
  UnstyledButton, useComputedColorScheme, useMantineColorScheme } from '@mantine/core'
import { useDisclosure } from '@mantine/hooks'
import { IconBarbell, IconBell, IconBox, IconCalendarEvent, IconChartBar, IconChecklist, IconCreditCard, IconClipboardList, IconDoorEnter, IconDots, IconHeartbeat, IconHelp,
  IconHistory, IconHome, IconId, IconLogout, IconMessage, IconMoon, IconNotebook, IconPalette, IconReceipt2, IconSettings, IconSun, IconTool, IconUserShield,
  IconUsers, IconUsersGroup, type Icon } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from './api'
import { fdatetime, ROLE_LABEL } from './format'
import LookPicker from './Looks'
import Plate from './Plate'
import Search from './Search'
import { useSession } from './session'
import type { Notification } from './types'

/** The groups of the menu: only the HexaCode look writes their names. */
const GROUPS = ['Recepción', 'Gimnasio', 'Administración']

interface Item { to: string; label: string; icon: Icon; permission?: string; short?: string }

// Every use case of the actor Alumno in the 2026 design. The ones with a short name go in the bottom bar of a phone.
const MEMBER_NAV: Item[][] = [[
  { to: '/', label: 'Mi estado de cuenta', icon: IconId, short: 'Carnet' },
  { to: '/pagar', label: 'Realizar pago', icon: IconCreditCard, short: 'Pagar' },
  { to: '/cronograma', label: 'Cronograma', icon: IconCalendarEvent, short: 'Clases' },
  { to: '/asistencia', label: 'Mi asistencia', icon: IconHistory, short: 'Asistencia' },
], [
  { to: '/plan', label: 'Mi plan', icon: IconReceipt2 },
  { to: '/salud', label: 'Declaración de salud', icon: IconHeartbeat },
  { to: '/notificaciones', label: 'Avisos', icon: IconBell },
  { to: '/ayuda', label: 'Ayuda', icon: IconHelp },
]]

// The front desk, the gym and the office: the order in which each role uses them.
const NAV: Item[][] = [[
  { to: '/', label: 'Inicio', icon: IconHome },
  { to: '/ingreso', label: 'Ingreso', icon: IconDoorEnter, permission: 'checkins.write' },
  { to: '/socios', label: 'Socios', icon: IconUsers, permission: 'members.read' },
  { to: '/pagos', label: 'Pagos y cuotas', icon: IconReceipt2, permission: 'payments.read' },
  { to: '/stock', label: 'Kiosco y stock', icon: IconBox, permission: 'stock.read' },
], [
  { to: '/clases', label: 'Clases', icon: IconCalendarEvent },
  { to: '/planificaciones', label: 'Planificaciones', icon: IconClipboardList, permission: 'plans.write' },
  { to: '/maquinas', label: 'Máquinas', icon: IconTool },
], [
  { to: '/tareas', label: 'Tareas', icon: IconChecklist },
  { to: '/novedades', label: 'Novedades', icon: IconNotebook, permission: 'logbook.read' },
  { to: '/personal', label: 'Personal y turnos', icon: IconUsersGroup, permission: 'staff.read' },
  { to: '/mensajes', label: 'Mensajes', icon: IconMessage, permission: 'messages.send' },
  { to: '/informes', label: 'Informes', icon: IconChartBar, permission: 'reports.read' },
  { to: '/usuarios', label: 'Usuarios', icon: IconUserShield, permission: 'users.manage' },
  { to: '/auditoria', label: 'Auditoría', icon: IconHistory, permission: 'audit.read' },
]]

function NotificationBell() {
  const navigate = useNavigate()
  const notes = useQuery({
    queryKey: ['notifications'], queryFn: () => api.get<Notification[]>('/notifications', { limit: 30 }),
    refetchInterval: 60_000,
  })
  const unread = (notes.data ?? []).filter((n) => !n.read)
  return (
    <Popover width="min(380px, 94vw)" position="bottom-end" shadow="md">
      <Popover.Target>
        <Indicator label={unread.length} size={16} disabled={!unread.length} color="plate" offset={4}>
          <ActionIcon variant="subtle" color="gray" size="lg" aria-label={`Notificaciones: ${unread.length} sin leer`}>
            <IconBell size={20} />
          </ActionIcon>
        </Indicator>
      </Popover.Target>
      <Popover.Dropdown p={0}>
        <ScrollArea.Autosize mah={420}>
          {unread.length === 0 && <Text c="dimmed" p="md" size="sm">No tenés avisos sin leer.</Text>}
          {unread.slice(0, 10).map((n) => (
            <UnstyledButton key={n.id} w="100%" p="sm" style={{ borderBottom: '1px solid var(--line)' }}
              onClick={() => { api.post(`/notifications/${n.id}/read`).then(() => notes.refetch()); if (n.link) navigate(n.link) }}>
              <Text size="sm" fw={500}>{n.title}</Text>
              {n.body && <Text size="xs" c="dimmed" lineClamp={2}>{n.body}</Text>}
              <Text size="xs" c="dimmed">{fdatetime(n.created_at)}</Text>
            </UnstyledButton>
          ))}
        </ScrollArea.Autosize>
        <Group p="xs" justify="space-between">
          <UnstyledButton fz="sm" c="var(--accent)" onClick={() => navigate('/notificaciones')}>Ver todos</UnstyledButton>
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

function LookMenu() {
  return (
    <Popover width={330} position="bottom-end" shadow="md">
      <Popover.Target>
        <ActionIcon variant="subtle" color="gray" size="lg" aria-label="Cambiar la apariencia" visibleFrom="sm"><IconPalette size={20} /></ActionIcon>
      </Popover.Target>
      <Popover.Dropdown><LookPicker /></Popover.Dropdown>
    </Popover>
  )
}

function ThemeButton() {
  const { setColorScheme } = useMantineColorScheme()
  const isDark = useComputedColorScheme('light') === 'dark'
  return (
    <ActionIcon variant="subtle" color="gray" size="lg" onClick={() => setColorScheme(isDark ? 'light' : 'dark')} aria-label={isDark ? 'Usar el tema claro' : 'Usar el tema oscuro'}>
      {isDark ? <IconSun size={20} /> : <IconMoon size={20} />}
    </ActionIcon>
  )
}

export default function Layout({ children }: { children: ReactNode }) {
  const { me, can, branches, branchId, setBranchId, logout } = useSession()
  const [opened, { toggle, close }] = useDisclosure()
  const { pathname } = useLocation()
  const isMember = me.role === 'member'
  const groups = (isMember ? MEMBER_NAV : NAV).map((group) => group.filter((item) => !item.permission || can(item.permission))).filter((group) => group.length)
  const current = (to: string) => (to === '/' ? pathname === '/' : pathname.startsWith(to)) ? 'page' as const : undefined

  return (
    <AppShell header={{ height: 60 }} navbar={{ width: 232, breakpoint: 'sm', collapsed: { mobile: !opened } }} padding={{ base: 'md', sm: 'xl' }}
      footer={{ height: 62, collapsed: !isMember }} layout="alt">
      <AppShell.Header px="md">
        <Group h="100%" justify="space-between" wrap="nowrap" gap="sm">
          <Burger opened={opened} onClick={toggle} hiddenFrom="sm" size="sm" aria-label="Abrir menú" />
          <Link to="/" className="brand-bar display">Squat Gym</Link>
          {isMember ? <Text className="display brand-member" fz={26} hiddenFrom="sm">SquatGym</Text> : <Search pages={groups.flat()} />}
          <Box flex={1} visibleFrom="sm" />
          <Group gap={6} wrap="nowrap">
            <LookMenu />
            <ThemeButton />
            <NotificationBell />
            <Menu position="bottom-end" width={230}>
              <Menu.Target>
                <UnstyledButton aria-label="Menú de usuario">
                  <Group gap={10} wrap="nowrap">
                    <Avatar name={me.full_name} color="action" radius="xl" size={34} />
                    <Stack gap={0} visibleFrom="md">
                      <Text size="sm" fw={600} lh={1.2}>{me.full_name}</Text>
                      <Text size="xs" c="var(--muted)" lh={1.3}>{ROLE_LABEL[me.role]}</Text>
                    </Stack>
                  </Group>
                </UnstyledButton>
              </Menu.Target>
              <Menu.Dropdown>
                <Menu.Label>{me.full_name}, {ROLE_LABEL[me.role].toLowerCase()}</Menu.Label>
                <Menu.Item component={Link} to="/mi-cuenta" leftSection={<IconSettings size={16} />}>Mi cuenta</Menu.Item>
                <Menu.Item component={Link} to="/mi-cuenta#apariencia" leftSection={<IconPalette size={16} />} hiddenFrom="sm">Apariencia</Menu.Item>
                <Menu.Item component={Link} to="/ayuda" leftSection={<IconHelp size={16} />}>Ayuda</Menu.Item>
                <Menu.Item color="red" leftSection={<IconLogout size={16} />} onClick={logout}>Cerrar sesión</Menu.Item>
              </Menu.Dropdown>
            </Menu>
          </Group>
        </Group>
      </AppShell.Header>

      <AppShell.Navbar p="sm" bg={'var(--nav)'} style={{ borderRight: '1px solid var(--nav-edge)' }}>
        <Group justify="space-between" h={40} mb="sm" px={8} className="nav-brand">
          <Group gap={10}><Plate ring={'var(--nav)'} /><Text className="display" fz={27} c="var(--nav-strong)">SquatGym</Text></Group>
          <Burger opened={opened} onClick={toggle} hiddenFrom="sm" size="sm" color="var(--nav-strong)" aria-label="Cerrar menú" />
        </Group>
        {!isMember && branches.length > 1 && (
          <SegmentedControl fullWidth mb="md" value={String(branchId)} onChange={(v) => setBranchId(Number(v))} aria-label="Sucursal donde estás"
            data={branches.map((b) => ({ value: String(b.id), label: b.name }))} className="branch-switch" />
        )}
        <AppShell.Section grow component={ScrollArea} type="never">
          {groups.map((group) => (
            <nav key={group[0].to} className="nav-group">
              {!isMember && <span className="nav-title">{GROUPS[NAV.findIndex((all) => all.includes(group[0]))]}</span>}
              {group.map(({ to, label, icon: Mark }) => (
                <Link key={to} to={to} className="nav-link" onClick={close} aria-current={current(to)}><Mark size={19} stroke={1.7} />{label}</Link>
              ))}
            </nav>
          ))}
        </AppShell.Section>
        <Group gap={8} px={12} py="xs" wrap="nowrap">
          <IconBarbell size={17} color="var(--nav-soft)" />
          <Text size="sm" c="var(--nav-soft)">{isMember ? `Socio de ${me.branch_name}` : me.branch_name ? `Cuenta de ${me.branch_name}` : 'Todas las sucursales'}</Text>
        </Group>
      </AppShell.Navbar>

      <AppShell.Main>
        {children}
        <footer className="group-foot">
          <div><Text className="display" fz={20}>Squat Gym</Text><Text size="xs">Diseño de HexaCode, UTN FRRe 2026</Text></div>
          <Link to="/ayuda">Ayuda, contacto y privacidad</Link>
        </footer>
      </AppShell.Main>

      {isMember && (
        <AppShell.Footer hiddenFrom="sm">
          <nav className="tab-bar">
            {groups.flat().filter((item) => item.short).map(({ to, short, icon: Mark }) => (
              <Link key={to} to={to} aria-current={current(to)}><Mark size={22} stroke={1.7} />{short}</Link>
            ))}
            <UnstyledButton onClick={toggle}><IconDots size={22} />Más</UnstyledButton>
          </nav>
        </AppShell.Footer>
      )}
    </AppShell>
  )
}
