# Deploy Northline Auto Parts en Ubuntu Server (Solo Docker + Cloudflare Tunnel)

Repositorio: `https://github.com/J3sZ/Northline-web`

> **Nota sobre la base de datos:** No necesitas instalar PostgreSQL en Ubuntu. El archivo `docker-compose.yml` levanta automáticamente su propio contenedor **PostgreSQL 16 (`northline_db`)** con almacenamiento persistente, migraciones automáticas y estructura inicial (marcas, categorías, cajas en `$0.00` y plan de cuentas con IVA 16% + IGTF 3%).

---

## 1. En tu PC Windows (subir el código a GitHub)

Abre PowerShell dentro de `C:\Users\theom\OneDrive\Desktop\northline web` y pega:

```powershell
git init
git branch -M main
git add .
git status
git commit -m "Northline Auto Parts listo para homelab Ubuntu"
git remote add origin https://github.com/J3sZ/Northline-web.git
git push -u origin main
```

*(Si el repo en GitHub ya tenía un `README` inicial y te pide sincronizar antes del push, ejecuta: `git pull origin main --allow-unrelated-histories; git push -u origin main`.)*

---

## 2. En tu Ubuntu Server (clonar, generar claves y configurar `.env.docker`)

Como ya tienes **Docker** instalado, solo asegúrate de tener `git` y `curl`, clona el repo en `/opt/northline` y genera tus claves reales automáticamente:

```bash
sudo apt update && sudo apt install -y git curl ca-certificates
sudo mkdir -p /opt/northline && sudo chown "$USER:$USER" /opt/northline
git clone https://github.com/J3sZ/Northline-web.git /opt/northline
cd /opt/northline
chmod +x deploy/*.sh backend/entrypoint.sh

cp .env.docker.example .env.docker
sed -i "s|CAMBIA_ESTA_CLAVE_POSTGRES_SEGURA|$(openssl rand -hex 20)|g" .env.docker
sed -i "s|CAMBIA_ESTA_CLAVE_SECRETA_ALEATORIA_DE_64_CARACTERES|$(openssl rand -hex 32)|g" .env.docker
```

*(Opcional si tu usuario aún requiere `sudo` para Docker y quieres evitarlo: `sudo usermod -aG docker "$USER" && newgrp docker`.)*

---

## 3. Conectar tu dominio `northlineautoparts.com` con Cloudflare Tunnel

1. En **Cloudflare Dashboard → Zero Trust → Networks → Tunnels → Create a tunnel → Cloudflared**:
   - Nombra el túnel (ej. `northline-homelab`) y copia tu **Token** (`eyJh...`).
2. Pega el token dentro de `.env.docker` en la línea `CLOUDFLARE_TUNNEL_TOKEN=`:
   ```bash
   nano /opt/northline/.env.docker
   ```
   *(En este mismo archivo puedes llenar luego tus credenciales SMTP de correo y Bot de WhatsApp si deseas activar notificaciones reales.)*
3. En **Public Hostname** del túnel en Cloudflare, crea estas dos rutas:
   - `northlineautoparts.com` → **Service Type:** `HTTP` → **URL:** `web:80`
   - `www.northlineautoparts.com` → **Service Type:** `HTTP` → **URL:** `web:80`
4. En **Cloudflare → SSL/TLS → Overview**, deja el cifrado en modo **Full**.

---

## 4. Construir y arrancar todo (`PostgreSQL + Django + Nginx + Tunnel`)

```bash
cd /opt/northline
./deploy/deploy.sh
```

Verifica que los contenedores estén corriendo y saludables:

```bash
docker compose --env-file .env.docker --profile tunnel ps
curl -s http://127.0.0.1:8080/api/health/
```

---

## 5. Crear tus cuentas reales (`OWNER` y `DEV`)

Cuando termine de levantar, crea tu cuenta dueña (`OWNER`) y la técnica (`DEV`) en la base de datos nueva dentro de Docker:

```bash
cd /opt/northline
docker compose --env-file .env.docker exec backend \
  python manage.py create_staff_user \
  --email tu_correo@northlineautoparts.com \
  --role OWNER \
  --name "Director Northline" \
  --phone "+584248113203"

docker compose --env-file .env.docker exec backend \
  python manage.py create_staff_user \
  --email dev@northlineautoparts.com \
  --role DEV \
  --name "Dev Northline"
```

Ya con eso entras a `https://northlineautoparts.com`, inicias sesión con tu correo `OWNER` y gestionas inventario, Excel, tasa BCV, brecha, IGTF 3% y socios desde `/panel`.

---

## 6. Comandos útiles del día a día en Ubuntu

```bash
# Ver logs en vivo
cd /opt/northline && docker compose --env-file .env.docker logs -f backend web

# Actualizar tras subir cambios a GitHub
cd /opt/northline && ./deploy/deploy.sh

# Respaldo manual de PostgreSQL + imágenes
cd /opt/northline && ./deploy/backup_db.sh

# Programar respaldo automático diario a las 2:00 AM
(crontab -l 2>/dev/null; echo "0 2 * * * /opt/northline/deploy/backup_db.sh >> /opt/northline/backups/cron.log 2>&1") | crontab -
```
