# 🤡 Bot de Deacapoints

Cada vez que alguien reacciona con el emoji de deaca a un mensaje, el autor gana 1 deacapoint. Más reacciones, más puntos. Si quitan la reacción, el punto se va.

Reglas que ya trae:

- Reaccionarte a vos mismo no cuenta.
- Las reacciones de bots no cuentan.
- Una persona solo puede dar 1 punto por mensaje (aunque ponga y quite la reacción mil veces).
- Si borran el mensaje, los puntos se quedan. Borrar la evidencia no te salva.
- Cuando un mensaje llega a 3, 5, 10, 15, 20, 30 o 50 reacciones, el bot lo anuncia respondiendo al mensaje (muestra el nombre sin hacer ping).

## Comandos

| Comando | Qué hace |
|---|---|
| `/deacapoints [usuario]` | Total, puntos de los últimos 7 días y puesto en el ranking |
| `/deacatop [periodo]` | Top 10 (últimos 7 días, 30 días o desde siempre) |
| `/diacachimba [periodo]` | El mensaje con más reacciones, con link para ir a verlo |
| `/deaca-recalcular canal dias` | Solo admins. Lee el historial de un canal y suma las reacciones de deaca que ya existían antes del bot |

---

## Paso 1. Crear el bot en Discord

1. Entrá a https://discord.com/developers/applications y dale **New Application**. Ponele nombre (ej. "Deacabot").
2. En el menú de la izquierda, **Bot**:
   - Dale **Reset Token** y copiá el token. Ese token es la contraseña del bot: no lo compartás ni lo subás a GitHub.
   - No hace falta activar ninguno de los "Privileged Gateway Intents". El bot solo cuenta reacciones, no lee lo que escriben.
3. En **OAuth2 > URL Generator**:
   - Scopes: `bot` y `applications.commands`
   - Permisos: View Channels, Send Messages, Send Messages in Threads, Embed Links, Read Message History
   - Abrí el link que genera y agregá el bot a tu server.

   (Atajo: este link ya trae esos permisos, solo cambiá `TU_CLIENT_ID` por el Application ID que sale en General Information:
   `https://discord.com/oauth2/authorize?client_id=TU_CLIENT_ID&scope=bot+applications.commands&permissions=274877991936`)

4. Subí el emoji `:deaca:` al server si todavía no existe (Ajustes del server > Emoji).

## Paso 2. Probarlo en tu compu

Necesitás Python 3.10 o más nuevo.

```bash
cd deacapoints
python -m venv .venv
# Windows:      .venv\Scripts\activate
# Mac / Linux:  source .venv/bin/activate
pip install -r requirements.txt
```

Copiá `.env.example` como `.env` y llenalo:

- `DISCORD_TOKEN`: el token del paso 1.
- `GUILD_ID`: activá el modo desarrollador en Discord (Ajustes > Avanzado), clic derecho a tu server > Copiar ID del servidor.
- `DEACA_EMOJI`: si el emoji se llama `deaca`, dejalo así. Si hay varios emojis con nombres parecidos, mejor usá la forma completa: escribí `\:deaca:` en cualquier chat de Discord, mandalo, y te sale algo como `<:deaca:123456789012345678>`. Pegá eso.

Correlo:

```bash
python bot.py
```

Si sale `Conectado como Deacabot#1234`, ya está vivo. Probá reaccionar con :deaca: a un mensaje de otra persona y después `/deacapoints`.

Si ya venían usando el emoji antes del bot, corré `/deaca-recalcular` en los canales principales para recuperar esos puntos.

## Paso 3. Subirlo a GitHub

GitHub sirve para guardar el código y para que el hosting lo descargue de ahí. Lo que **no** hace es mantener el bot encendido (GitHub Actions corta los procesos largos y tiene minutos limitados).

1. Creá un repo nuevo (puede ser privado).
2. Subí todos los archivos **menos** `.env` y la carpeta `data/`. El `.gitignore` ya los excluye si usás git.

## Paso 4. Dejarlo en línea 24/7

Revisé las opciones gratis en diciembre de 2026. Estas cambian seguido, así que confirmá las condiciones al registrarte.

**Opción A: bot-hosting.net (la más fácil, sin tarjeta)**
Plan gratis con 256 MB de RAM y un cuarto de CPU, más que suficiente para este bot. Te logueás con Discord, conectás el repo de GitHub o subís un zip, y ponés las variables del `.env` en el panel. La trampa: hay que entrar a renovar el plan gratis cada 4 días. Si se te olvida, el bot se apaga.

**Opción B: Google Cloud, máquina e2-micro (la más estable, pero más técnica)**
Google regala una máquina virtual pequeña todo el mes en algunas regiones de EE. UU. Pide tarjeta para verificar identidad, y cuando termina la prueba de 90 días hay que pasar la cuenta a "pago" para no perder la máquina (no cobra si te quedás dentro de los límites gratis, pero ponele una alerta de presupuesto por si acaso). No hay que renovar nada, pero tenés que manejar un poco de Linux: instalar Python, copiar el código y dejarlo corriendo como servicio. Si elegís esta, te armo los comandos paso a paso.

**Lo que NO recomiendo**: GitHub Actions (no es para esto), y servicios que "duermen" la app cuando no recibe visitas web, porque un bot de Discord nunca recibe visitas y se queda dormido.

### Ojo con la base de datos

Los puntos se guardan en `data/deacapoints.db`. En las dos opciones de arriba ese archivo se conserva. Si algún día cambiás a un hosting donde los archivos se borran en cada reinicio, los puntos se pierden. Si eso pasa, `/deaca-recalcular` los reconstruye leyendo el historial del canal (mientras las reacciones sigan ahí). De vez en cuando descargá una copia del archivo `.db`, no está de más.

## Cambiar cosas

- **Los mensajes de los anuncios** están al inicio de `bot.py` en `MENSAJES_HITO`. Agregá frases a tu gusto.
- **En qué números anuncia**: `HITOS` en el `.env`.
- **Apagar los anuncios**: `ANUNCIAR=no`.
