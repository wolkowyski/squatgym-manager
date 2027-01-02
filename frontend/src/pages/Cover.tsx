import { Box, Button, Container, Group, Image, Paper, SimpleGrid, Skeleton, Stack, Text, ThemeIcon, Title } from '@mantine/core'
import { IconBarbell, IconCalendarEvent, IconClock, IconCreditCard, IconHeartbeat, IconLogin2, IconMapPin, IconPhone, type Icon } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api'
import { dayList, money } from '../format'
import { activityPicture } from '../Picture'
import Plate from '../Plate'
import type { Gym } from '../types'

const PORTAL: [Icon, string, string][] = [
  [IconCreditCard, 'Pagá la cuota', 'Con tarjeta, y el comprobante queda en tu cuenta.'],
  [IconCalendarEvent, 'Anotate en una clase', 'Mirá la semana de tu sucursal y guardá tu lugar.'],
  [IconHeartbeat, 'Declaración de salud', 'Se completa desde el teléfono, una vez por año.'],
]

/** The cover of the prototype of HexaCode, with what the gym has today instead of sample numbers. */
export default function Cover({ onEnter }: { onEnter: () => void }) {
  const { data: gym } = useQuery({ queryKey: ['gym'], queryFn: () => api.get<Gym>('/gym') })
  const figures = gym && [[gym.branches.length, 'sucursales'], [gym.activities.length, 'actividades'], [gym.weekly_classes, 'clases por semana']] as const
  return (
    <div className="cover">
      <header className="cover-bar">
        <Group gap={10}><Plate size={30} ring="var(--nav)" /><Text className="display" fz={28} c="var(--nav-strong)">SquatGym</Text></Group>
        <Button onClick={onEnter} leftSection={<IconLogin2 size={18} />}>Ingresar</Button>
      </header>
      <main>
        <section className="cover-hero">
          <Container size="xl" w="100%">
            <Text span className="cover-tag">Musculación y clases en Resistencia</Text>
            <Title order={1} className="cover-title">Potenciá tu <span>rendimiento</span></Title>
            <Text fz="lg" maw={420} mb="lg">Sala de musculación con asesor de turno y clases con cupo, en dos sucursales.</Text>
            <Button size="md" variant="default" onClick={() => document.getElementById('actividades')?.scrollIntoView({ behavior: 'smooth' })}>Ver las actividades</Button>
            <dl className="cover-figures">
              {(figures ?? [['', ''], ['', ' '], ['', '  ']]).map(([n, what]) => <div key={what}><dt>{what}</dt><dd className="display num">{n === '' ? <Skeleton h={28} w={40} /> : n}</dd></div>)}
            </dl>
          </Container>
        </section>

        <Container size="xl" py={{ base: 'xl', md: 48 }}>
          <Title order={2} id="actividades" mb="md">Actividades</Title>
          <SimpleGrid cols={{ base: 1, xs: 2, lg: 4 }} spacing="lg" mb={48}>
            {(gym?.activities ?? []).map((a) => (
              <Paper key={a.id} className="lift" style={{ overflow: 'hidden' }}>
                <Image src={activityPicture(a.name, a.picture_id)} alt="" h={150} fit="cover" />
                <Stack p="md" gap={6}>
                  <Title order={3}>{a.name}</Title>
                  {a.description && <Text size="sm" c="var(--muted)">{a.description}</Text>}
                  <Group gap={6} wrap="nowrap" mt={4}><IconCalendarEvent size={17} color="var(--accent)" /><Text size="sm">{a.kind === 'gym' ? 'Todos los días, de 7 a 23' : a.days.length ? dayList(a.days) : 'Esta semana no hay clases'}</Text></Group>
                  <Text className="num"><Text span fw={700} fz="lg">{money(a.monthly_fee)}</Text> <Text span size="sm" c="var(--muted)">por mes</Text></Text>
                </Stack>
              </Paper>
            ))}
          </SimpleGrid>

          <SimpleGrid cols={{ base: 1, md: 2 }} spacing="lg">
            <Paper p="lg">
              <Title order={3} mb="md">Dónde y cuándo</Title>
              <Stack gap="md">
                {(gym?.branches ?? []).map((b) => (
                  <div key={b.id}>
                    <Text fw={700}>{b.name}</Text>
                    <Group gap={6}><IconMapPin size={17} color="var(--accent)" /><Text size="sm">{b.address}</Text></Group>
                    {b.phone && <Group gap={6}><IconPhone size={17} color="var(--accent)" /><Text size="sm" className="num">{b.phone}</Text></Group>}
                  </div>
                ))}
                <Group gap={6}><IconClock size={17} color="var(--accent)" /><Text size="sm">De 7 a 23. Los feriados está cerrado.</Text></Group>
              </Stack>
            </Paper>
            <Paper p="lg">
              <Title order={3} mb="md">Si ya sos socio</Title>
              <Stack gap="md">
                {PORTAL.map(([Mark, what, how]) => (
                  <Group key={what} wrap="nowrap" align="flex-start">
                    <ThemeIcon size={42} radius="xl" variant="light" color="action"><Mark size={22} stroke={1.7} color="var(--accent)" /></ThemeIcon>
                    <div><Text fw={700}>{what}</Text><Text size="sm" c="var(--muted)">{how}</Text></div>
                  </Group>
                ))}
              </Stack>
            </Paper>
          </SimpleGrid>
        </Container>
      </main>
      <Box component="footer" className="cover-foot">
        <Group gap={8}><IconBarbell size={18} /><Text size="sm">SquatGym, un gimnasio de ejemplo. Escenario y datos ficticios.</Text></Group>
        <Text size="sm">La portada es la del prototipo de HexaCode, Diseño de Sistemas, UTN FRRe 2026.</Text>
      </Box>
    </div>
  )
}
