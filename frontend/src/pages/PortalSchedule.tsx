import { ActionIcon, Badge, Group, Paper, Stack, Text } from '@mantine/core'
import { IconChevronLeft, IconChevronRight } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { useState } from 'react'
import { api } from '../api'
import { Empty, PageHeader } from '../components'
import { fdate, ftime, isoDay, WEEKDAYS } from '../format'
import type { PortalClass } from '../types'

/** CU "Consultar Cronograma de Clases" (2026 design, actor Alumno): the classes of the
 * member's activity in their branch, week by week. */
export default function PortalSchedule() {
  const [monday, setMonday] = useState(() => dayjs().startOf('day').subtract((dayjs().day() + 6) % 7, 'day'))
  const classes = useQuery({
    queryKey: ['portal-classes', isoDay(monday)],
    queryFn: () => api.get<PortalClass[]>('/portal/classes', { week_of: isoDay(monday) }),
  })
  const today = isoDay(dayjs())

  return (
    <>
      <PageHeader title="Cronograma de clases" description="Las clases de tu actividad en tu sucursal." />
      <Group mb="md">
        <ActionIcon variant="default" aria-label="Semana anterior" onClick={() => setMonday(monday.subtract(7, 'day'))}><IconChevronLeft size={18} /></ActionIcon>
        <Text fw={600}>Semana del {fdate(isoDay(monday))} al {fdate(isoDay(monday.add(6, 'day')))}</Text>
        <ActionIcon variant="default" aria-label="Semana siguiente" onClick={() => setMonday(monday.add(7, 'day'))}><IconChevronRight size={18} /></ActionIcon>
      </Group>
      <Stack gap="sm" maw={720}>
        {(classes.data ?? []).map((c) => {
          const cancelled = c.status === 'cancelled'
          return (
            <Paper key={c.id} withBorder p="md" style={{ opacity: c.day < today && !cancelled ? 0.7 : 1, borderLeft: c.i_am_enrolled ? '5px solid #2E8B57' : undefined }}>
              <Group justify="space-between" wrap="nowrap" align="flex-start">
                <div>
                  <Text fw={700}>{WEEKDAYS[(dayjs(c.day).day() + 6) % 7]} {fdate(c.day)}, {ftime(c.start_time)} a {ftime(c.end_time)}</Text>
                  <Text size="sm" c="dimmed">{c.activity} en {c.room}{c.teacher_name ? `, con ${c.teacher_name}` : ''}</Text>
                  {c.plan_name && !cancelled && <Text size="sm" mt={2}>Planificación: {c.plan_name}</Text>}
                  {cancelled && <Text size="sm" c="red.8" mt={4}>Cancelada{c.cancel_reason ? `: ${c.cancel_reason}` : ''}</Text>}
                </div>
                <Stack gap={4} align="flex-end">
                  {c.i_am_enrolled && <Badge color="green" variant="light">Inscripto</Badge>}
                  {!cancelled && <Text size="xs" c="dimmed" className="num">{c.enrolled}/{c.capacity} lugares ocupados</Text>}
                </Stack>
              </Group>
            </Paper>
          )
        })}
      </Stack>
      {classes.data?.length === 0 && <Empty>No hay clases de tu actividad esta semana. Si tu plan es de sala, podés venir en el horario del gimnasio.</Empty>}
    </>
  )
}
