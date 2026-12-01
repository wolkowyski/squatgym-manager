import { Badge, Grid, Paper, SimpleGrid, Table, Text, Title } from '@mantine/core'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api'
import { Empty, PageHeader } from '../components'
import { fdate, fdatetime, ftime } from '../format'
import type { PortalAttendance as Attendance } from '../types'

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <Paper withBorder p="md">
      <Text size="sm" c="dimmed">{label}</Text>
      <Text className="display num" fz={36}>{value}</Text>
    </Paper>
  )
}

/** CU "Consultar Historial de Asistencia" (2026 design, actor Alumno): the last 90 days. */
export default function PortalAttendance() {
  const data = useQuery({ queryKey: ['portal-attendance'], queryFn: () => api.get<Attendance>('/portal/attendance') })
  const a = data.data
  if (!a) return null
  return (
    <>
      <PageHeader title="Mi asistencia" description="Tus ingresos al gimnasio y tus clases de los últimos 90 días." />
      <SimpleGrid cols={{ base: 1, sm: 3 }} mb="lg">
        <Stat label="Ingresos este mes" value={a.visits_this_month} />
        <Stat label="Clases a las que fuiste" value={a.classes_attended} />
        <Stat label="Clases a las que faltaste" value={a.classes_missed} />
      </SimpleGrid>
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 6 }}>
          <Paper withBorder>
            <Title order={3} p="lg" pb="xs">Clases</Title>
            <Table>
              <Table.Tbody>
                {a.classes.map((c) => (
                  <Table.Tr key={`${c.day}-${c.start_time}`}>
                    <Table.Td className="num">{fdate(c.day)} {ftime(c.start_time)}</Table.Td>
                    <Table.Td>{c.activity}</Table.Td>
                    <Table.Td ta="right">
                      {c.attended === null ? <Badge color="gray" variant="light">Sin tomar</Badge>
                        : c.attended ? <Badge color="green" variant="light">Presente</Badge> : <Badge color="red" variant="light">Ausente</Badge>}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
            {a.classes.length === 0 && <Empty>No estás inscripto en clases.</Empty>}
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 6 }}>
          <Paper withBorder>
            <Title order={3} p="lg" pb="xs">Ingresos</Title>
            <Table>
              <Table.Tbody>
                {a.visits.map((v) => (
                  <Table.Tr key={v.at}>
                    <Table.Td className="num">{fdatetime(v.at)}</Table.Td>
                    <Table.Td>{v.branch}{v.class_name ? `, ${v.class_name}` : ''}</Table.Td>
                    <Table.Td ta="right">
                      {v.allowed ? <Badge color="green" variant="light">Ingresó</Badge>
                        : <Badge color="red" variant="light" title={v.reasons.join('. ')}>No pudo ingresar</Badge>}
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
            {a.visits.length === 0 && <Empty>Todavía no hay ingresos registrados.</Empty>}
          </Paper>
        </Grid.Col>
      </Grid>
    </>
  )
}
