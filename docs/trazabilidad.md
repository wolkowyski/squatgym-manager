# Matriz de trazabilidad: ERS 2025 → código → pruebas

Cada requisito de software (RSW) de la [ERS](tpi-2025) aparece con dónde se implementa y qué prueba lo verifica.

**Estado:**
- ✅ implementado
- 🟡 implementado en parte, o con una simplificación que se aclara en la fila
- ⛔ fuera de alcance

**Rutas:**
- **API:** prefijo `/api`, en [`backend/app/routers`](../backend/app/routers). La documentación interactiva está en `/docs`.
- **Pruebas:** en [`backend/tests`](../backend/tests). `test_api` es [test_api.py](../backend/tests/test_api.py), `test_fees` es [test_fees.py](../backend/tests/test_fees.py) y `test_concurrency` es [test_concurrency.py](../backend/tests/test_concurrency.py). Los casos límite (medianoche, permisos cruzados, datos inválidos, stock en cero) están en [test_edge_cases.py](../backend/tests/test_edge_cases.py).

## RU1: Gestión de socios

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 1.1.1 | Registrar socio con campos obligatorios | ✅ | `POST /members`, pantalla *Socios → Nuevo socio* | `test_rsw_1_1_1_and_1_1_2_…` |
| 1.1.2 | Validar datos, DNI no duplicado, certificado vigente | ✅ | Validación Pydantic + DNI único (409); el certificado se controla en cada ingreso | `test_rsw_1_1_1_and_1_1_2_…`, `test_expired_certificate_blocks` |
| 1.1.3 | Editar con historial de auditoría | ✅ | `PATCH /members/{id}` guarda el antes y el después de cada campo | `test_rsw_1_1_3_changes_are_audited` |
| 1.1.4 | Acceso desde las dos sucursales e historial de búsquedas | ✅ | Base única; cada búsqueda queda en auditoría (`search`) | `test_rsw_1_1_4_search_from_any_branch_is_logged` |
| 1.1.5 | Al registrar asistencia, indicar si tiene todo en orden | ✅ | `services/access.py`: bloqueos y avisos (datos incompletos) | `test_access_allowed_with_warnings` |
| 1.1.6 | Adjuntar y ver documentos | ✅ | `POST/GET/DELETE /members/{id}/documents` (PDF, JPG o PNG, hasta 5 MB) | `test_rsw_1_1_6_documents` |
| 1.1.7 | Copias de seguridad periódicas | 🟡 | Se documenta `pg_dump` en el README; con Neon, la base tiene restauración a un momento dado. No hay un job propio | No |

## RU2 y RU15: Asistencia y control de ingreso

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 2.1.1 | Marcar asistencia por fecha, horario y actividad | ✅ | `POST /checkins` (socios) y `POST /workdays` (personal) | `test_rsw_2_1_2_…`, `test_rsw_5_1_5_…` |
| 2.1.2 | Validar cuota al día y certificado vigente | ✅ | `services/fees.py`, `services/account.py` (estado de la cuenta) y `services/access.py` | `test_fees`, `test_rsw_2_1_2_up_to_date_member_can_enter` |
| 2.1.3 | Alertar y bloquear el ingreso | ✅ | Pantalla *Ingreso* en rojo con los motivos; el intento bloqueado se guarda | `test_rsw_2_1_3_debtor_is_blocked_…` |
| 2.1.4 | Historial filtrado por fechas, actividad o sucursal | ✅ | `GET /checkins?since&until&branch_id&activity_id` | `test_rsw_2_1_3_…` |
| 2.1.5 | Reportes de asistencia en PDF y Excel | ✅ | `GET /reports/attendance` con `format=pdf` o `format=csv` | `test_rsw_8_1_3_every_report_exports_…` |
| 2.1.6 | Auditar registros y consultas de asistencia | ✅ | Acciones `checkin` y `checkin_blocked` | `test_rnf_1_5_…` |
| 15.1.1 | Asesor: cronograma de la sala y horarios | ✅ | *Clases* (vista semanal por sucursal) | No |
| 15.1.2 | Asesor: asistencia de socios y personal en su turno | ✅ | Rol `advisor` con `checkins.write` y `workdays.write` | `test_rnf_1_6_roles_restrict_functions` |
| 15.1.3 | Asesor: registrar y consultar incidencias | ✅ | `POST /incidents`, *Máquinas → Reportar incidencia* | `test_rsw_7_1_2_incident_and_resolution` |

