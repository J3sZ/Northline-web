# Manual de Uso — Northline Auto Parts (`northlineautoparts.com`)

Guía operativa completa para **Socios (`SOCIO`)** y equipo administrativo sobre cómo funciona la tienda online, la carga de repuestos (individual y por Excel), el cálculo de precios (**USD calle → `$ REF BCV` → IVA 16% → Bs. / IGTF 3%**), el control de stock y los reportes de ventas.

---

## 1. ¿Cómo funciona la plataforma?

**Northline Auto Parts** une en un solo sistema (`https://northlineautoparts.com`):
1. **Tienda Online Pública (`/`, `/catalogo`, `/repuesto/<SKU>`):** donde tus clientes buscan piezas por nombre, vehículo, marca, categoría, **SKU de tienda**, **código OEM principal** o **códigos OEM alternativos**, ven precios en `$ REF BCV` + `16% IVA` + conversión en **Bs.** a tasa BCV, y envían su pedido por WhatsApp.
2. **Panel de Gestión (`/panel`):** espacio privado por usuario y rol donde cada **Socio** carga su propio inventario, ajusta stock, audita sus ventas e imprime reportes en PDF/HTML **únicamente de sus propios repuestos**, mientras **Owner / Administrador / Cajero** gestionan cobros, guías de envío, tasa BCV, brecha, IGTF y contabilidad.

---

## 2. Roles y cómo ingresa un Socio

| Rol | Qué puede hacer |
| --- | --- |
| **`OWNER` (Dueño)** | Control total del negocio, contabilidad, tasa BCV, brecha calle/BCV, IGTF, marcas/categorías, aportes/retiros de socios y creación de cuentas **`SOCIO`** y **`ADMINISTRADOR`**. Tiene su propio prefijo SKU (`OW01`, etc.). |
| **`SOCIO`** | Posee un **código único** (`S01`, `S02`, etc.). Crea y edita **solo sus repuestos** (con prefijo automático `S01-...`), carga/exporta su Excel e inventario PDF, revisa su Kardex, consulta las ventas donde salieron sus piezas e imprime sus reportes aislados. |
| **`ADMINISTRADOR`** | Gestiona inventario general, compras a proveedores, marcas/categorías, ventas POS/Web, guías de envío, egresos contables y cuentas `CLIENTE`/`CAJERO`. |
| **`CAJERO`** | Registra ventas mostrador (POS), confirma pagos mixtos (`USD`/`Bs`), descarga guías de envío PDF y despacha pedidos (sin acceso a costos ni contabilidad). |
| **`CLIENTE`** | Se registra desde la tienda pública (**no recibe código SKU de socio**), arma carrito, completa datos de envío y consulta sus pedidos. |
| **`DEV`** | Superusuario técnico del sistema. |

### Cómo inicia sesión un Socio
1. **El Owner** crea tu cuenta en **Panel → Usuarios y Roles** asignándote el rol **`SOCIO`** (el sistema te genera automáticamente tu **Código único**, por ejemplo `S01`).
2. Entra a `https://northlineautoparts.com`.
3. En la barra superior derecha, haz clic en **`Iniciar sesión`** e ingresa con tu **correo y contraseña**.
4. Al entrar verás el botón rojo **`Panel`** en el menú superior: haz clic para abrir tu panel (`/panel`).

---

## 3. Regla del Código SKU y Códigos OEM (Importante)

En Northline distinguimos claramente **dos tipos de códigos** para evitar conflictos entre socios que vendan el mismo repuesto:

1. **`Código de Socio` + `SKU identificador de tienda` (`S01-FRN-001`):**
   - Tu código (`S01`) se antepone **automáticamente** al SKU de tienda.
   - Si escribes `FRN-001` en el campo **SKU identificador de tienda**, el sistema guarda `S01-FRN-001`.
   - Si dejas el SKU vacío al crear un repuesto nuevo, se autogenera (`S01-NL0001`, `S01-NL0002`, etc.).
