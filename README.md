# Amazon ES Price Checker

Monitor de precios de Amazon España con UI web, historial/gráficas, Playwright y avisos por Telegram. Todo corre en Docker.

## Requisitos

- Docker + Docker Compose
- Bot de Telegram ([@BotFather](https://t.me/BotFather))

## Arranque rápido (local o servidor)

```bash
git clone https://github.com/TU_USUARIO/amazon-price-checker.git
cd amazon-price-checker
cp .env.example .env
# Edita TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID

docker compose up -d --build
```

Abre http://localhost:8002 (o `http://IP_DEL_SERVIDOR:8002`).

En Debian puedes usar el script:

```bash
chmod +x scripts/deploy-debian.sh
./scripts/deploy-debian.sh
```

## Telegram

1. Telegram → **@BotFather** → `/newbot` → copia el **token**.
2. Habla con tu bot (envía `hola`).
3. Abre `https://api.telegram.org/bot<TOKEN>/getUpdates` y copia el `chat.id`.
4. Pon ambos en `.env` y reinicia: `docker compose up -d`.

### Probar avisos

- **Buen descuento** = 500 €, **Chollo** = 450 € (por encima del precio actual ~429 €).
- Pulsa «Comprobar ahora» → recibirás ambos mensajes.
- En el siguiente check, si el precio no cambia, **no** vuelve a avisar.
- Si el precio cambia otra vez y sigue por debajo de los umbrales, avisa de nuevo.

## Umbrales

| Campo | Aviso cuando… |
|-------|----------------|
| **Buen descuento** | El precio **baja de** este valor (y el precio ha cambiado desde el último check) |
| **Chollo** | El precio **baja de** este valor (misma regla) |

Puedes recibir los dos mensajes a la vez si el precio está por debajo de ambos.

## Uso

1. Añade **nombre** + URL de `amazon.es` + umbrales opcionales.
2. Pulsa **Comprobar ahora** o espera al intervalo (1 h por defecto).
3. Gráfica de historial en el detalle del producto.

## Despliegue en Debian

```bash
# 1. Docker (si no lo tienes)
sudo apt update
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo usermod -aG docker $USER
# cierra sesión y vuelve a entrar

# 2. Clonar y arrancar
git clone https://github.com/TU_USUARIO/amazon-price-checker.git
cd amazon-price-checker
cp .env.example .env
nano .env
docker compose up -d --build

# 3. Firewall (opcional)
sudo ufw allow 8002/tcp
```

Actualizar en el servidor:

```bash
cd amazon-price-checker
git pull
docker compose up -d --build
```

## Variables de entorno

| Variable | Descripción |
|----------|-------------|
| `TELEGRAM_BOT_TOKEN` | Token del bot |
| `TELEGRAM_CHAT_ID` | Chat destino |
| `DATABASE_PATH` | Default `/data/prices.db` |
| `CHECK_INTERVAL_SECONDS` | Default `3600` |
| `PORT` | Default `8002` |

## CLI debug

```bash
docker compose run --rm app python -m amazon_price_checker.cli scrape "https://www.amazon.es/dp/B0GLNG2Z9Q"
docker compose run --rm app python -m amazon_price_checker.cli run
```

## Notas

- Amazon puede mostrar CAPTCHA; el check lo registra y no inventa precio.
- La UI no tiene autenticación: úsala en LAN/VPN o detrás de un reverse proxy.
