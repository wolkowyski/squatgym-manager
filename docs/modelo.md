# Modelo del sistema (2026)

La ERS de 2025 ([`tpi-2025/`](tpi-2025)) define **qué** tiene que hacer el sistema. Este documento muestra **cómo** se modeló para implementarlo. Los diagramas se hicieron en 2026, a partir de la ERS, y no forman parte de la entrega del TPI. El portal del socio sigue además el diseño del TPI 2 de Diseño de Sistemas (2026), que se detalla en [`diseno-2026/`](diseno-2026).

## Casos de uso por actor

Los casos de uso se agrupan por actor, según la sección *Características de los usuarios* y los requerimientos de usuario (RU) de la ERS.

```mermaid
flowchart LR
    G([Gerencia])
    E([Encargado])
    S([Secretaria])
    A([Asesor de turno])
    P([Profesor])
    M([Mantenimiento])
    So([Socio])

    subgraph Sistema[SquatGym Manager]
        UC1[Registrar y consultar socios · RU1]
        UC2[Controlar el ingreso · RU2/RU15]
        UC3[Registrar pagos y emitir comprobantes · RU3]
        UC4[Planificar, cancelar y reasignar clases · RU4]
        UC5[Tomar asistencia de sus clases · RU14]
        UC6[Gestionar personal, turnos y jornadas · RU5]
        UC7[Vender y transferir stock · RU6]
        UC8[Registrar incidencias y mantenimiento · RU7/RU15]
        UC9[Ver informes y panel consolidado · RU8/RU13]
        UC10[Enviar mensajes y avisos · RU9]
        UC11[Gestionar usuarios, roles y tareas · RU10]
        UC12[Recibir alertas · RU11]
        UC13[Estado de cuenta, pago en línea, plan, cronograma, asistencia y declaración de salud · diseño 2026]
        UC14[Novedades, pedidos de reposición y control de jornadas · diseño 2026]
        UC15[Planificar sus clases · prototipo 2026]
        UC16[Crear cupones y aplicarlos en la venta · TPI 1 2026]
        UC17[Contar el stock y ver las ventas por turno · TPI 1 2026]
    end

    S --- UC1 & UC2 & UC3 & UC7 & UC10
    A --- UC2 & UC8
    P --- UC5
    M --- UC8
    E --- UC1 & UC3 & UC4 & UC6 & UC7 & UC8 & UC9 & UC11
    G --- UC9 & UC11 & UC4
    So --- UC13
    E --- UC14 & UC16 & UC17
    P --- UC15
    S --- UC16 & UC17
    UC12 -.- G & E & S & A & P & M
```

Los permisos exactos de cada rol están en [`backend/app/permissions.py`](../backend/app/permissions.py).

## Modelo de datos

```mermaid
erDiagram
    BRANCH ||--o{ MEMBER : "pertenece"
    BRANCH ||--o{ EMPLOYEE : "trabaja en"
    BRANCH ||--o{ MACHINE : "tiene"
    BRANCH ||--o{ STOCK : "guarda"
    ACTIVITY ||--o{ MEMBER : "actividad principal"
    ACTIVITY ||--o{ CLASS_SESSION : "se dicta en"
    MEMBER ||--o{ MEMBER_STATUS_CHANGE : "altas y bajas"
    MEMBER ||--o{ MEMBER_DOCUMENT : "adjunta"
    MEMBER ||--o{ PAYMENT : "paga"
    MEMBER ||--o{ CHECK_IN : "intenta ingresar"
    MEMBER ||--o{ ENROLLMENT : "se inscribe"
    CLASS_SESSION ||--o{ ENROLLMENT : "inscriptos"
    EMPLOYEE ||--o{ CLASS_SESSION : "dicta"
    EMPLOYEE ||--o{ SHIFT : "turnos"
    EMPLOYEE ||--o{ WORK_DAY : "jornadas"
    EMPLOYEE |o--o| USER : "cuenta"
    MEMBER |o--o| USER : "cuenta del portal"
    MEMBER ||--o{ HEALTH_DECLARATION : "declara"
    BRANCH ||--o{ RESTOCK_ORDER : "pide"
    RESTOCK_ORDER ||--|{ RESTOCK_ITEM : "productos"
    BRANCH ||--o{ LOGBOOK_ENTRY : "novedades"
    COUPON ||--o{ STOCK_MOVEMENT : "descuento en la venta"
    EMPLOYEE ||--o{ CLASS_PLAN : "planifica"
    CLASS_PLAN ||--|{ CLASS_PLAN_ITEM : "ejercicios en orden"
    EXERCISE ||--o{ CLASS_PLAN_ITEM : "se usa en"
    CLASS_PLAN |o--o{ CLASS_SESSION : "se asigna a"
    USER ||--o{ TASK : "asignada a"
    PRODUCT ||--o{ STOCK : "por sucursal"
    PRODUCT ||--o{ STOCK_MOVEMENT : "movimientos"
    MACHINE ||--o{ INCIDENT : "incidencias"
    MACHINE ||--o{ MAINTENANCE : "service"
    USER ||--o{ AUDIT_LOG : "acciones"
    USER ||--o{ NOTIFICATION : "recibe"

    MEMBER {
        string dni UK
        date joined_on
        enum status
        date medical_certificate_until
    }
    PAYMENT {
        date period "un pago por mes (índice único parcial)"
        decimal amount
        bool voided
        string transaction_id "pago en línea"
        string card_last4 "solo los últimos 4 dígitos"
    }
    CHECK_IN {
        datetime at
        bool allowed
        json reasons
    }
    CLASS_SESSION {
        date day
        time start_time
        int capacity
        enum status
    }
    STOCK {
        int quantity
        date expires_on
    }
```