2. **`Código OEM del fabricante` (`58101-1WA35`) y `Códigos OEM alternativos (Opcional)`:**
   - Son los códigos originales y de cruce/equivalencia del repuesto (independientes de tu SKU).
   - Puedes poner varios alternativos separados por coma (ej. `58101-1WA30, D1543`).
   - Tanto clientes en la tienda como el equipo en `/panel` pueden buscar el repuesto por **SKU**, **OEM principal** o **OEM alternativo**.

---

## 4. Cómo funcionan los Precios, Brecha BCV, IVA 16% e IGTF 3%

El sistema maneja automáticamente la realidad cambiaria y fiscal venezolana:

1. **¿En qué moneda cargas tú tus precios?**
   - Tanto en **`Nuevo Repuesto` / `Editar`** como en la **Plantilla Excel (`* Precio Base en USD`)**, siempre escribes el precio real en **USD (Dólar de la calle)** y tu **Costo USD** real.
2. **¿Cómo calcula la página el precio público `$ REF BCV`?**
   - Administración fija en **Contabilidad** la **Tasa BCV vigente** (manual o sincronizada automáticamente cada 6 horas) y el **% de Brecha Dólar Calle vs BCV**.
   - **Fórmula en tienda:**  
     `Precio Base ($ REF BCV) = Precio USD (Calle) × (1 + % Brecha / 100)`  
     `Total en tienda = Precio Base ($ REF BCV) + 16% IVA`  
     `Total en Bolívares = Total con IVA ($ REF BCV) × Tasa BCV`
   - *Ejemplo:* si cargas un repuesto en **`$100.00 USD` (calle)** y hay **`20%` de brecha**, la web publica **`$120.00 REF BCV`** + **`16% IVA ($19.20)`** = **`$139.20 REF BCV`** (y su equivalente exacto en Bs. a tasa BCV).
3. **Regla del 3% IGTF por pago en divisa:**
   - Si el cliente paga en **Bolívares** (`Pago Móvil`, `Punto de Venta`, `Transferencia Bs`): está **exento de IGTF (0%)**.
   - Si el cliente paga en **Divisa** (`Efectivo USD`, `Zelle`, `Binance USDT`): el sistema cobra y registra contablemente **`+3% de IGTF`** en un asiento fiscal separado (`2.1.02 · IGTF 3% Cobrado / Por Pagar SENIAT`) para que nunca se mezcle con la ganancia comercial.

---

## 5. Pestañas de tu Panel de Socio (`/panel`)

Al entrar como `SOCIO`, arriba verás **4 pestañas**:

### A. `Resumen`
- Muestra tus KPIs propios en tiempo real:
  - **Mis Repuestos (SKUs)** y unidades totales en stock.
  - **Valor Venta Stock** y su **Costo**.
  - **Mis Ventas (USD)**, órdenes confirmadas con tus piezas y **Mi Utilidad Bruta**.
  - **Alertas de Reposición:** lista automática de tus repuestos cuyo stock está en o por debajo de tu **Alerta stock mínimo**.
- Botones rápidos: **`Imprimir Inventario`** e **`Imprimir Mis Ventas`**.

### B. `Mi Inventario`
Tiene dos vistas arriba a la izquierda: **`Mis Repuestos`** y **`Movimientos (Kardex)`**.

#### Cargar un repuesto individual (`Nuevo Repuesto`)
Haz clic en el botón rojo **`Nuevo Repuesto`** y llena:
- **SKU identificador de tienda:** opcional (si lo dejas vacío se autogenera con tu prefijo).
- **Código OEM del fabricante** y **Códigos OEM alternativos *(Opcional)***: para que los clientes encuentren la pieza por referencia exacta o cruce.
- **Nombre del repuesto \*** y **Compatibilidad / Modelos \*** *(ej. `Kia Rio / Hyundai Accent 1.6L 2016–2022`)*.
- **Marca \***, **Categoría \*** *(creadas por Owner/Admin)* y **Gama / Nivel** (`Premium`, `Estándar` o `Económica`).
- **Costo unitario (USD) \*** y **Precio de venta en USD (Dólar calle) \***: debajo verás una vista previa en vivo de cuánto mostrará en tienda (`$ REF BCV` + IVA + Bs.).
- **Stock inicial**, **Alerta stock mínimo** *(por defecto `3`)* y **Ubicación en almacén** *(ej. `Estante B-04`)*.
- **Imagen del repuesto *(Opcional)*:** puedes subir archivo de imagen o pegar ruta; si no subes nada, **queda sin imagen** (no coloca fotos genéricas falsas).
- Casilla **`Publicado en la tienda online`**: déjala marcada para que sea visible al público.