## RU3: Pagos y cuotas

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 3.1.1 | Registrar pagos con monto, fecha y período | ✅ | `POST /payments`; un pago válido por período (índice único parcial) | `test_rsw_3_1_1_…`, `test_double_submit_of_the_same_payment` |
| 3.1.2 | Estado de cuenta: pagos, pendientes y vencimientos | ✅ | `GET /members/{id}/account`, ficha del socio | `test_rsw_3_1_1_payment_and_3_1_2_statement` |
| RI 3.1.2 | Recargo de los meses vencidos | ✅ | `amount_for` en `services/fees.py`, con el porcentaje de `LATE_FEE_PERCENT`. La entrevista pide un recargo y no dice de cuánto: en la demo es del 10 % y, sin configurar, no hay | `test_a_late_month_is_charged_with_its_surcharge` |
| 3.1.3 | Alertas de cuotas por vencer o impagas | ✅ | `sync_alerts`: avisos diarios por sucursal | `test_rsw_11_1_1_alerts_are_created_once_per_day` |
| 3.1.4 | Corregir pagos con historial | ✅ | Anulación con motivo (solo encargado o gerencia) y nuevo registro | `test_rsw_3_1_4_void_keeps_history_…` |
| 3.1.5 | Comprobantes y reportes financieros | ✅ | `GET /payments/{id}/receipt` (PDF); informes de pagos y morosos | `test_rsw_3_1_5_receipt_pdf` |
| 3.1.6 | Auditar acciones de pagos | ✅ | Acciones `create` y `void` sobre `payment` | `test_rnf_1_5_critical_actions_are_audited` |

## RU4 y RU14: Clases y actividades

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 4.1.1 | Programar clases con horario, profesor y espacio | ✅ | `POST /classes` con repetición semanal; controla que no se superpongan el espacio ni el profesor | `test_rsw_4_1_1_…` |
| 4.1.2 | Cronograma por día o semana, filtrable | ✅ | `GET /classes?since&until&branch_id&teacher_id`, vista semanal | `test_rsw_14_1_2_…` |
| 4.1.3 | Asistencia de socios a cada clase | ✅ | `PUT /classes/{id}/attendance`; también por ingreso con clase | `test_rsw_14_1_2_…` |
| 4.1.4 | Modificar o cancelar notificando a los afectados | ✅ | *Cambiar horario o cupo* y *Cancelar clase*: aviso al personal y mensaje a los inscriptos | `test_rsw_4_1_4_cancel_notifies_…` |
| 4.1.5 | Historial de clases realizadas y canceladas | ✅ | Estados `scheduled`, `done` y `cancelled`; informe de clases | `test_rsw_8_1_3_…` |
| 4.1.6 | Reasignar clases y notificar | ✅ | `PATCH /classes/{id}` con `teacher_id`: aviso a los dos profesores y a los inscriptos. La lista marca a los que ya dan clase a esa hora | `test_who_can_take_a_class_when_its_teacher_is_missing` |
| 14.1.1 | Profesor: su cronograma | ✅ | `GET /classes?mine=true`, inicio del profesor | `test_rsw_14_1_2_…` |
| 14.1.2 | Profesor: tomar asistencia | ✅ | Solo de sus propias clases (403 en las de otros) | `test_rsw_14_1_2_…` |
| 14.1.3 | Profesor: reportes de sus actividades | 🟡 | Ve inscriptos y asistencia de cada clase; el informe de clases es para gerencia y encargados | No |

## RU5: Personal y turnos

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 5.1.1 | Datos, horarios, roles y asignaciones | ✅ | `POST/PATCH /employees`, `PUT /employees/{id}/shifts` | `test_rsw_5_1_4_…` |
| 5.1.2 | Historial de asistencia y actividades | ✅ | `GET /workdays`, clases por profesor | `test_rsw_5_1_5_…` |
| 5.1.3 | Actualizar con registro de cambios | ✅ | Auditoría de `employee` | No |
| 5.1.4 | Cambios de turno con aviso | ✅ | Notificación al empleado | `test_rsw_5_1_4_shift_change_notifies_…` |
| 5.1.5 | Jornadas trabajadas para la liquidación | ✅ | `POST /workdays`, marcado de salida y horas | `test_rsw_5_1_5_work_days_and_hours` |
| 5.1.6 | Reportes de asistencia y desempeño | ✅ | `GET /reports/staff` | `test_rsw_8_1_3_…` |

