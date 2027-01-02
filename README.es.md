<div align="center">

<img src="docs/img/logo.svg" alt="Una barra que recibe sus discos de a uno" width="120">

# SquatGym Manager

**Lleva un gimnasio con dos sucursales: quién puede entrar, quién debe, qué clases hay hoy y qué queda en el kiosco.**

Una aplicación web para recepción, profesores, administración y socios.<br>FastAPI, PostgreSQL y React, en una sola imagen de Docker.

<a href="#en-windows"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/es/download-windows-dark.svg"><img src="docs/img/es/download-windows-light.svg" alt="Correr en Windows" height="46"></picture></a>
<a href="#en-linux-y-macos"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/es/download-linux-dark.svg"><img src="docs/img/es/download-linux-light.svg" alt="Correr en Linux" height="46"></picture></a>

<a href="https://github.com/wolkowyski/squatgym-manager/releases/latest"><img src="https://img.shields.io/github/v/release/wolkowyski/squatgym-manager?style=flat-square&color=2f81f7&label=versi%C3%B3n" alt="versión"></a>
<a href="https://github.com/wolkowyski/squatgym-manager/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/wolkowyski/squatgym-manager/ci.yml?branch=main&style=flat-square&label=tests" alt="tests"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/licencia-MIT-6e7681?style=flat-square" alt="licencia: MIT"></a>

<img src="https://img.shields.io/badge/Python%203.15-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.15">
<img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/PostgreSQL%2016-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 16">
<img src="https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy">
<img src="https://img.shields.io/badge/React%2019-087EA4?style=flat-square&logo=react&logoColor=white" alt="React 19">
<img src="https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript">
<img src="https://img.shields.io/badge/Mantine-1C7ED6?style=flat-square&logo=mantine&logoColor=white" alt="Mantine">
<img src="https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" alt="pytest">
<img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker">
<img src="https://img.shields.io/badge/GitHub%20Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white" alt="GitHub Actions">

[English](README.md) · **Español**