#### Ver detalle, editar o ajustar stock en la tabla
En la fila de cualquier repuesto:
- Haz clic en el **nombre del repuesto** o en **`Ver`** para abrir su ficha completa con datos técnicos, costos, precio `$ REF BCV + IVA 16% + Bs.` y enlace directo a la ficha pública.
- **`Editar`**: actualiza precios, compatibilidad, imagen o publicación.
- **`± Stock`**: registra entradas/ajustes manuales o mermas (`Ajuste Positivo`, `Ajuste Negativo / Merma`, `Carga Inicial`) dejando constancia en **`Movimientos (Kardex)`** con fecha, usuario y stock anterior/nuevo.

#### Carga y actualización masiva por Excel (`Plantilla Excel`, `Exportar Excel`, `Subir Excel`)
En **`Mi Inventario`** tienes 4 botones clave:
1. **`Plantilla Excel`:** descarga un `.xlsx` vacío y estructurado con **4 pestañas**:
   - **`Inventario`**: aquí cargas tus piezas desde la **fila 5** en adelante. Está dividida en 5 bloques por color:
     1. *Identificación*: `SKU Tienda (Opcional)`, `Código OEM Principal`, `OEM Alternativos (Opcional)`
     2. *Descripción y Clasificación*: `* Nombre del Repuesto`, `Compatibilidad / Modelos`, `* Marca` *(con menú desplegable)*, `* Categoría` *(con menú desplegable)*, `Gama / Nivel`
     3. *`3. COSTO Y PRECIO EN USD (DÓLAR CALLE)`*: `Costo (USD)` y **`* Precio Base en USD`** *(siempre en dólar calle)*
     4. *Stock, Almacén y Publicación*: `Stock Actual`, `Stock Mínimo`, `Ubicación`, `Publicado` (`SI`/`NO`)
     5. *Cálculo Automático (Solo Lectura)*: calcula automáticamente en Excel `Precio Base ($ REF BCV)`, `IVA 16% ($ REF BCV)`, `Total c/ IVA ($ REF BCV)` y `Total en Bs. (Tasa BCV)` *(no edites esta sección)*.
   - **`Resumen BCV e IVA`**: muestra la tasa BCV vigente, la brecha calle/BCV, el IVA y los totales proyectados del archivo.
   - **`Catálogo y Socios`**: lista exacta de marcas y categorías válidas.
   - **`Instrucciones`**: guía columna por columna indicando qué es obligatorio y qué es opcional.
2. **`Exportar Excel`:** descarga el mismo Excel pero **ya lleno con tus productos actuales**. Ideal para ajustar varios precios o cantidades de golpe en tu computadora.
3. **`Subir Excel`:** sube el archivo `.xlsx` modificado.
   - Si el SKU ya existe bajo tu cuenta, **actualiza** sus datos, precio y stock (registrando automáticamente el movimiento en el Kardex).
   - Si es un SKU nuevo (o dejaste el SKU vacío), **crea** los nuevos repuestos asignándote automáticamente tu prefijo de socio.
4. **`PDF`:** descarga un reporte PDF limpio con todo tu inventario y valuación.