## RU6: Inventario, stock y mercadería

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 6.1.1 | Productos, precios, stock y vencimiento | ✅ | `/products`, `/stock`, `POST /stock/purchases` | `test_new_units_do_not_keep_the_expiry_date_…` |
| 6.1.2 | Ventas internas | ✅ | `POST /stock/sales`, pantalla *Vender* | `test_rsw_6_1_2_sale_updates_stock` |
| 6.1.3 | Actualizar el stock automáticamente | ✅ | En la misma transacción, con `SELECT … FOR UPDATE` | `test_two_sales_of_the_last_unit` |
| 6.1.4 | Transferencias entre sucursales | ✅ | `POST /stock/transfers` (origen, destino y responsable) | `test_rsw_6_1_4_transfer_between_branches` |
| 6.1.5 | Alertas de vencimiento y stock bajo | ✅ | `GET /stock?only_alerts=true` + avisos | `test_rsw_6_1_5_stock_alerts` |
| 6.1.6 | Historial de movimientos y ventas | ✅ | `GET /stock/movements` y `GET /stock/sales` | `test_sales_of_the_day_by_shift_and_method` |
| 6.1.7 | Reportes de ventas, stock y transferencias | ✅ | `GET /reports/sales` y `/reports/transfers` | `test_rsw_8_1_3_…` |

## RU7: Máquinas y equipos

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 7.1.1 | Registrar equipos | ✅ | `POST /machines` | No |
| 7.1.2 | Incidencias, reparaciones y service | ✅ | `/incidents`, `/maintenances` | `test_rsw_7_1_2_incident_and_resolution` |
| 7.1.3 | Alertas: incidencias recurrentes, service y garantía | ✅ | `sync_alerts` (3 incidencias en 90 días, service a 7 días, garantía a 30 días) | `test_rsw_7_1_3_…` |
| 7.1.4 | Notas técnicas | ✅ | `PATCH /machines/{id}` | No |
| 7.1.5 | Historial de mantenimiento y garantía | ✅ | `GET /machines/{id}` | `test_rsw_7_1_2_…` |
| 7.1.6 | Reportes de inventario y mantenimiento | ✅ | `GET /reports/machines` | `test_rsw_8_1_3_…` |

## RU8 y RU13: Informes y supervisión general

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 8.1.1 | Informes de asistencia, pagos, actividades, equipos, ventas y personal | ✅ | `GET /reports/{tipo}`: 9 informes | `test_rsw_8_1_3_…` |
| 8.1.2 | Personalizables por fecha, sucursal, actividad | ✅ | Parámetros `since`, `until`, `branch_id` y `activity_id` | `test_rsw_8_1_3_…` |
| 8.1.3 | Exportar a PDF y Excel | ✅ | `format=pdf` y `format=csv` (CSV con `;` y BOM, se abre en Excel) | `test_rsw_8_1_3_…` |
| 8.1.4 | Generación automática periódica | ⛔ | Requiere un programador de tareas; queda como mejora | No |
| 8.1.5 | Tendencias de compra y transferencias | ✅ | `GET /reports/purchase_trends` y `/reports/transfers` | `test_rsw_8_1_3_…` |
| 13.1.1 | Panel consolidado con indicadores | ✅ | `GET /reports/dashboard`: tabla comparativa y gráficos | `test_rsw_13_1_1_dashboard_compares_branches` |
| 13.1.2 | Exportar reportes estratégicos | ✅ | Los mismos informes, en PDF y CSV | `test_rsw_8_1_3_…` |
| 13.1.3 | Filtrar y comparar sucursales y períodos | ✅ | Gerencia ve las dos sucursales y elige el período; cada cifra dice cuánto cambió contra el período anterior. El encargado ve la suya | `test_rsw_13_1_1_…` |

## RU9 y RU11: Comunicación y notificaciones

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 9.1.1 | Mensajes internos por WhatsApp o correo | 🟡 | `POST /messages` a grupos (socios, morosos, profesores…). **El envío está simulado:** queda en la bandeja con sus destinatarios | `test_rsw_9_1_1_…` |
| 9.1.2 | Programar y difundir notificaciones | 🟡 | La difusión sí; la programación no | No |
| 9.1.3 | Registrar las comunicaciones | ✅ | `GET /messages` | `test_rsw_9_1_1_…` |
| 9.1.4 / 11.1.3 | Preferencias de notificación | ✅ | `PUT /auth/preferences` (en el sistema o por correo) | `test_change_password_and_preferences` |
| 11.1.1 | Alertas automáticas (cuotas, inasistencias, equipos, vencimientos, clases) | ✅ | `services/notifications.py`; un aviso por día y por tema | `test_rsw_11_1_1_…` |
| 11.1.2 | Visibles en el sistema y por correo | 🟡 | En el sistema sí; la copia por correo es simulada | No |
| 11.1.4 | Registrar las notificaciones | ✅ | Tabla `notifications` con lecturas por usuario | `test_rsw_11_1_1_…` |

