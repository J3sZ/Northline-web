# Northline Auto Parts (`northlineautoparts.com`)

Plataforma full-stack MVP para tienda online y gestión operativa (contabilidad, ventas, inventario multi-socio y roles) de repuestos automotrices en Venezuela (**Kia, Hyundai, Chrysler, Dodge y Jeep**, con expansión planificada hacia **GM, Ford y Mitsubishi**).

## Arquitectura del Proyecto

```text
northline web/
├── .venv/                  # Entorno virtual Python 3.11 + Django 5.2 + DRF
├── backend/                # Backend Django ERP + Tienda Online + Admin
│   ├── manage.py
│   ├── northline_core/     # Settings, CORS, Auth Token, Swagger (/api/docs/)
│   ├── accounts/           # Usuario custom + RBAC (6 roles) + partner_code único
│   ├── inventory/          # Marcas, Categorías, Repuestos (owner + prefijo SKU), Compras y Kardex
│   ├── accounting/         # Tasa USD/Bs, Cajas/Bancos, Plan de Cuentas, Libro Diario y P&L
│   ├── sales/              # Ventas POS/Web, Pagos Mixtos, Guías y Reportes por Socio (/api/reports/)
│   ├── storefront/         # API pública del catálogo, Checkout WhatsApp y comando seed_northline
│   ├── requirements.txt
│   └── .env.example
└── frontend/               # React 19 + Vite + Tailwind CSS v4 (proxy /api -> :8000)
    ├── public/images/      # Logo oficial + imágenes de estudio
    ├── src/
    │   ├── config/
    │   ├── context/        # Estado conectado al backend (/api/store/, /api/auth/) con respaldo local
    │   ├── data/           # Mock JSON de respaldo
    │   ├── services/
    │   ├── components/
    │   └── pages/
    └── .env.example
```

## Cómo ejecutar `manage.py`

Desde la carpeta `backend/`:
```powershell
cd backend
..\.venv\Scripts\python.exe manage.py runserver
```

