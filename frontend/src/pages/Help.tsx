import { Accordion, Anchor, Grid, Paper, Stack, Text, TextInput, Title } from '@mantine/core'
import { IconSearch } from '@tabler/icons-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Empty, PageHeader } from '../components'
import { useSession } from '../session'

/** Who sees each question: whoever has the permission, or everybody. */
interface Question { q: string; a: string; to: string; go: string; permission?: string }

const STAFF: Question[] = [
  { q: '¿Cómo sé si un socio puede entrar?', a: 'Escribí su DNI, o pasá su carnet por el lector. La pantalla se pone verde o roja y dice el motivo: cuota vencida, certificado médico vencido o socio dado de baja.', to: '/ingreso', go: 'Control de ingreso', permission: 'checkins.write' },
  { q: '¿Cómo registro un socio nuevo?', a: 'En Socios, con el botón «Nuevo socio». Hacen falta nombre, apellido, DNI, actividad y sucursal. El certificado médico se puede cargar después, pero sin él no puede entrar.', to: '/socios', go: 'Socios', permission: 'members.write' },
  { q: '¿Cómo doy de baja a un socio?', a: 'En su ficha, con «Dar de baja». Deja de generar cuotas y no se borra nada: queda su historial y se lo puede volver a dar de alta.', to: '/socios?estado=bajas', go: 'Socios de baja', permission: 'members.write' },
  { q: '¿Cómo cobro una cuota?', a: 'En Pagos y cuotas, en la ficha del socio o en la misma pantalla de ingreso. Se propone el mes más viejo que debe, y al guardar se abre el comprobante.', to: '/pagos', go: 'Pagos y cuotas', permission: 'payments.write' },
  { q: 'Cargué mal un pago. ¿Cómo lo corrijo?', a: 'Los pagos no se borran: se anulan con un motivo y se carga el correcto. Lo puede hacer un encargado o la gerencia.', to: '/pagos', go: 'Pagos y cuotas', permission: 'payments.read' },
  { q: '¿Quiénes dejaron de venir?', a: 'En Socios, con el filtro «No vienen»: son los activos que no entran hace más de 30 días.', to: '/socios?estado=ausentes', go: 'Socios que no vienen', permission: 'members.read' },
  { q: 'Falta un profesor. ¿Qué hago con la clase?', a: 'Entrá a la clase y elegí otro profesor: la lista dice quiénes ya dan clase a esa hora. Si no hay nadie, cancelala con un motivo. En los dos casos se avisa a los inscriptos.', to: '/clases', go: 'Clases', permission: 'classes.write' },
  { q: '¿Cómo cambio el precio de una actividad?', a: 'En Clases, con «Actividades y precios». El precio nuevo vale desde ese momento. Los pagos ya registrados no cambian.', to: '/clases', go: 'Clases', permission: 'classes.write' },
  { q: '¿Cómo tomo asistencia?', a: 'Entrá a tu clase el mismo día, o después, y marcá a los que vinieron.', to: '/clases', go: 'Clases', permission: 'classes.attendance' },
  { q: 'Conté el kiosco y no coincide. ¿Cómo lo arreglo?', a: 'En Kiosco y stock, solapa Stock, con «Contar»: escribí cuántas unidades hay de verdad. El stock se corrige y la diferencia les llega a los encargados.', to: '/stock', go: 'Kiosco y stock', permission: 'stock.write' },
  { q: '¿Cuánto se vendió en mi turno?', a: 'En Kiosco y stock, solapa Ventas. Elegí el día y el turno: muestra el total por medio de pago para cerrar la caja.', to: '/stock', go: 'Kiosco y stock', permission: 'stock.sell' },
  { q: 'Se rompió una máquina. ¿Dónde lo anoto?', a: 'En Máquinas, elegí el equipo y reportá la incidencia. A mantenimiento le llega el aviso.', to: '/maquinas', go: 'Máquinas', permission: 'incidents.write' },
  { q: '¿Cómo saco un informe para el estudio contable?', a: 'En Informes, elegí cuál, las fechas y la sucursal. Se descarga en PDF o en CSV, que se abre con Excel.', to: '/informes', go: 'Informes', permission: 'reports.read' },
  { q: 'Alguien se olvidó la contraseña', a: 'En Usuarios, con «Blanquear contraseña», se crea una temporal que la persona cambia al entrar.', to: '/usuarios', go: 'Usuarios', permission: 'users.manage' },
  { q: '¿Cómo busco más rápido?', a: 'Con Ctrl+K desde cualquier pantalla: encuentra socios por nombre o DNI y también las pantallas.', to: '/', go: 'Inicio' },
]