## RU10: Roles, permisos y supervisión

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 10.1.1 | Crear, modificar y desactivar usuarios con rol | ✅ | `/users` (el encargado no puede crear ni modificar cuentas de gerencia) | `test_rsw_10_1_1_users_and_10_1_5_…` |
| 10.1.2 | Restringir según el rol | ✅ | [`permissions.py`](../backend/app/permissions.py) en la API y en el menú | `test_rnf_1_6_roles_restrict_functions` |
| 10.1.3 | Supervisar tareas y dejar constancia | ✅ | `/tasks`: asignar, completar y supervisar con observación | `test_rsw_10_1_3_task_supervision` |
| 10.1.4 | Auditar la gestión de usuarios | ✅ | Acciones sobre `user` | No |
| 10.1.5 | Recuperar y cambiar contraseñas | ✅ | Cambio propio y blanqueo con contraseña temporal; los dos cierran las sesiones abiertas | `test_rsw_10_1_1_…`, `test_change_password_and_preferences` |

## RU12: Automatización y formularios digitales

| RSW | Requisito | Estado | Implementación | Prueba |
|---|---|---|---|---|
| 12.1.1 | Reportes y alertas de vencimientos automáticos | 🟡 | Las alertas sí; los reportes programados no (ver 8.1.4) | `test_rsw_11_1_1_…` |
| 12.1.2 – 12.1.4 | Formularios digitales con firma electrónica | ⛔ | Fuera de alcance: requiere un proveedor de firma | No |

## Diseño 2026: CU Realizar Pago (actor Alumno)

No son requisitos de la ERS de 2025: vienen de los [TPI de Diseño de Sistemas](diseno-2026) de 2026. Los pasos son los de la descripción del caso de uso.

| Parte del diseño | Estado | Implementación | Prueba |
|---|---|---|---|
| Pasos 1 a 3: actividades, precio y monto total | ✅ | `GET /portal/account`, pantallas *Mi estado de cuenta* y *Realizar pago* | `test_consultar_estado_de_cuenta` |
| Pasos 4 a 14: medio de pago, tarjeta, confirmación, entidad financiera, registro y comprobante | ✅ | `POST /portal/payments`, `GET /portal/payments/{id}/receipt` | `test_realizar_pago_puts_the_account_al_dia` |
| 12.a: la entidad informa datos de tarjeta inválidos | ✅ | `SimulatedFinancialEntity.charge` devuelve los campos con error; la API responde 422 | `test_12a_…`, `test_the_entity_reports_invalid_data_and_rejected_cards` |
| 12.b: pago rechazado | ✅ | 402, nada se registra y el intento queda en la auditoría con los últimos 4 dígitos | `test_12b_…` |
| Medios QR y transferencia | 🟡 | Se muestran deshabilitados: se pagan en recepción | No |
| Patrón State: `Cuenta`, `EstadoCuenta`, `AlDia`, `Moroso` | ✅ | `services/account.py` | `test_account_state` |
| `permiteIngreso()` en el control de ingreso | ✅ | `services/access.py` usa el estado de la cuenta | `test_within_grace_days_a_member_in_arrears_comes_in` |
| Un pago en línea a la vez por socio | ✅ | Bloqueo de la fila del socio | `test_two_online_payments_of_the_same_debt` |
| Entidad financiera real | ⛔ | Simulada; otra integración solo necesita implementar `FinancialEntity.charge` | No |

## Diseño 2026: los demás casos de uso del Encargado y del Alumno