O directamente desde la raíz (`northline web\`):
```powershell
.\.venv\Scripts\python.exe backend\manage.py runserver
```

## Roles del Sistema e Inventario Multi-Socio

| Rol | Permisos clave |
| --- | --- |
| `CLIENTE` | Navega tienda, se registra, genera pedidos Web/WhatsApp y consulta sus órdenes (`/api/store/my-orders/`) |
| `CAJERO` | Registra ventas POS, confirma pagos mixtos (USD/Bs) de pedidos web y despacha envíos; no ve costos ni contabilidad |
| `SOCIO` | Posee un `partner_code` único (ej. `S01`), carga/edita su propio inventario (con prefijo automático `S01-SKU`), audita sus órdenes y genera reportes de inventario y ventas **solo de sus productos** |
| `ADMINISTRADOR` | Gestión completa de inventario, compras a proveedores, ventas, egresos operativos y cuentas `CLIENTE`/`CAJERO` |
| `OWNER` | Control total de negocio + aportes/retiros de socios (`EQUITY_IN`/`EQUITY_OUT`) y asignación de roles internos |
| `DEV` | Superusuario técnico total y acceso completo a Django Admin y esquema API |

### Reportes por Socio (JSON y Versión Imprimible / PDF)

- Inventario del socio: `GET /api/reports/partner/inventory/` y `GET /api/reports/partner/inventory/print/`
- Ventas del socio: `GET /api/reports/partner/sales/` y `GET /api/reports/partner/sales/print/`
- Un usuario con rol `SOCIO` queda restringido estrictamente a sus propios productos (`owner = request.user`), incluso en pedidos mixtos que incluyan repuestos de otros socios.
- `ADMINISTRADOR`, `OWNER` y `DEV` pueden filtrar cualquier socio usando `?partner_code=S01` o `?owner_id=<id>`.

### Bot de WhatsApp y Notificaciones por Correo

Al registrarse un pedido web (`NEW_WEB_ORDER`), confirmarse un pago (`SALE_CONFIRMED`) o despacharse una guía (`SALE_SHIPPED`), Django programa las alertas vía `transaction.on_commit(...)` y guarda auditoría en `NotificationLog` (`/api/sales/notifications/`):

- **Correo**: usa consola en local y SMTP real al definir `DJANGO_EMAIL_HOST` en `backend/.env`.
- **Bot de WhatsApp (`NORTHLINE_WHATSAPP_PROVIDER`)**:
  - `CONSOLE`: registro en logs/base de datos sin envíos externos (por defecto).
  - `META_CLOUD`: WhatsApp Cloud API oficial de Meta.
  - `EVOLUTION`: Evolution API auto-hospedado en tu homelab.
  - `WEBHOOK`: cualquier bot propio (WAHA, Baileys, n8n).
- Cada `SOCIO` recibe únicamente el detalle de sus propios SKUs vendidos cuando `NORTHLINE_NOTIFY_PARTNER_ON_SALE=True`.

## Arranque Rápido (Desarrollo Local)

```powershell
cd backend
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py seed_northline
..\.venv\Scripts\python.exe manage.py runserver
```

- API Health: `http://127.0.0.1:8000/api/health/`
- Documentación interactiva Swagger: `http://127.0.0.1:8000/api/docs/`
- Django Admin: `http://127.0.0.1:8000/admin/`

**Cuentas demo creadas por `seed_northline`** (contraseña para todas: `Northline2026!`):
- `dev@northlineautoparts.com` (`DEV`)
- `owner@northlineautoparts.com` (`OWNER`)
- `admin@northlineautoparts.com` (`ADMINISTRADOR`)
- `socio@northlineautoparts.com` (`SOCIO`, `partner_code: S01`)
- `cajero@northlineautoparts.com` (`CAJERO`)
- `cliente@northlineautoparts.com` (`CLIENTE`)

## Panel Web de Administración y Socios (`/panel`)

Al iniciar sesión en la tienda web con una cuenta **`ADMINISTRADOR`**, **`OWNER`**, **`SOCIO`** o **`DEV`**, se habilita el botón **Panel** en el header y redirige a `/panel`:

- **`OWNER` / `ADMINISTRADOR` / `DEV`**: Resumen financiero, Inventario y Compras (alta/edición de repuestos, ajustes de stock, Kardex, proveedores), Ventas POS y pedidos Web (cobros mixtos USD/Bs, guías MRW/Zoom/Tealca, anulaciones), Contabilidad (cajas, tasa USD/Bs, asientos, aportes/retiros de socios para `OWNER`/`DEV`, bitácora del bot), Reportes imprimibles/PDF y gestión de Usuarios/Roles.
- **`SOCIO`**: Resumen de sus propios productos/ventas, carga y edición de su inventario con prefijo automático `<CODIGO_SOCIO>-SKU`, Kardex, historial de ventas propias y reportes imprimibles/PDF aislados.

## Manual de Uso para Socios

Consulta la guía operativa paso a paso para tus socios en [`MANUAL_SOCIOS.md`](MANUAL_SOCIOS.md) (acceso a `/panel`, prefijos SKU por socio, códigos OEM alternativos, carga masiva con Excel en USD calle, cálculo automático de `$ REF BCV + IVA 16% + IGTF 3%`, Kardex, ventas aisladas y reportes PDF).

## Despliegue en Homelab Ubuntu Server (Docker + PostgreSQL + Cloudflare Tunnel)

Consulta la guía paso a paso completa en [`DEPLOY_UBUNTU.md`](DEPLOY_UBUNTU.md) (incluye subida a GitHub, instalación en Ubuntu Server, configuración de Cloudflare Tunnel, creación de usuarios `OWNER`/`DEV`, migración opcional de `NLAP_db` y respaldos diarios con `cron`).

Resumen rápido en Ubuntu Server:
1. Copia `.env.docker.example` a `.env.docker` y coloca contraseñas reales (`POSTGRES_PASSWORD`, `DJANGO_SECRET_KEY`, `CLOUDFLARE_TUNNEL_TOKEN`).
2. Ejecuta el script automatizado de despliegue:
   ```bash
   chmod +x deploy/*.sh backend/entrypoint.sh
   ./deploy/deploy.sh
   ```
3. Crea tus usuarios reales (`OWNER` / `DEV`):
   ```bash
   docker compose --env-file .env.docker exec backend \
     python manage.py create_staff_user --email admin@northlineautoparts.com --role OWNER --name "Director"
   ```
4. Respaldos diarios de PostgreSQL + `/app/media`:
   ```bash
   ./deploy/backup_db.sh
   ```
