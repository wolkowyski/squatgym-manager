# SquatGym Manager

[![CI](https://github.com/wolkowyski/squatgym-manager/actions/workflows/ci.yml/badge.svg)](https://github.com/wolkowyski/squatgym-manager/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Sistema de gestión para un gimnasio con dos sucursales: socios, cuotas, control de ingreso, clases, kiosco, máquinas, personal e informes.

Es la **implementación de la Especificación de Requisitos (IEEE 830)** que hicimos en el TPI de **Análisis de Sistemas de Información** (UTN FRRe, 2025). En la materia el trabajo terminaba en el análisis. Acá está el sistema funcionando, con una [matriz de trazabilidad](docs/trazabilidad.md) que conecta cada requisito de la ERS con el código que lo implementa y la prueba que lo verifica.

> SquatGym es un **escenario ficticio** que planteó la cátedra para el TPI. Los nombres, socios y datos de la demo son inventados.

![Pantalla de ingreso: un socio con la cuota vencida queda bloqueado](docs/capturas/ingreso-bloqueado.png)

---

## De la ERS al código

| Etapa | Cuándo | Dónde |
|---|---|---|
| Relevamiento (entrevistas), factibilidad y ERS | 2025, TPI N.º 1 de Análisis de Sistemas, Grupo 7 (K2.1) | [`docs/tpi-2025/`](docs/tpi-2025) |
| Casos de uso, modelo de datos y reglas de negocio | 2026 | [`docs/modelo.md`](docs/modelo.md) |
| Implementación, pruebas y deploy | 2026 | este repositorio |
| Requisito → código → prueba | 2026 | [`docs/trazabilidad.md`](docs/trazabilidad.md) |
| Informes con layout y Warnier, diagramas de navegación y prototipo | 2026, TPI 1 de Diseño de Sistemas, HexaCode (K3.1) | [`docs/diseno-2026/tpi-1/`](docs/diseno-2026/tpi-1) |
| Casos de uso del Encargado y del Alumno, Realizar Pago, arquitectura y patrón State | 2026, TPI 2 de Diseño de Sistemas, HexaCode (K3.1) | [`docs/diseno-2026/`](docs/diseno-2026) |

**ERS (2025):** Grupo 7 de Análisis de Sistemas de Información (K2.1), del que formé parte.
**Diseño (2026):** grupo HexaCode de Diseño de Sistemas de Información (K3.1), del que formé parte.
**Implementación (2026):** Braian Leonel Wolkowyski.

De las 83 filas de la matriz (requisitos de software y no funcionales), **74 están implementadas, 7 en parte y 2 quedaron fuera de alcance**. El detalle está en [Límites](#límites).

## Qué hace

| Rol | Qué ve y qué hace |
|---|---|
| **Gerencia** | Panel que compara las dos sucursales (socios, morosidad, cobros, ventas, ingresos, ocupación de clases, máquinas). Además: informes, usuarios y auditoría |
| **Encargado/a** | Clases (programar, cancelar, reasignar profesor), personal, turnos y jornadas (las confirma o corrige), tareas con supervisión, anulación de pagos, novedades de la sucursal, pedidos de reposición y cupones. Ve los informes de su sucursal |
| **Secretaría** | Alta y edición de socios con documentos, pagos con comprobante PDF, ventas del kiosco con cupones de descuento, mensajes a socios |
| **Asesor/a de turno** | Control de ingreso por DNI, jornadas del personal, reporte de incidencias en la sala |
| **Profesor/a** | Su cronograma, la asistencia de sus clases (solo de las suyas) y la planificación de cada clase con el catálogo de ejercicios |
| **Mantenimiento** | Fichas de máquinas, incidencias, service y garantías |
| **Socio** | Portal con los casos de uso del actor Alumno del [diseño 2026](docs/diseno-2026): estado de cuenta, pago en línea con tarjeta, su plan, el cronograma de su actividad, su asistencia, avisos y la declaración jurada de salud |

**Reglas importantes**, detalladas en [`docs/modelo.md`](docs/modelo.md):
- **Control de ingreso:** el sistema bloquea al socio si tiene un mes vencido o el certificado médico vencido, y registra el intento con el motivo. También avisa si algo está por vencer o si faltan datos.
- **Estado de la cuenta (patrón State, diseño 2026):** *Al día* o *Moroso*. Un moroso puede ingresar durante `DEBT_GRACE_DAYS` días. Ese plazo vale 0 por defecto, que es la regla de la ERS.
- **Cuotas:** la de cada mes vence el día 10. Una reinscripción después de una baja no cobra los meses en que el socio no estuvo. Un pago mal cargado se anula con motivo, así queda el historial.
- **Alertas automáticas:** se generan una vez por día para cuotas, certificados, stock bajo, productos por vencer, garantías, service e incidencias repetidas.
- **Concurrencia:** las ventas, transferencias e inscripciones bloquean las filas que tocan, y la base no permite dos pagos válidos del mismo mes. Si dos personas venden la última unidad al mismo tiempo, una venta se registra y la otra recibe un error claro.

## Arquitectura

Una sola imagen Docker: FastAPI sirve la API en `/api` y también el build de React, así el sistema se despliega como un único servicio.

```mermaid
flowchart LR
    U["Navegador<br/>React + Mantine"] -- "HTTPS + JWT" --> API
    subgraph APP["Contenedor squatgym-manager"]
        API["FastAPI<br/>routers por módulo"] --> PERM["Permisos por rol<br/>y auditoría"]
        API --> SRV["Servicios<br/>cuotas · estado de cuenta (State)<br/>control de ingreso · alertas · PDF"]
        SRV --> GW["Entidad financiera<br/>simulada"]
        SPA["Build de React<br/>(archivos estáticos)"]
    end
    API -- "SQLAlchemy 2<br/>bloqueo de filas" --> DB[("PostgreSQL 16<br/>migraciones Alembic")]
```

- **Permisos:** cada endpoint declara el permiso que exige (`require('payments.write')`), y la matriz rol → permisos está en un solo lugar ([`permissions.py`](backend/app/permissions.py)). El frontend usa la misma lista para mostrar u ocultar pantallas, pero la autorización real ocurre en la API.
- **Reglas de negocio fuera de los routers:** las cuotas, el estado de la cuenta y el control de ingreso son servicios sin HTTP, y por eso se prueban directamente.
- **Concurrencia en la base:** `SELECT … FOR UPDATE` en ventas, transferencias e inscripciones, y un índice único parcial que impide dos pagos válidos del mismo mes.

## Capturas

| Panel de gerencia | Ficha de un socio |
|---|---|
| ![Panel de gerencia](docs/capturas/panel-gerencia.png) | ![Ficha de socio](docs/capturas/ficha-socio.png) |
| **Clases de la semana** | **Kiosco** |
| ![Clases](docs/capturas/clases.png) | ![Kiosco](docs/capturas/kiosco.png) |
| **Máquina con incidencias repetidas** | **Informes exportables** |
| ![Máquina](docs/capturas/maquina.png) | ![Informes](docs/capturas/informes.png) |
| **Portal del socio: estado de cuenta** | **Portal del socio: pago en línea** |
| ![Estado de cuenta del socio](docs/capturas/portal-estado-cuenta.png) | ![Confirmación del pago en línea](docs/capturas/portal-pago-confirmacion.png) |
| **Planificación de una clase** | **Pedido de reposición** |
| ![Planificación de una clase](docs/capturas/planificacion-de-clase.png) | ![Pedido de reposición](docs/capturas/pedido-de-reposicion.png) |

La identidad visual se basa en los colores de los discos olímpicos (rojo 25 kg, azul 20, amarillo 15, verde 10), que identifican las actividades y las sucursales.

## Cómo ejecutarlo

### Con Docker (recomendado)

```bash
docker compose up
```

Abrí <http://localhost:8000>. Compose descarga la imagen publicada en [GitHub Container Registry](https://github.com/wolkowyski/squatgym-manager/pkgs/container/squatgym-manager), crea la base, aplica las migraciones y carga los datos de demostración. Para construir la imagen desde el código: `docker compose up --build`.

### Usuarios de prueba

Todos usan la contraseña `squatgym`:

| Usuario | Rol |
|---|---|
| `gerencia` | Gerencia (Melisa López) |
| `encargado` | Encargada de la sucursal Centro |
| `secretaria` | Secretaría de Centro |
| `asesor` | Asesor de turno |
| `profesora` | Profesora de Zumba |
| `mantenimiento` | Mantenimiento |
| `socio` | Socio con una cuota vencida y sin declaración de salud, para probar el portal |

El pago en línea usa una **entidad financiera simulada**. La tarjeta `4242 4242 4242 4242` se aprueba y la `4000 0000 0000 9995` se rechaza por fondos insuficientes; el resto de las tarjetas de prueba está en [`docs/diseno-2026`](docs/diseno-2026#realizar-pago-en-la-aplicación).

### Para desarrollar

```bash
docker compose up -d db                         # PostgreSQL en el puerto 5433

cd backend
python -m venv .venv && .venv/Scripts/activate  # en Linux o macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
python -m app.seed                              # datos de demo (--reset para recargarlos)
uvicorn app.main:app --reload                   # API en :8000, documentación en /docs

cd ../frontend
npm install
npm run dev                                     # interfaz en :5173 (usa la API de :8000)
```

## Pruebas

```bash
cd backend
python -m pytest -v
```

Son **97 pruebas contra PostgreSQL real**. Cada una corre en una transacción que se descarta al final, y los nombres indican qué requisito verifican (por ejemplo, `test_rsw_2_1_3_debtor_is_blocked_and_the_attempt_is_recorded`).
- [`test_fees.py`](backend/tests/test_fees.py): reglas de cuota y control de ingreso.
- [`test_api.py`](backend/tests/test_api.py): cada requisito a través de la API, con los distintos roles.
- [`test_concurrency.py`](backend/tests/test_concurrency.py): dos ventas simultáneas de la última unidad, un pago enviado tres veces a la vez y dos pagos en línea de la misma deuda, con hilos reales.
- [`test_account_state.py`](backend/tests/test_account_state.py) y [`test_portal.py`](backend/tests/test_portal.py): el patrón State y el caso de uso Realizar Pago del diseño 2026.
- [`test_portal_alumno.py`](backend/tests/test_portal_alumno.py) y [`test_encargado.py`](backend/tests/test_encargado.py): los demás casos de uso del Alumno y del Encargado.
- [`test_coupons.py`](backend/tests/test_coupons.py), [`test_plans.py`](backend/tests/test_plans.py) y [`test_layout_reports.py`](backend/tests/test_layout_reports.py): cupones, planificación de clases y los informes del TPI 1.
- [`test_config.py`](backend/tests/test_config.py): fuera del modo demo, la app no arranca sin un `JWT_SECRET` propio.

En cada push, GitHub Actions corre [ruff](https://docs.astral.sh/ruff/) y las pruebas del backend, `oxlint` y el build con chequeo de tipos del frontend, y después levanta la imagen Docker con PostgreSQL y espera a que `/api/health` responda. Con cada tag `v*` se publica la imagen en GHCR. Dependabot propone las actualizaciones de pip, npm, Docker y Actions.

## Estructura

```text
squatgym-manager/
├── backend/
│   ├── app/
│   │   ├── models.py          32 tablas (cada una indica el RI de la ERS o la parte del diseño que cubre)
│   │   ├── permissions.py     matriz de permisos por rol
│   │   ├── routers/           API por módulo (socios, pagos, ingreso, clases, stock, …)
│   │   ├── services/          reglas de cuota, estado de la cuenta (State), control de ingreso,
│   │   │                      entidad financiera simulada, alertas, PDF
│   │   └── seed.py            datos de demostración
│   ├── alembic/               migraciones
│   └── tests/
├── frontend/                  React + TypeScript + Mantine
├── docs/
│   ├── tpi-2025/              ERS e informes de entrevistas (2025)
│   ├── diseno-2026/           TPI 1 y TPI 2 de Diseño (HexaCode) y su correspondencia con el código
│   ├── modelo.md              casos de uso, modelo de datos, reglas (2026)
│   ├── trazabilidad.md        RSW → código → prueba
│   └── capturas/
├── Dockerfile                 una sola imagen: el build de React lo sirve FastAPI
├── compose.yaml
└── render.yaml                deploy en Render
```

## Deploy

[`render.yaml`](render.yaml) despliega la app en [Render](https://render.com) como un único servicio Docker. La base PostgreSQL puede ser de [Neon](https://neon.tech) (plan gratuito). Pasos:
1. En Neon, crear un proyecto y copiar la *connection string*.
2. En Render, ir a *New → Blueprint*, elegir este repositorio y pegar esa URL en `DATABASE_URL`.
3. Al arrancar, el contenedor aplica las migraciones y carga la demo si la base está vacía.

**Configuración de producción:** con `DEMO_MODE=false` la app exige un `JWT_SECRET` propio y no arranca con el de desarrollo, que es público porque está en el código. El Blueprint lo genera solo.

**Copias de seguridad (RSW 1.1.7):** `pg_dump "$DATABASE_URL" -Fc -f squatgym-$(date +%F).dump`. Neon guarda además el historial para restaurar la base a un momento dado.

## Límites

Lo que este sistema **no** hace, para no prometer de más:
- **Pagos:** el pago en línea usa una entidad financiera simulada ([`gateway.py`](backend/app/services/gateway.py)). No hay integración con un procesador real, y de la tarjeta solo se guardan los últimos 4 dígitos.
- **WhatsApp y correo (RU9):** el envío es simulado; los mensajes quedan en una bandeja con sus destinatarios.
- **Fuera de alcance (RU12):** los informes programados y la firma digital de formularios.
- **Sin demo pública todavía:** el Blueprint de Render está listo, pero hoy la forma de probarlo es con Docker.
- **Escenario ficticio:** no lo usa un gimnasio real; los datos de la demo son inventados.
- **Frontend sin pruebas automáticas:** las reglas se prueban en la API (97 pruebas), y la interfaz se revisa a mano y con el build tipado.

## Licencia

Código: [MIT](LICENSE) © 2026 Braian Leonel Wolkowyski.
La ERS y los informes de [`docs/tpi-2025`](docs/tpi-2025) son del Grupo 7 de Análisis de Sistemas de Información (UTN FRRe, 2025).
Los TPI de [`docs/diseno-2026`](docs/diseno-2026) son del grupo HexaCode de Diseño de Sistemas de Información (UTN FRRe, 2026).

---

Parte del portafolio de [Braian Wolkowyski](https://github.com/wolkowyski).
