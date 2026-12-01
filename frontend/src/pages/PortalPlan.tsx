import { Alert, Button, Grid, Group, Paper, SimpleGrid, Text, Title } from '@mantine/core'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { PageHeader } from '../components'
import { fdate, fperiod, money } from '../format'
import type { PortalPlan as Plan } from '../types'

const KIND = { gym: 'Sala de musculación', group: 'Clase grupal' } as Record<string, string>

/** CU "Consultar Plan Contratado" (2026 design, actor Alumno). */
export default function PortalPlan() {
  const plan = useQuery({ queryKey: ['portal-plan'], queryFn: () => api.get<Plan>('/portal/plan') })
  const p = plan.data
  if (!p) return null
  const today = dayjs().format('YYYY-MM-DD')
  const certOk = !!p.medical_certificate_until && p.medical_certificate_until >= today
  const healthOk = !!p.health_declaration_until && p.health_declaration_until >= today

  return (
    <>
      <PageHeader title="Mi plan" description={`${p.member_name}, socio desde el ${fdate(p.joined_on)}`} />
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 6 }}>
          <Paper withBorder p="lg">
            <Text size="sm" c="dimmed">{KIND[p.activity.kind] ?? p.activity.kind}</Text>
            <Title order={2}>{p.activity.name}</Title>
            {p.activity.description && <Text mt={4}>{p.activity.description}</Text>}
            <Text className="display num" fz={40} mt="md">{money(p.activity.monthly_fee)} <Text span fz="md" c="dimmed">por mes</Text></Text>
            <SimpleGrid cols={2} mt="md" spacing="xs" style={{ gridTemplateColumns: '170px 1fr' }}>
              <Text c="dimmed" size="sm">Sucursal</Text><Text>{p.branch.name}, {p.branch.address}</Text>
              <Text c="dimmed" size="sm">Clases esta semana</Text>
              <Text>{p.activity.kind === 'group' ? p.classes_per_week : 'Sala libre en el horario del gimnasio'}</Text>
              <Text c="dimmed" size="sm">Último mes pagado</Text><Text>{p.paid_until ? fperiod(p.paid_until) : 'Sin pagos'}</Text>
              <Text c="dimmed" size="sm">Próximo vencimiento</Text><Text>{fdate(p.next_due)}</Text>
            </SimpleGrid>
            {p.activity.kind === 'group' && <Button component={Link} to="/cronograma" variant="light" mt="lg">Ver el cronograma</Button>}
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 6 }}>
          <Paper withBorder p="lg">
            <Title order={3} mb="sm">Requisitos para entrenar</Title>
            <Group justify="space-between">
              <Text>Certificado médico</Text>
              <Text c={certOk ? 'green.8' : 'red.8'} fw={600}>{p.medical_certificate_until ? `vence el ${fdate(p.medical_certificate_until)}` : 'no presentado'}</Text>
            </Group>
            <Group justify="space-between" mt="xs">
              <Text>Declaración jurada de salud</Text>
              <Text c={healthOk ? 'green.8' : 'red.8'} fw={600}>{p.health_declaration_until ? `vigente hasta el ${fdate(p.health_declaration_until)}` : 'sin completar'}</Text>
            </Group>
            {!certOk && <Alert color="red" mt="md">Sin certificado médico vigente no podés ingresar. Presentalo en recepción.</Alert>}
            {!healthOk && (
              <Alert color="yellow" mt="md">
                Completá la declaración jurada de salud. <Button component={Link} to="/salud" size="compact-sm" variant="subtle">Completarla</Button>
              </Alert>
            )}
          </Paper>
        </Grid.Col>
      </Grid>
    </>
  )
}