[El problema](#-el-problema) &nbsp;·&nbsp;
[Qué hace](#-qué-hace) &nbsp;·&nbsp;
[Instalación](#-instalación) &nbsp;·&nbsp;
[Funciones](#-funciones) &nbsp;·&nbsp;
[Cómo funciona](#-cómo-funciona) &nbsp;·&nbsp;
[De los requisitos al código](#-de-los-requisitos-al-código) &nbsp;·&nbsp;
[Límites](#-límites)

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/entry-phone.webp">
  <img src="docs/img/entry.webp" alt="La pantalla de ingreso dice en rojo que Santiago no puede entrar porque debe un mes. Lo paga desde el teléfono, su carnet dice que puede ingresar y la pantalla pasa a verde" width="100%">
</picture>

<sub>Santiago debe un mes y no puede entrar. Lo paga desde el teléfono, y la misma pantalla lo deja pasar.</sub>

</div>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/problem-dark.svg"><img src="docs/img/icons/problem-light.svg" alt="" width="26" align="absmiddle"></picture> El problema

SquatGym tiene dos sucursales y ningún sistema: la asistencia, los pagos y las clases se llevan en papel y en Google Drive. En las [entrevistas](docs/tpi-2025), sus dueños contaron qué les cuesta eso:

| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/lock-dark.svg"><img src="docs/img/icons/lock-light.svg" alt="" width="36" align="absmiddle"></picture><br>¿Quién puede entrar? | <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/branch-dark.svg"><img src="docs/img/icons/branch-light.svg" alt="" width="36" align="absmiddle"></picture><br>Dos sucursales, dos registros | <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/bars-dark.svg"><img src="docs/img/icons/bars-light.svg" alt="" width="36" align="absmiddle"></picture><br>Sin números |
|:---:|:---:|:---:|
| Los pagos se anotan a mano y nadie controla quién entra, así que en la puerta no se sabe quién debe. | Lo que pasa en una no se ve en la otra. Juntarlo es un trabajo más. | No hay control de los cupos de cada clase, ni informes de pagos, de asistencia o de las máquinas que se rompen. |

Es un caso ficticio que la cátedra de Análisis de Sistemas les dio a sus alumnos. El trabajo terminaba en los requisitos; este es el sistema.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/what-dark.svg"><img src="docs/img/icons/what-light.svg" alt="" width="26" align="absmiddle"></picture> Qué hace

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/es/account-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/es/account-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/es/account-dark.svg">
  <img src="docs/img/es/account-light.svg" alt="Una cuenta está al día o morosa. Pasa a morosa cuando pasa el día 10 sin pago, y vuelve cuando se pagan todos los meses. Al día, el socio entra; moroso, no entra y la pantalla dice cuánto debe" width="100%">
</picture>

Todo gira alrededor de esa pregunta en la puerta. Cada persona ve solo lo que su trabajo necesita:

| Rol | Qué hace |
|---|---|
| **Gerencia** | Compara las dos sucursales y los períodos, informes, usuarios, auditoría |
| **Encargado** | Programa clases, el personal y sus jornadas, tareas, pedidos de reposición, cupones, anula un pago |
| **Secretaría** | Los socios y sus documentos, pagos con comprobante en PDF, kiosco, mensajes |
| **Asesor de turno** | El ingreso, las jornadas del personal, las máquinas rotas |
| **Profesor** | Su cronograma, la asistencia y la planificación de cada clase |
| **Mantenimiento** | La ficha de cada máquina, sus incidencias, service y garantía |
| **Socio** | Su carnet, su cuenta, el pago en línea, su lugar en una clase, la declaración de salud |

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/install-dark.svg"><img src="docs/img/icons/install-light.svg" alt="" width="26" align="absmiddle"></picture> Instalación

Hace falta [Docker](https://www.docker.com/products/docker-desktop/). La imagen ya está construida, y la demo trae seis meses de datos.

### En Windows

Con Docker Desktop abierto, en PowerShell:

```powershell
git clone https://github.com/wolkowyski/squatgym-manager.git
cd squatgym-manager
docker compose up -d --wait
start http://localhost:8000
```

### En Linux y macOS

```bash
git clone https://github.com/wolkowyski/squatgym-manager.git
cd squatgym-manager
docker compose up -d --wait
```

Abrí [localhost:8000](http://localhost:8000) y elegí un usuario de la lista. Todos tienen la contraseña `squatgym`:

`gerencia` · `encargado` · `secretaria` · `asesor` · `profesora` · `mantenimiento` · `socio`

Si otro programa usa el puerto 8000, elegí otro antes: `$env:PORT=8010` en PowerShell, o `export PORT=8010`. `docker compose down -v` apaga todo y borra la base.

<details>
<summary><b>Con tus propios datos</b></summary>

| Qué controla | Por defecto |
|---|---|
| La base PostgreSQL<br>`DATABASE_URL` | la de Compose |
| Usuarios y clave públicos, solo para la demo<br>`DEMO_MODE` | `false` |
| Firma las sesiones: un texto al azar de 32 caracteres o más. Sin él, la aplicación no arranca<br>`JWT_SECRET` | ninguno |
| Carga la demo si la base está vacía<br>`SEED_DEMO` | `false` |
| Día del mes en que vence la cuota<br>`FEE_DUE_DAY` | `10` |
| Días que un moroso todavía puede entrar<br>`DEBT_GRACE_DAYS` | `0` |
| Recargo de un mes vencido, en porcentaje. La demo usa 10<br>`LATE_FEE_PERCENT` | `0` |

[`render.yaml`](render.yaml) prepara la misma imagen para [Render](https://render.com) con un PostgreSQL externo. Para una copia: `pg_dump "$DATABASE_URL" -Fc -f squatgym.dump`.

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/features-dark.svg"><img src="docs/img/icons/features-light.svg" alt="" width="26" align="absmiddle"></picture> Funciones

### ¿Cómo van las dos sucursales?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/dashboard-phone.webp">
  <img src="docs/img/dashboard.webp" alt="El panel: una barra cargada con un disco por actividad, más grande cuantos más socios tiene; las cifras de cada sucursal con su cambio; las horas en que viene la gente y la demanda de cada clase" width="100%">
</picture>

Los socios de cada sucursal se dibujan como una barra cargada, con un disco por actividad. Cada cifra dice cuánto cambió contra el período anterior, y la grilla muestra a qué hora viene la gente, para armar los turnos. Más abajo están las clases que se llenan y las que casi nadie toma.

### ¿Lo puede hacer el socio solo?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/portal-phone.webp">
  <img src="docs/img/portal.webp" alt="Cuatro pantallas del portal en un teléfono: el carnet con su código de barras, el cronograma con el botón para anotarse, la asistencia y la declaración de salud" width="100%">
</picture>

El código del carnet es su DNI, así que cualquier lector lo escribe en la pantalla de ingreso. Desde el mismo lugar pagan, se anotan en una clase y completan la declaración de salud que recepción pedía en papel.

### ¿Y si dos personas venden el último?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/sale-phone.webp">
  <img src="docs/img/sale.webp" alt="Una venta en el kiosco: cuatro productos, un cupón que descuenta 10 %, el aviso con el total y las ventas del día por medio de pago" width="100%">
</picture>

Una venta se registra y la otra recibe un aviso claro: cada venta bloquea el stock que toca. Lo mismo pasa con el último lugar de una clase, un salón a la misma hora y un pago enviado dos veces. Las ventas de cada turno se suman por medio de pago, para cerrar la caja. Si el estante no coincide con el sistema, quien lo cuenta corrige el stock y a los encargados les llega la diferencia.

### ¿Quién vino a clase?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/classes-phone.webp">
  <img src="docs/img/classes.webp" alt="La semana de clases por hora, con qué tan llena está cada una; después una clase, donde se marca y se guarda la asistencia" width="100%">
</picture>

La semana muestra qué tan llena está cada clase. El profesor marca quién vino y prepara los ejercicios. Si falta el profesor, la lista dice quién está libre a esa hora, y los socios que tenían lugar reciben un aviso de cualquier cambio.

### ¿Qué ve quien todavía no es socio?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/cover-phone.webp">
  <img src="docs/img/cover.webp" alt="La portada del gimnasio: dos sucursales, cuatro actividades y las clases de la semana, y abajo lo que cuesta cada actividad y sus días" width="100%">
</picture>

Las actividades, sus precios, sus días y las dos direcciones, como están hoy en el sistema. La administración puede ponerle su propia foto a cada actividad y a cada producto del kiosco; mientras tanto, cada uno tiene un dibujo.

### ¿Se puede cambiar cómo se ve?

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/group-phone.webp">
  <img src="docs/img/group.webp" alt="El panel con el tema HexaCode: una barra de lado a lado, hojas blancas con esquinas redondas y títulos en dos tonos" width="100%">
</picture>

Este es *HexaCode*, el diseño que el grupo hizo para su [prototipo](https://github.com/wolkowyski/SquatGym), la primera versión de este gimnasio. Hay seis más:

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/looks-phone.webp">
  <img src="docs/img/looks.webp" alt="La misma pantalla en los otros seis temas: petróleo, hierro con rojo, tiza con el menú claro, azul marino, goma con amarillo y bronce" width="100%">
</picture>

Cada persona elige uno, claro u oscuro, y su navegador lo recuerda. *Hierro* es el original. El rojo de lo que está mal y los colores de las actividades no cambian en ninguno.

<table><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/report-dark.svg"><img src="docs/img/icons/report-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Once&nbsp;informes</b></td><td>Asistencia, pagos, morosos, ventas, personal y más, en Excel o PDF.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/activity-dark.svg"><img src="docs/img/icons/activity-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Avisos</b></td><td>Cuotas y certificados por vencer, socios que dejaron de venir, stock bajo, garantías y máquinas que se rompen seguido.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/terminal-dark.svg"><img src="docs/img/icons/terminal-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Buscador</b></td><td>Ctrl+K encuentra un socio o una pantalla desde cualquier lado, con o sin acentos.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/notes-dark.svg"><img src="docs/img/icons/notes-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Auditoría</b></td><td>Quién cambió qué, con el valor de antes y el de después.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/lock-dark.svg"><img src="docs/img/icons/lock-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Contraseñas</b></td><td>Después de cinco incorrectas hay que esperar, y con una temporal solo se puede cambiarla.</td></tr></table>

<details>
<summary><b>Un socio, una máquina y el tema oscuro</b></summary>

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/member-phone.webp">
  <img src="docs/img/member.webp" alt="La ficha de un socio: no puede ingresar, debe 24200 pesos con el recargo, los últimos doce meses como discos y sus pagos" width="100%">
</picture>

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/machine-phone.webp">
  <img src="docs/img/machine.webp" alt="Una cinta fuera de servicio, con sus tres incidencias y su mantenimiento" width="100%">
</picture>

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/dashboard-dark-phone.webp">
  <img src="docs/img/dashboard-dark.webp" alt="El panel con el tema oscuro" width="100%">
</picture>

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/how-dark.svg"><img src="docs/img/icons/how-light.svg" alt="" width="26" align="absmiddle"></picture> Cómo funciona

Un solo contenedor tiene todo: FastAPI sirve la API y la aplicación de React ya compilada. Cada ruta nombra el permiso que pide, y todos están en [`permissions.py`](backend/app/permissions.py). Las reglas viven separadas de HTTP, en [`services/`](backend/app/services), así que se prueban solas.

### Un pago en línea

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/es/payment-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/es/payment-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/es/payment-dark.svg">
  <img src="docs/img/es/payment-light.svg" alt="La API bloquea la fila del socio, lee los meses que debe, cobra la tarjeta, guarda un pago por mes y libera el bloqueo. Un segundo pedido de la misma deuda espera y no encuentra nada para pagar" width="100%">
</picture>

### Las tablas principales

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/es/tables-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/es/tables-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/es/tables-dark.svg">
  <img src="docs/img/es/tables-light.svg" alt="Las tablas centrales. Un socio tiene pagos, ingresos e inscripciones; una clase tiene actividad, profesor e inscriptos; cada sucursal tiene sus empleados y su stock de cada producto" width="100%">
</picture>

Son diez de las 32 tablas de [`models.py`](backend/app/models.py). Un índice único parcial permite un solo pago válido por socio y mes, así que un pago anulado se puede volver a cargar.

<details>
<summary><b>Las reglas de la cuota</b></summary>

- La cuota de cada mes vence el día 10. La primera vence el día del alta, si es posterior.
- Un mes está vencido cuando pasó su fecha y no tiene un pago válido. Un mes vencido bloquea el ingreso.
- La cuenta tiene dos estados, al día y moroso, con el patrón State del [diseño de 2026](docs/diseno-2026). El estado no se guarda: sale de los pagos, así que nunca pueden contradecirse.
- Quien se va y vuelve empieza de nuevo: los meses que no estuvo no se cobran.
- El día es el de Argentina, aunque el servidor corra en otra zona horaria.

</details>

<details>
<summary><b>Cómo está organizado el código</b></summary>

```text
backend/app/
  routers/        la API, un archivo por parte del gimnasio
  services/       cuotas, cuenta, ingreso, cupones, informes, avisos, PDF
  models.py       32 tablas, cada una con el requisito que guarda
  permissions.py  qué puede hacer cada rol
  seed.py         los datos de la demo
backend/alembic/  migraciones
backend/tests/    contra un PostgreSQL real
frontend/src/     React, un archivo por pantalla
docs/             requisitos, diseño, modelo y trazabilidad
```

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/report-dark.svg"><img src="docs/img/icons/report-light.svg" alt="" width="26" align="absmiddle"></picture> De los requisitos al código

Los requisitos se escribieron antes que el código, en tres trabajos de la facultad (UTN FRRe). La [matriz de trazabilidad](docs/trazabilidad.md) une cada uno con el código que lo hace y la prueba que lo comprueba: de 84, **75 están hechos, 7 en parte y 2 quedaron afuera**.

| Trabajo | De quién |
|---|---|
| [Entrevistas y requisitos](docs/tpi-2025), IEEE 830, 2025 | Grupo 7 de Análisis de Sistemas |
| [Casos de uso, patrón State, informes y prototipo](docs/diseno-2026), 2026 | HexaCode, Diseño de Sistemas |
| [Modelo](docs/modelo.md), código y pruebas, 2026 | [Braian Wolkowyski](https://github.com/wolkowyski), integrante de los dos grupos |

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/limits-dark.svg"><img src="docs/img/icons/limits-light.svg" alt="" width="26" align="absmiddle"></picture> Límites

- **No mueve plata.** El banco es simulado: la `4242 4242 4242 4242` se aprueba y la `4000 0000 0000 9995` no tiene fondos. Solo se guardan los últimos cuatro dígitos.
- **No manda mensajes de verdad.** WhatsApp y el correo van a una bandeja con sus destinatarios.
- **No hay demo en línea.** Está lista para Render, pero hoy la forma de probarla es Docker.
- **Un encargado puede cambiar clases y personal de las dos sucursales.** Sus informes, pedidos y novedades son solo de la suya.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/dev-dark.svg"><img src="docs/img/icons/dev-light.svg" alt="" width="26" align="absmiddle"></picture> Contribuir

```bash
docker compose up -d db                 # PostgreSQL en el puerto 5433
cd backend
python -m venv .venv
source .venv/bin/activate               # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
export DEMO_MODE=true                   # Windows: $env:DEMO_MODE="true"
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload           # la API; su documentación está en /docs

cd ../frontend                          # en otra terminal
npm ci
npm run dev                             # la web, en el puerto 5173
```

`python -m pytest` corre 161 pruebas contra un PostgreSQL real en unos 12 segundos: cada requisito, cada rol, las horas cerca de la medianoche y los pedidos que llegan juntos. `npm run test:pages` abre cada pantalla con cada rol, en computadora y en teléfono, y las principales con cada tema: falla si algo se rompe, no entra o cuesta leerlo. `ruff check .` y `npm run lint` limitan además el tamaño de las funciones. GitHub Actions repite todo, construye la imagen y espera a que responda.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/license-dark.svg"><img src="docs/img/icons/license-light.svg" alt="" width="26" align="absmiddle"></picture> Licencia

[MIT](LICENSE) © 2026 Braian Leonel Wolkowyski, para el código.

La licencia no alcanza a los trabajos de la facultad: [`docs/tpi-2025`](docs/tpi-2025) es del Grupo 7 de Análisis de Sistemas (2025), y [`docs/diseno-2026`](docs/diseno-2026), de HexaCode, de Diseño de Sistemas (2026).

<sub>Las imágenes se grabaron con la aplicación corriendo. Las personas y sus datos son inventados.</sub>