| Caso de uso (TPI 2) | Estado | Implementación | Prueba |
|---|---|---|---|
| Alumno: Consultar Plan Contratado | ✅ | `GET /portal/plan`, *Mi plan* | `test_consultar_plan_contratado` |
| Alumno: Consultar Cronograma de Clases | ✅ | `GET /portal/classes?week_of=`, *Cronograma* | `test_consultar_cronograma_…` |
| Alumno: Consultar Historial de Asistencia | ✅ | `GET /portal/attendance`, *Mi asistencia* | `test_consultar_historial_de_asistencia` |
| Alumno: Consultar Notificaciones «extend» Configurar preferencias | ✅ | `/notifications` y `/auth/preferences`; avisos al socio en `sync_alerts` y al cancelar o cambiar una clase | `test_consultar_notificaciones_of_the_member` |
| Alumno: Completar Declaración Jurada de Salud | ✅ | `GET/POST /portal/health-declaration`; ficha del socio (*Salud*) y aviso en el ingreso | `test_declaracion_jurada_…`, `test_entry_control_warns_…` |
| Encargado: Controlar Asistencia de Profesores (3.1.7) | ✅ | `POST /workdays/{id}/confirm`, `PATCH /workdays/{id}` (auditado) | `test_confirmar_o_corregir_jornadas` |
| Encargado: Registrar Novedades (3.1.9) | ✅ | `GET/POST /logbook`, *Novedades*; avisa a recepción | `test_registrar_novedad_…` |
| Encargado: Generar Pedido de Reposición (3.1.10b) | ✅ | `/restock/suggestions`, `/restock/orders`, recibir y cancelar | `test_restock_…`, `test_receiving_the_same_restock_order_twice` |

## Diseño 2026: TPI 1 y prototipo

| Función | Estado | Implementación | Prueba |
|---|---|---|---|
| Informe "Cantidad de ventas por sucursal" (layout y Warnier) | ✅ | `GET /reports/sales_by_branch` (JSON, CSV y PDF con subtotales) | `test_sales_by_branch_groups_and_adds_up` |
| Informe "Listado de las clases de un mes" (layout y Warnier) | ✅ | `GET /reports/monthly_classes` | `test_monthly_classes_counts_the_classes_given` |
| Promociones y cupones en el kiosco | ✅ | `/coupons`, `coupon_code` en `POST /stock/sales`; el descuento se reparte entre las líneas | `test_coupons.py` |
| Planes familiares y precios diferenciados por actividad | ⛔ | La cuota es la de la actividad del socio | No |
| Catálogo de ejercicios y planificación de clases (prototipo del profesor) | ✅ | `/exercises`, `/plans`, `PUT /classes/{id}/plan` | `test_plans.py` |
| Detectar diferencias entre el stock registrado y el real | ✅ | `POST /stock/counts`, *Stock → Contar*: corrige las unidades y avisa a los encargados | `test_a_count_fixes_the_stock_and_tells_the_managers` |
| Historial de ventas por turno o por día, y medio de pago | ✅ | `GET /stock/sales`, *Kiosco y stock → Ventas*, con el total de cada medio para cerrar la caja | `test_sales_of_the_day_by_shift_and_method` |
| Mis tareas del día: anotar, editar y borrar las propias | ✅ | `POST`, `PATCH` y `DELETE /tasks` | `test_everybody_writes_down_their_own_tasks` |
| Catálogo de clases: actividades y precios | ✅ | `POST` y `PUT /activities`, *Clases → Actividades y precios* | `test_managers_keep_the_catalogue_of_activities` |
| Mi perfil: teléfono y correo propios | ✅ | `PUT /auth/profile`, *Mi cuenta* | `test_an_employee_updates_their_own_contact` |
| Inasistencias frecuentes de alumnos | ✅ | `GET /members?estado=ausentes`, *Socios → No vienen*: activos sin ingresos en 30 días | `test_absent_members_are_the_ones_who_stopped_coming` |
| Gestión de notificaciones: por estado y por tema, y crear una | ✅ | *Avisos* y *Mensajes → Sistema*, que llega a la campana de cada destinatario. La prioridad no se carga: lo urgente se ve por el tema | `test_a_message_inside_the_system_reaches_its_readers` |
| Modificar un cupón y buscar en el inventario por tipo y nombre | ✅ | *Cupones → Cambiar* y los filtros de *Stock* | No |
| Portada pública: actividades, precios, días y sucursales | ✅ | `GET /gym`, `Cover.tsx`. Los números son los del día, no los de ejemplo del prototipo | `test_the_cover_says_what_the_gym_offers_without_signing_in` |
| Fotos de las clases y de los productos | ✅ | `PUT` y `DELETE /activities/{id}/picture` y `/products/{id}/picture`, hasta 3 MB. Sin foto, cada uno tiene su dibujo | `test_cover_and_pictures.py` |
| El diseño del prototipo | ✅ | Tema *HexaCode*: `looks.css` y `hexacode.css` | `frontend/tests/pages.mjs` |
| Eliminar un producto | ⛔ | Un producto con ventas no se borra, porque es parte del historial | No |
| Preguntas frecuentes, contacto y privacidad | ✅ | *Ayuda*, con las preguntas de cada rol | No |

