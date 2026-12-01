# Diseño 2026: del TPI 2 al código

En 2026, en **Diseño de Sistemas de Información** (UTN FRRe, comisión K3.1), el grupo **HexaCode** diseñó SquatGym a partir del mismo escenario. A HexaCode le tocaron los actores **Encargado** y **Alumno**. Del Alumno se realizó el caso de uso **Realizar Pago**, con sus diagramas de clases y de secuencia, sus tarjetas CRC, la arquitectura y el patrón **State** sobre la cuenta.

Esta carpeta tiene la entrega final y muestra dónde quedó cada parte del diseño en este repositorio.

| Archivo | Qué es |
|---|---|
| [`TPI 2 - Diseño de SquatGym (HexaCode, K3.1 Grupo 6).pdf`](<TPI 2 - Diseño de SquatGym (HexaCode, K3.1 Grupo 6).pdf>) | Entrega final del TPI 2 (19 páginas) |
| [`diagramas/`](diagramas) | Los diagramas de la entrega, en PNG |

**Integrantes de HexaCode:** Juan Alejo Acosta, Cain Abel Bader Soraire, María Paz Moray, María Eugenia Sanchez, Oscar Martin Sulca Gomez y Braian Leonel Wolkowyski.

**Prototipo navegable del primer cuatrimestre:** las pantallas HTML que hizo el grupo están en [wolkowyski/SquatGym](https://github.com/wolkowyski/SquatGym), un fork del [repositorio original](https://github.com/badercain2/SquatGym) que conserva el historial de cada integrante. Se puede abrir en <https://badercain2.github.io/SquatGym/>.

## Diagramas

| Casos de uso del Alumno | Casos de uso del Encargado |
|---|---|
| ![Casos de uso del Alumno](diagramas/3-casos-de-uso-alumno.png) | ![Casos de uso del Encargado](diagramas/2-casos-de-uso-encargado.png) |
| **Clases de Realizar Pago con el patrón State** | **Vista de asignación (despliegue)** |
| ![Diagrama de clases con State](diagramas/9-clases-patron-state.png) | ![Diagrama de despliegue](diagramas/8-vista-de-asignacion.png) |

También están el [diagrama general de casos de uso](diagramas/1-casos-de-uso.png), el [de clases sin el patrón](diagramas/4-clases-realizar-pago.png), el de secuencia ([parte 1](diagramas/5-secuencia-realizar-pago-1.png) y [parte 2](diagramas/6-secuencia-realizar-pago-2.png)) y la [vista de módulos](diagramas/7-vista-de-modulos.png).

## Realizar Pago en la aplicación

Usuario de prueba **`socio`**, contraseña `squatgym`. El socio de la demo debe noviembre, así que entra con la cuenta en estado *Moroso, sin ingreso*.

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

### Paso a paso

| Paso del caso de uso | Dónde está |
|---|---|
| 1-2. El sistema muestra las opciones y el alumno elige *Realizar pago* | Menú del portal del socio ([`Layout.tsx`](../../frontend/src/Layout.tsx)) |
| 3. Actividades, precio y monto total | `GET /api/portal/account` y la pantalla *Resumen* ([`PortalPay.tsx`](../../frontend/src/pages/PortalPay.tsx)) |
| 4-7. Medios de pago y tarjeta de débito | Pantalla *Medio de pago*. QR y transferencia se ven pero están deshabilitados: por ahora se pagan en recepción |
| 8. El alumno ingresa los datos de la tarjeta | Mismo formulario. Los datos de la tarjeta no se guardan: solo los últimos 4 dígitos |
| 9-10. Confirmación del pago | Modal *Confirmá el pago* |
| 11-12. Envío a la entidad financiera y respuesta | `POST /api/portal/payments` → `FinancialEntity.charge()` ([`gateway.py`](../../backend/app/services/gateway.py)) |
| 12.a. Datos inválidos: corregirlos y volver al paso 8 | La entidad devuelve qué campos están mal; la API responde 422 y el formulario los marca |
| 12.b. Pago rechazado: volver al paso 5 | La API responde 402, se registra el intento en la auditoría (solo los últimos 4 dígitos) y se borra la tarjeta para elegir de nuevo |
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

![Ficha del socio en recepción: Moroso, sin ingreso](../capturas/ficha-socio-moroso.png)

## Decisiones al implementarlo

- **El estado no se guarda en la base: se calcula.** Cada vez que se carga una cuenta arranca en *Al día* y se ejecuta `verificarVencimiento()` hasta que el estado no cambia. Esto cumple el papel del control periódico del diseño sin un proceso programado. Además, el estado nunca queda desfasado de los pagos, por ejemplo después de anular uno (RSW 3.1.4).
- **El plazo de tolerancia es configurable** (`DEBT_GRACE_DAYS`) y vale **0 por defecto**. La ERS de 2025 pide bloquear el ingreso con cualquier cuota vencida (RSW 2.1.2), mientras que el diseño de 2026 deja ingresar al moroso durante un plazo. Con 0 se cumple la ERS; con, por ejemplo, `DEBT_GRACE_DAYS=15`, se ve el comportamiento del diseño: *Moroso* deja pasar con un aviso hasta la fecha límite.
- **Se pagan todas las cuotas vencidas juntas.** El diseño muestra el monto total; si la cuenta está al día no hay nada para pagar. Los pagos parciales o adelantados siguen siendo de recepción (RSW 3.1.1).
- **Dos pagos simultáneos no cobran dos veces la misma deuda.** La fila del socio se bloquea durante el pago (`SELECT … FOR UPDATE`); el segundo pedido espera y encuentra la deuda ya saldada ([`test_concurrency.py`](../../backend/tests/test_concurrency.py)).
- **Cuentas del portal.** Recepción da el acceso desde la ficha del socio (*Dar acceso al portal*): el usuario es el DNI y el sistema avisa que la clave es temporal hasta que el socio la cambia. Un socio solo ve su propia cuenta y sus comprobantes.
- **Arquitectura.** El diseño elige cliente-servidor de dos niveles con cliente liviano y capas dentro del servidor. La aplicación lo respeta. Presentación: las pantallas React, que el mismo servidor entrega al navegador. Aplicación: los `routers` de la API, que coordinan cada caso de uso y controlan los permisos por rol. Dominio: `services` y `models`. Servicios técnicos: la persistencia con SQLAlchemy, la integración con la entidad financiera y los PDF. En el deploy en la nube, la base corre en otro servicio (Neon) por una cuestión de hosting, no de diseño.

## Pruebas

- [`test_account_state.py`](../../backend/tests/test_account_state.py): transiciones del State (vencimiento, pago total, pago parcial, plazo de tolerancia) y los controles de la tarjeta de la entidad simulada.
- [`test_portal.py`](../../backend/tests/test_portal.py): el caso de uso completo por la API, con los caminos 12.a y 12.b, el comprobante y los permisos.