### C. `Mis Ventas`
- Muestra todas las órdenes donde se haya vendido al menos un repuesto tuyo.
- **Privacidad y aislamiento:** aunque el cliente haya comprado en un mismo carrito una pieza tuya (`S01-...`) y otra de otro socio (`S02-...`) o de Casa Matriz, tú **únicamente ves tus propios repuestos y el subtotal de tus piezas**, nunca las ventas ni datos de piezas ajenas.
- Puedes buscar por N° de pedido/cliente y filtrar por estado (`Pendiente de Pago`, `Pagada / Confirmada`, `Despachada`, `Entregada`, `Anulada`) o canal (`Tienda Online / WhatsApp`, `Venta Mostrador (POS)`).
- Además, si Administración tiene activadas las notificaciones, recibirás correo / mensaje del bot de WhatsApp únicamente con tus SKUs vendidos al confirmarse una venta.

### D. `Reportes PDF`
- Permite seleccionar entre **`Reporte de Ventas`** *(filtrable por fechas `Desde` / `Hasta` y estado)* y **`Reporte de Inventario`**.
- Botones disponibles:
  - **`Actualizar Vista`**: previsualiza totales en USD (`$ REF BCV`), IVA 16%, IGTF divisas, conversión en Bs. y utilidad bruta.
  - **`Imprimir / Vista PDF`**: abre formato listo para imprimir o guardar como PDF desde el navegador.
  - **`Descargar .PDF`** *(en Reporte de Inventario)*: descarga directa del archivo `.pdf`.

---

## 6. Flujo de una Venta de Inicio a Fin (¿Qué pasa cuando un cliente compra?)

1. **Cliente en tienda (`/catalogo` o `/repuesto/<SKU>`):** agrega tus piezas al carrito.
2. **Formulario obligatorio en Carrito:** antes de confirmar por WhatsApp, el cliente debe llenar obligatoriamente:
   - `Razón Social`, `Cédula o RIF`, `Número de Teléfono`, `Agencia de envío` (**MRW** o **ZOOM**), `Número de Agencia` y `Dirección`.
3. **Pedido Web y Pausa del Carrito:**
   - Al presionar **`Confirmar pedido por WhatsApp`**, el sistema crea el pedido en estado **`Pendiente de Pago`** (`NL-2026-XXXXX`) sin descontar stock todavía, abre WhatsApp con el mensaje prearmado (número de orden, repuestos y monto total a cancelar con IVA), y **pausa el carrito del cliente**.
4. **Confirmación de Pago y Guía (Caja / Administración):**
   - Administración/Cajero descarga la **`Guía PDF`** con los datos de envío del cliente.
   - Al recibir el pago, lo confirma en **`Ventas y Pedidos`**:
     - Si pagó en **Bs.** (`Pago Móvil` / `Punto` / `Transferencia`), se valida tasa y número de referencia (**0% IGTF**).
     - Si pagó en **Divisa** (`Zelle` / `Efectivo USD` / `Binance`), se oculta tasa/referencia Bs. y se registra automáticamente el **`3% IGTF`**.
5. **Resultado automático:**
   - El stock se descuenta de tu inventario y queda trazado en tu **Kardex**.
   - La venta aparece en tu pestaña **`Mis Ventas`** y **`Reportes PDF`**.
   - El carrito del cliente se vacía automáticamente. *(Si el pedido se anula, el stock regresa intacto a tu inventario, se reversan los asientos contables y el cliente conserva su carrito para volver a intentar).*

---

## 7. Buenas prácticas recomendadas para Socios

- **Mantén el stock real:** si vendes una pieza por fuera de la tienda, ajústala enseguida con **`± Stock`** en `Mi Inventario` para evitar pedidos web sobre piezas agotadas.
- **Usa siempre dólar de la calle al cargar precios:** nunca sumes tú manualmente la brecha BCV ni el IVA al precio del repuesto, porque la tienda los suma automáticamente.
- **Incluye OEM alternativos y buena compatibilidad:** los compradores en Venezuela buscan mucho por equivalencias de Kia/Hyundai/Jeep/Dodge y por modelo/año exacto.
- **Respalda tus ajustes masivos:** descarga primero **`Exportar Excel`**, edita encima y vuelve a subir con **`Subir Excel`**.