## Entrevistas de 2025

Lo que contaron los dueños y no llegó a ser un requisito de la ERS.

| Pedido | Estado | Implementación | Prueba |
|---|---|---|---|
| Ver qué clases se llenan y cuáles tienen menos demanda, con un mínimo de cinco personas | ✅ | Panel de gestión, *Demanda de las clases* | `test_the_fullest_classes_and_the_ones_with_less_demand` |
| Saber qué profesores están libres en un horario para reasignar una clase | ✅ | `GET /teachers?class_id=` | `test_who_can_take_a_class_when_its_teacher_is_missing` |
| Baja automática a los seis meses de inactividad | ⛔ | Se avisa quiénes no vienen; la baja la decide una persona, porque corta la deuda | No |
| Enviar rutinas por SMS | ⛔ | Los mensajes van por WhatsApp o correo, y están simulados | No |

## Agregados en la implementación

No los pide ningún trabajo: se sumaron porque resuelven algo de todos los días con los mismos datos y las mismas reglas.

| Función | Implementación | Prueba |
|---|---|---|
| Carnet del socio con código de barras: el lector de recepción escribe el DNI en el control de ingreso | `Barcode.tsx`, *Mi estado de cuenta* | Se leyó con un lector en tres tamaños de pantalla |
| El socio se anota en una clase, o deja su lugar, desde el portal | `POST` y `DELETE /portal/classes/{id}/enrollment` | `test_the_member_takes_and_leaves_a_place_in_a_class` |
| Cobrar la cuota desde la pantalla de ingreso y volver a controlar | `EntryCheck.tsx` | No |
| Los últimos doce meses, uno por uno, en la ficha y en el portal | `last_months` en `services/fees.py` | `test_the_last_months_one_by_one` |
| A qué hora viene la gente | `GET /reports/dashboard`, `hourly_checkins` | No |
| Buscar un socio o una pantalla con Ctrl+K | `Search.tsx` | No |
| Seis temas más, cada uno claro y oscuro: el original es *Hierro*, y *Petróleo* toma los colores del prototipo del grupo | `looks.css`, `Looks.tsx` | `frontend/tests/pages.mjs` |

## Requisitos no funcionales

| RNF | Requisito | Estado | Cómo se cumple |
|---|---|---|---|
| 1.1 | Privacidad y acceso controlado | ✅ | Login obligatorio, permisos por rol, contraseñas con Argon2 |
| 1.2 | Funcionar en las computadoras actuales | ✅ | Aplicación web: solo hace falta un navegador |
| 1.3 | Exportar en CSV o PDF | ✅ | Informes, comprobantes |
| 1.4 | Usuarios concurrentes sin perder integridad | ✅ | Bloqueos de fila, índice único parcial y transacciones; probado con hilos (`test_concurrency`) |
| 1.5 | Auditoría de acciones críticas | ✅ | Tabla `audit_log` y pantalla *Auditoría* |
| 1.6 | Roles y permisos | ✅ | Seis roles del personal y el socio (solo el portal); matriz en `permissions.py` |
| 1.7 | Tecnologías modernas, SQL, framework robusto | ✅ | FastAPI + SQLAlchemy + PostgreSQL + Alembic; React + TypeScript |
| 1.8 | HTTPS | ✅ | Lo provee el hosting (Render); la app confía en los encabezados del proxy |
| 1.9 | Interfaz intuitiva | ✅ | Pantallas por rol, mensajes de error claros en español. La CI abre cada pantalla con cada rol, en computadora y teléfono, y revisa que entre y se lea (`frontend/tests/pages.mjs`) |
| 1.10 | Disponibilidad 99 % de 7 a 23 h | 🟡 | Depende del hosting; la demo gratuita de Render se suspende sin uso |
| 1.11 | Autenticación y sesiones seguras | ✅ | JWT con vencimiento; con una contraseña temporal solo se puede cambiarla; después de cinco intentos fallidos hay que esperar (`test_access.py`) |
