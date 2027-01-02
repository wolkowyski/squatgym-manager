# Diseño 2026: de los TPI de HexaCode al código

En 2026, en **Diseño de Sistemas de Información** (UTN FRRe, comisión K3.1, grupo 6), el grupo **HexaCode** trabajó sobre el mismo escenario de SquatGym en dos entregas:

- **TPI 1** (primer cuatrimestre): funciones por rol, informes con su *layout* y su diagrama de Warnier, diagramas de navegación y un prototipo navegable en HTML.
- **TPI 2** (segundo cuatrimestre): casos de uso de los actores **Encargado** y **Alumno**, la realización de **Realizar Pago** (clases, tarjetas CRC y secuencia), la arquitectura y el patrón **State**.

Esta carpeta guarda las dos entregas con sus fuentes editables y muestra dónde quedó implementada cada parte en este repositorio.

**Integrantes de HexaCode en la entrega final:** Juan Alejo Acosta, Cain Abel Bader Soraire, María Paz Moray, María Eugenia Sanchez, Oscar Martin Sulca Gomez y Braian Leonel Wolkowyski. En el TPI 1 también participaron Alejandro David Benolol y Juan Sebastián Morel Ruiz Diaz.

| Carpeta | Qué hay |
|---|---|
| [`tpi-1/`](tpi-1) | Entrega del TPI 1 (PDF y .docx), los diagramas de navegación, los layouts y el Warnier, y sus fuentes draw.io |
| [`tpi-2/`](tpi-2) | Entrega final del TPI 2 (PDF y .docx), los 9 diagramas y la fuente draw.io con las 7 hojas del trabajo |