const MEMBER: Question[] = [
  { q: '¿Cómo entro al gimnasio?', a: 'Mostrá en recepción el código de barras de tu carnet, o decí tu DNI.', to: '/', go: 'Mi carnet' },
  { q: 'Dice que no puedo ingresar. ¿Por qué?', a: 'Tu carnet muestra el motivo. Lo más común es una cuota vencida, que podés pagar desde acá, o el certificado médico, que se lleva a recepción.', to: '/', go: 'Mi estado de cuenta' },
  { q: '¿Cuándo vence la cuota?', a: 'La fecha está en tu estado de cuenta. Si pasa y no la pagaste, no podés ingresar hasta ponerte al día.', to: '/pagar', go: 'Realizar pago' },
  { q: '¿Cómo me anoto en una clase?', a: 'En el cronograma, con «Anotarme». Si no podés ir, dejá tu lugar para que lo use otra persona.', to: '/cronograma', go: 'Cronograma' },
  { q: '¿Para qué es la declaración de salud?', a: 'Para que el profesor sepa qué ejercicios no te convienen. La completás vos y la ve solo el personal que te atiende.', to: '/salud', go: 'Declaración de salud' },
  { q: '¿Puedo cambiar de actividad o de sucursal?', a: 'Sí, pedilo en recepción. Tu historial y tus pagos se conservan.', to: '/plan', go: 'Mi plan' },
]

/** "Ayuda", "Contacto" and "Privacidad" of the prototype, in one page and with the questions of each role. */
export default function Help() {
  const { me, can, branches } = useSession()
  const [text, setText] = useState('')
  const words = text.toLowerCase().split(/\s+/).filter(Boolean)
  const questions = (me.role === 'member' ? MEMBER : STAFF)
    .filter((x) => (!x.permission || can(x.permission)) && words.every((w) => `${x.q} ${x.a}`.toLowerCase().includes(w)))
  return (
    <>
      <PageHeader title="Ayuda" description="Las preguntas de todos los días, según lo que hace cada uno." />
      <Grid gap="lg">
        <Grid.Col span={{ base: 12, md: 8 }}>
          <TextInput placeholder="Buscar una pregunta" aria-label="Buscar una pregunta" leftSection={<IconSearch size={16} />} mb="md"
            value={text} onChange={(e) => setText(e.currentTarget.value)} />
          <Paper>
            <Accordion>
              {questions.map((x) => (
                <Accordion.Item key={x.q} value={x.q}>
                  <Accordion.Control><Text fw={600}>{x.q}</Text></Accordion.Control>
                  <Accordion.Panel>
                    <Text maw={620}>{x.a}</Text>
                    <Anchor component={Link} to={x.to} underline="always" mt="xs" display="inline-block">Ir a {x.go}</Anchor>
                  </Accordion.Panel>
                </Accordion.Item>
              ))}
            </Accordion>
            {questions.length === 0 && <Empty>No hay preguntas con esas palabras. Probá con otra, o consultá en tu sucursal.</Empty>}
          </Paper>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 4 }}>
          <Stack gap="lg">
            <Paper p="lg">
              <Title order={3} mb="sm">Contacto</Title>
              <Stack gap="sm">
                {branches.map((b) => (
                  <div key={b.id}>
                    <Text fw={600}>{b.name}</Text>
                    <Text size="sm" c="var(--muted)">{b.address}</Text>
                    {b.phone && <Text size="sm" c="var(--muted)" className="num">{b.phone}</Text>}
                  </div>
                ))}
                <Text size="sm">De 7 a 23. Los feriados está cerrado.</Text>
              </Stack>
            </Paper>
            <Paper p="lg">
              <Title order={3} mb="sm">Privacidad</Title>
              <Stack gap="xs">
                <Text size="sm">El sistema guarda los datos personales, los pagos, los ingresos y lo que el socio declara sobre su salud. Cada persona del equipo ve solo lo que necesita para su trabajo, y queda registrado quién buscó o cambió cada dato.</Text>
                <Text size="sm">De la tarjeta se guardan solo los últimos cuatro números.</Text>
                <Text size="sm">Los socios pueden pedir en recepción ver, corregir o borrar sus datos, como dice la Ley 25.326.</Text>
              </Stack>
            </Paper>
          </Stack>
        </Grid.Col>
      </Grid>
    </>
  )
}
