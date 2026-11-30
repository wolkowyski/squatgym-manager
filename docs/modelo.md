# Modelo del sistema (2026)

La ERS de 2025 ([`tpi-2025/`](tpi-2025)) define **qué** tiene que hacer el sistema. Este documento muestra **cómo** se modeló para implementarlo. Los diagramas se hicieron en 2026, a partir de la ERS, y no forman parte de la entrega del TPI.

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
    end

    S --- UC1 & UC2 & UC3 & UC7 & UC10
    A --- UC2 & UC8
    P --- UC5
    M --- UC8
    E --- UC1 & UC3 & UC4 & UC6 & UC7 & UC8 & UC9 & UC11
    G --- UC9 & UC11 & UC4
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

Las 23 tablas están en [`backend/app/models.py`](../backend/app/models.py); cada clase indica el requisito de información (RI) que cubre.

## Actividad: control de ingreso (RSW 2.1.2 y 2.1.3)

```mermaid
flowchart TD
    A[El asesor o la secretaria ingresa el DNI] --> B{¿Existe el socio?}
    B -- No --> X[404: no hay socio con ese DNI]
    B -- Sí --> C{¿Está activo?}
    C -- No --> K[Bloqueo: dado de baja]
    C -- Sí --> D{¿Certificado médico vigente?}
    D -- No --> K2[Bloqueo: certificado vencido o faltante]
    D -- Sí --> E{¿Hay cuotas vencidas?}
    E -- Sí --> K3[Bloqueo: meses adeudados y deuda]
    E -- No --> OK[Ingreso permitido]
    OK --> W[Avisos: certificado o cuota por vencer, datos incompletos]
    K & K2 & K3 & OK --> R[(Se registra el intento: CHECK_IN con allowed y motivos)]
```

## Reglas de cuota

Están implementadas en [`backend/app/services/fees.py`](../backend/app/services/fees.py) y probadas en [`tests/test_fees.py`](../backend/tests/test_fees.py):

- Cada socio paga un período (mes) por vez. La cuota del mes M vence el día `FEE_DUE_DAY` de ese mes (por defecto, el 10).
- Se adeuda cada mes desde el último alta. Una reinscripción después de una baja empieza un período nuevo, así que no se cobran los meses en que estuvo de baja.
- El primer mes vence el día del alta, si ese día es posterior al día de vencimiento habitual.
- Un mes está **vencido** cuando pasó su vencimiento y no tiene un pago válido. Cualquier mes vencido bloquea el ingreso.
- Un pago anulado no cuenta. Para corregirlo, se anula y se registra de nuevo, así queda el historial (RSW 3.1.4).
- La base de datos garantiza un solo pago válido por socio y período, con un índice único parcial (`WHERE NOT voided`). Esto también evita el doble envío del mismo pago.

## Concurrencia (RNF 1.4)

- **Ventas y transferencias:** bloquean las filas de stock con `SELECT … FOR UPDATE`, siempre en el mismo orden (por producto o por sucursal) para que no haya *deadlocks*. Dos ventas simultáneas de la última unidad terminan en una venta y un `409`.
- **Inscripción a clases:** bloquea la fila de la clase, así dos inscripciones simultáneas no ocupan el mismo último lugar.
- [`tests/test_concurrency.py`](../backend/tests/test_concurrency.py) lo prueba con hilos reales contra PostgreSQL.