**Prototipo navegable:** las pantallas HTML del TPI 1 están en [wolkowyski/SquatGym](https://github.com/wolkowyski/SquatGym), la versión 1 de este gimnasio. Su portada y su diseño están también acá: el tema *HexaCode*. Es un fork del [repositorio original](https://github.com/badercain2/SquatGym) que conserva el historial de cada integrante. Sigue publicado en <https://squatgym.netlify.app/>.

Usuarios de prueba de la aplicación: todos con la contraseña `squatgym` (ver el [README principal](../../README.es.md#-instalación)).

---

## TPI 1: funciones, informes y navegación

| Diagramas de navegación (profesor) | Layout y Warnier del informe de ventas |
|---|---|
| ![Diagrama de navegación del profesor](tpi-1/diagramas/navegacion-profesor-1.png) | ![Warnier de los informes](tpi-1/diagramas/warnier-informes.png) |

Hay 23 diagramas de navegación en [`tpi-1/diagramas`](tpi-1/diagramas): profesor, secretaria, encargado y administrador.

| Función del TPI 1 | Dónde está en la app |
|---|---|
| Cronograma de clases por sede: crear, modificar, cancelar, reasignar profesor y avisar a los involucrados | *Clases* (RSW 4.1 de la ERS de 2025) |
| Superposición de clases o de profesor | Se rechaza al programar o mover una clase (`_check_slot`) |
| Reportes de ventas, asistencia, inasistencias y stock | *Informes* y alertas automáticas |
| **Informe "Cantidad de ventas por sucursal"** (layout + Warnier) | *Informes → Cantidad de ventas por sucursal*: sucursal, tipo de producto y producto, con total por tipo, por sucursal y general |
| **Informe "Listado de las clases de un mes"** (layout + Warnier) | *Informes → Clases del período*: clase, días por semana, profesor y alumnos por clase |
| Stock por sede, alertas de stock bajo y **pedidos de reposición** | *Kiosco y stock → Stock* y *Pedidos de reposición* |
| Ventas del kiosco con descuento automático de stock y **promociones** | *Kiosco y stock → Vender*, con **cupones** de porcentaje o monto fijo |
| Profesor: asistencia de sus clases y su cronograma | *Clases* (solo las suyas) |
| Profesor (prototipo): catálogo de ejercicios y planificación de clases | *Planificaciones* |

## TPI 2: casos de uso, Realizar Pago y State

| Casos de uso del Alumno | Casos de uso del Encargado |
|---|---|
| ![Casos de uso del Alumno](tpi-2/diagramas/3-casos-de-uso-alumno.png) | ![Casos de uso del Encargado](tpi-2/diagramas/2-casos-de-uso-encargado.png) |
| **Clases de Realizar Pago con el patrón State** | **Vista de asignación (despliegue)** |
| ![Diagrama de clases con State](tpi-2/diagramas/9-clases-patron-state.png) | ![Diagrama de despliegue](tpi-2/diagramas/8-vista-de-asignacion.png) |

También están el [diagrama general de casos de uso](tpi-2/diagramas/1-casos-de-uso.png), el [de clases sin el patrón](tpi-2/diagramas/4-clases-realizar-pago.png), el de secuencia ([parte 1](tpi-2/diagramas/5-secuencia-realizar-pago-1.png) y [parte 2](tpi-2/diagramas/6-secuencia-realizar-pago-2.png)) y la [vista de módulos](tpi-2/diagramas/7-vista-de-modulos.png).

### Todos los casos de uso de los dos actores

| Actor | Caso de uso | Dónde está | Prueba |
|---|---|---|---|
| Alumno | Consultar Estado de Cuenta | Portal: *Mi estado de cuenta* | `test_portal.py` |
| Alumno | **Realizar Pago** (el realizado en el TPI) | Portal: *Realizar pago* (detalle abajo) | `test_portal.py`, `test_account_state.py` |
| Alumno | Consultar Plan Contratado | Portal: *Mi plan* | `test_consultar_plan_contratado` |
| Alumno | Consultar Cronograma de Clases | Portal: *Cronograma* (su actividad y sucursal, semana a semana, con la planificación de cada clase) | `test_consultar_cronograma_…` |
| Alumno | Consultar Historial de Asistencia | Portal: *Mi asistencia* (ingresos y clases presentes o ausentes) | `test_consultar_historial_de_asistencia` |
| Alumno | Consultar Notificaciones «extend» Configurar preferencias | Portal: *Avisos* y *Mi cuenta* (cuota por vencer o vencida, declaración de salud, clase cancelada o cambiada) | `test_consultar_notificaciones_of_the_member` |
| Alumno | Completar Declaración Jurada de Salud | Portal: *Declaración de salud*; recepción la ve en la ficha (pestaña *Salud*) y el control de ingreso avisa si falta o venció | `test_declaracion_jurada_…`, `test_entry_control_warns_…` |
| Encargado | Consultar Inscripciones, Pagos, Ventas y Stock | *Clases*, *Pagos y cuotas*, *Informes*, *Kiosco y stock* (ERS 2025) | `test_api.py` |
| Encargado | Controlar Asistencia de Profesores | *Personal y turnos → Jornadas*: confirmar o corregir (la corrección queda en la auditoría con el valor anterior) | `test_confirmar_o_corregir_jornadas` |
| Encargado | Consultar Notificaciones | La campana y *Avisos* | `test_api.py` |
| Encargado | Registrar Novedades | *Novedades*: ausencia, incidente o cambio de turno, vinculada a un empleado o a una clase; avisa a recepción | `test_registrar_novedad_…` |
| Encargado | Consultar Stock «extend» Generar Pedido de Reposición | *Kiosco y stock → Pedidos de reposición*: propone los productos bajo el mínimo y, al recibir el pedido, suma el stock | `test_restock_…`, `test_receiving_the_same_restock_order_twice` |

### Realizar Pago

| Estado de cuenta | Confirmación (pasos 9 y 10) | Pago realizado (paso 14) |
|---|---|---|
| ![Estado de cuenta](../capturas/portal-estado-cuenta.png) | ![Confirmación del pago](../capturas/portal-pago-confirmacion.png) | ![Pago realizado](../capturas/portal-pago-realizado.png) |

La entidad financiera es **simulada**: no cobra nada. Tarjetas de prueba (cualquier nombre, vencimiento futuro y código de 3 o 4 dígitos):

| Tarjeta | Respuesta de la entidad |
|---|---|
| `4242 4242 4242 4242` o `5555 5555 5555 4444` | Aprobado |
| `4000 0000 0000 9995` | Rechazado: fondos insuficientes (12.b) |
| `4000 0000 0000 0002` | Rechazado por la entidad emisora (12.b) |
| Un número que no pasa el control de Luhn, una tarjeta vencida, etc. | Datos inválidos (12.a) |

| Paso del caso de uso | Dónde está |
|---|---|
| 1-2. El sistema muestra las opciones y el alumno elige *Realizar pago* | Menú del portal del socio ([`Layout.tsx`](../../frontend/src/Layout.tsx)) |
| 3. Actividades, precio y monto total | `GET /api/portal/account` y la pantalla *Resumen* ([`PortalPay.tsx`](../../frontend/src/pages/PortalPay.tsx)) |
| 4-7. Medios de pago y tarjeta de débito | Pantalla *Medio de pago*. QR y transferencia se ven pero están deshabilitados: por ahora se pagan en recepción |
| 8. El alumno ingresa los datos de la tarjeta | Mismo formulario. Los datos de la tarjeta no se guardan: solo los últimos 4 dígitos |
| 9-10. Confirmación del pago | Modal *Confirmá el pago* |
| 11-12. Envío a la entidad financiera y respuesta | `POST /api/portal/payments` → `FinancialEntity.charge()` ([`gateway.py`](../../backend/app/services/gateway.py)) |
| 12.a. Datos inválidos: corregirlos y volver al paso 8 | La entidad devuelve qué campos están mal; la API responde 422 y el formulario los marca |
| 12.b. Pago rechazado: volver al paso 5 | La API responde 402, el intento queda en la auditoría (solo los últimos 4 dígitos) y se borra la tarjeta para elegir de nuevo |
| 13. El sistema registra el pago | Un `Payment` por mes vencido, con número de transacción y código de autorización ([`portal.py`](../../backend/app/routers/portal.py)) |
| 14. Se muestra el pago y la cuenta queda actualizada | Pantalla *Pago realizado*, con el comprobante PDF de cada mes |

### Patrón State

| Diseño | Código ([`services/account.py`](../../backend/app/services/account.py)) |
|---|---|
| `Cuenta` (Context) | `Account` |
| `EstadoCuenta` (interfaz State) | `AccountState` (clase abstracta) |
| `AlDia` y `Moroso` (ConcreteState) | `UpToDate` y `InArrears`; en pantalla, *Al día* y *Moroso* |
| `setCuenta(c)` | cada estado recibe su cuenta al crearse: `InArrears(account)` |
| `verificarVencimiento()` | `check_due_dates()`: si hay una cuota vencida impaga, *Al día* pasa a *Moroso* |
| `evaluarPago()` | `evaluate_payment()`: si el pago canceló toda la deuda vencida, *Moroso* pasa a *Al día*; si quedó algo, sigue *Moroso* |
| `permiteIngreso()` | `allows_entry()`: *Al día* siempre `true`; *Moroso* `true` mientras no supere el plazo de tolerancia |
| `Cuenta.setPago(p)` y `cambiarEstado(e)` | `Account.register_payment()` y `Account.change_state()` |

`permiteIngreso()` no es solo del portal: el control de ingreso de recepción ([`services/access.py`](../../backend/app/services/access.py)) y la ficha del socio usan el mismo estado.

![Ficha del socio en recepción: moroso, sin ingreso y sin declaración de salud](../capturas/ficha-socio-moroso.png)

## Lo que se sumó desde el prototipo y el TPI 1

| Pedido de reposición (encargado) | Planificación de una clase (profesora) | Declaración jurada de salud (socio) |
|---|---|---|
| ![Pedido de reposición](../capturas/pedido-de-reposicion.png) | ![Planificación de clase](../capturas/planificacion-de-clase.png) | ![Declaración jurada de salud](../capturas/portal-declaracion-salud.png) |

- **Cupones del kiosco** ([`services/coupons.py`](../../backend/app/services/coupons.py)). Son un porcentaje o un monto fijo, con vigencia, para una sucursal o las dos y con un límite de usos opcional. Los crea la gerencia o el encargado y se aplican en la venta. El descuento se reparte entre los productos de la venta, así los informes muestran lo que se cobró de verdad. La fila del cupón se bloquea durante la venta para que dos ventas no tomen el último uso a la vez.
- **Planificación de clases** ([`routers/plans.py`](../../backend/app/routers/plans.py)). El catálogo de ejercicios es compartido. Cada profesor arma sus planificaciones (ejercicios en orden, con minutos, series e intensidad) y las asigna a sus clases. El encargado y la gerencia ven todas. No se puede borrar una planificación que tiene clases próximas asignadas.

## Decisiones al implementarlo

- **El estado de la cuenta no se guarda en la base: se calcula.** Cada vez que se carga una cuenta arranca en *Al día* y se ejecuta `verificarVencimiento()` hasta que el estado no cambia. Esto cumple el papel del control periódico del diseño sin un proceso programado. Además, el estado nunca queda desfasado de los pagos, por ejemplo después de anular uno (RSW 3.1.4).
- **El plazo de tolerancia es configurable** (`DEBT_GRACE_DAYS`) y vale **0 por defecto**. La ERS de 2025 pide bloquear el ingreso con cualquier cuota vencida (RSW 2.1.2), mientras que el diseño de 2026 deja ingresar al moroso durante un plazo. Con 0 se cumple la ERS; con, por ejemplo, `DEBT_GRACE_DAYS=15`, se ve el comportamiento del diseño: *Moroso* deja pasar con un aviso hasta la fecha límite.
- **Se pagan todas las cuotas vencidas juntas.** El diseño muestra el monto total; si la cuenta está al día no hay nada para pagar. Los pagos parciales o adelantados siguen siendo de recepción (RSW 3.1.1).
- **Dos pedidos simultáneos no duplican nada.** El pago en línea bloquea la fila del socio y la recepción de un pedido de reposición bloquea la fila del pedido (`SELECT … FOR UPDATE`). El segundo pedido espera y encuentra la deuda saldada o el pedido ya recibido ([`test_concurrency.py`](../../backend/tests/test_concurrency.py)).
- **La declaración jurada de salud avisa, no bloquea.** Lo que la ERS exige para entrar es el certificado médico. Una declaración que falta o venció (dura un año) aparece como aviso en el control de ingreso y como notificación para el socio.
- **Cuentas del portal.** Recepción da el acceso desde la ficha del socio (*Dar acceso al portal*): el usuario es el DNI y el sistema avisa que la clave es temporal hasta que el socio la cambia. Un socio solo ve su propia información.
- **Arquitectura.** El diseño elige cliente-servidor de dos niveles con cliente liviano y capas dentro del servidor. La aplicación lo respeta. Presentación: las pantallas React, que el mismo servidor entrega al navegador. Aplicación: los `routers` de la API, que coordinan cada caso de uso y controlan los permisos por rol. Dominio: `services` y `models`. Servicios técnicos: la persistencia con SQLAlchemy, la integración con la entidad financiera y los PDF. En el deploy en la nube la base corre en otro servicio (Neon) por una cuestión de hosting, no de diseño.