Las 32 tablas están en [`backend/app/models.py`](../backend/app/models.py); cada clase indica el requisito de información (RI) de la ERS o la parte del diseño 2026 que cubre.

## Actividad: control de ingreso (RSW 2.1.2 y 2.1.3)

```mermaid
flowchart TD
    A[El asesor o la secretaria ingresa el DNI] --> B{¿Existe el socio?}
    B -- No --> X[404: no hay socio con ese DNI]
    B -- Sí --> C{¿Está activo?}
    C -- No --> K[Bloqueo: dado de baja]
    C -- Sí --> D{¿Certificado médico vigente?}
    D -- No --> K2[Bloqueo: certificado vencido o faltante]
    D -- Sí --> E{¿Estado de la cuenta? · patrón State}
    E -- Al día --> OK[Ingreso permitido]
    E -- Moroso --> F{¿Superó el plazo de tolerancia?}
    F -- Sí --> K3[Bloqueo: meses adeudados y deuda]
    F -- No --> OK2[Ingreso permitido, con aviso de la fecha límite]
    OK --> W[Avisos: certificado o cuota por vencer, datos incompletos, declaración de salud faltante o vencida]
    K & K2 & K3 & OK & OK2 --> R[(Se registra el intento: CHECK_IN con allowed y motivos)]
```

## Reglas de cuota

Están implementadas en [`backend/app/services/fees.py`](../backend/app/services/fees.py) y probadas en [`tests/test_fees.py`](../backend/tests/test_fees.py):

- Cada socio paga un período (mes) por vez. La cuota del mes M vence el día `FEE_DUE_DAY` de ese mes (por defecto, el 10).
- Se adeuda cada mes desde el último alta. Una reinscripción después de una baja empieza un período nuevo, así que no se cobran los meses en que estuvo de baja.
- El primer mes vence el día del alta, si ese día es posterior al día de vencimiento habitual.
- Un mes está **vencido** cuando pasó su vencimiento y no tiene un pago válido. Con un mes vencido, la cuenta pasa a *Moroso* (patrón State, [`services/account.py`](../backend/app/services/account.py)). El ingreso se bloquea cuando la mora supera `DEBT_GRACE_DAYS`. Ese plazo vale 0 por defecto, así que cualquier mes vencido bloquea el ingreso, como pide la ERS.
- Un mes vencido se cobra con el recargo de `LATE_FEE_PERCENT`, que vale 0 si no se configura. La deuda, el pago en recepción y el del portal usan el mismo importe; los pagos ya hechos no cambian.
- Un pago anulado no cuenta. Para corregirlo, se anula y se registra de nuevo, así queda el historial (RSW 3.1.4).
- El día es el de Argentina aunque el servidor corra en otra zona horaria: la conexión a la base usa `TIMEZONE`, y un pago de las 22 h del último día del mes cuenta en ese mes.
- La base de datos garantiza un solo pago válido por socio y período, con un índice único parcial (`WHERE NOT voided`). Esto también evita el doble envío del mismo pago.

## Concurrencia (RNF 1.4)

- **Ventas y transferencias:** bloquean las filas de stock con `SELECT … FOR UPDATE`, siempre en el mismo orden (por producto o por sucursal) para que no haya *deadlocks*. Dos ventas simultáneas de la última unidad terminan en una venta y un `409`.
- **Inscripción a clases:** bloquea la fila de la clase, así dos inscripciones simultáneas no ocupan el mismo último lugar.
- **Programación de clases:** dos personas que programan en el mismo día esperan una a la otra (`pg_advisory_xact_lock`), así no ocupan el mismo salón ni al mismo profesor a la misma hora.
- **Altas repetidas:** si dos pedidos cargan a la vez el mismo DNI, el índice único deja entrar a uno y el otro recibe un `409`.
- **Pagos:** el pago en recepción y el pago en línea bloquean la fila del socio. Si el socio envía dos veces el pago en línea de la misma deuda, el segundo pedido espera, encuentra la deuda saldada y no se cobra dos veces.
- [`tests/test_concurrency.py`](../backend/tests/test_concurrency.py) lo prueba con hilos reales contra PostgreSQL.
