"""Bot de deacapoints.

Cada reacción con el emoji de deaca en un mensaje le da 1 deacapoint al autor.
Más reacciones, más puntos. Si alguien quita su reacción, se quita el punto.
Reaccionarte a vos mismo no cuenta, y las reacciones de bots tampoco.
"""

import logging
import os
import random
import time
from datetime import timedelta

import discord
from discord import app_commands
from dotenv import load_dotenv

from db import DeacaDB

load_dotenv()

# ---------------- configuración (archivo .env) ----------------

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = os.getenv("GUILD_ID")                     # opcional, hace que los comandos aparezcan al instante
DEACA_EMOJI = os.getenv("DEACA_EMOJI", "deaca")      # nombre o ID del emoji custom, o un emoji normal (🤡)
DB_PATH = os.getenv("DB_PATH", "data/deacapoints.db")
ANUNCIAR = os.getenv("ANUNCIAR", "si").lower() in ("si", "sí", "true", "1", "yes")
HITOS = sorted({int(x) for x in os.getenv("HITOS", "3,5,10,15,20,30,50").split(",") if x.strip()})

SEMANA = 7 * 24 * 3600
MES = 30 * 24 * 3600

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("deacapoints")

db = DeacaDB(DB_PATH)

# Para contar reacciones no hace falta leer el contenido de los mensajes,
# así que no pedimos el intent privilegiado de "message content".
intents = discord.Intents.default()
intents.message_content = False


def _limpiar(texto: str) -> str:
    return texto.strip().strip(":").replace("️", "")


def es_deaca(emoji: discord.PartialEmoji) -> bool:
    objetivo = _limpiar(DEACA_EMOJI)
    if emoji.id:  # emoji custom del server
        return objetivo in (str(emoji.id), emoji.name) or DEACA_EMOJI.strip() == str(emoji)
    return _limpiar(emoji.name or "") == objetivo


MENSAJES_HITO = {
    3: [
        "🤡 {user} ya lleva **3 deacapoints** con este mensaje. Va calentando.",
        "🤡 Tres personas coinciden: {user} dijo una diacachimba. **+3**.",
    ],
    5: [
        "🔥 **5 deacapoints**. {user}, ¿lo pensaste antes de mandarlo o salió solito?",
        "🔥 Cinco reacciones. {user} se está ganando su lugar en el salón de la fama.",
    ],
    10: [
        "🏆 **10 deacapoints** en un solo mensaje. Esto queda para la historia, {user}.",
        "🏆 Diez. DIEZ. {user}, el server entero te está viendo.",
    ],
}
MENSAJE_GENERICO = [
    "🚨 **{n} deacapoints** en un mensaje. {user} ya no tiene salvación.",
    "🚨 {n} reacciones y subiendo. Que alguien le quite el teléfono a {user}.",
]


def texto_hito(n: int, user_id: int) -> str:
    opciones = MENSAJES_HITO.get(n, MENSAJE_GENERICO)
    return random.choice(opciones).format(user=f"<@{user_id}>", n=n)


class DeacaBot(discord.Client):
    def __init__(self):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            log.info("Comandos sincronizados en el server %s", GUILD_ID)
        else:
            await self.tree.sync()
            log.info("Comandos sincronizados globalmente (pueden tardar en aparecer)")

    async def on_ready(self):
        log.info("Conectado como %s. Emoji de deaca: %s", self.user, DEACA_EMOJI)


bot = DeacaBot()


# ---------------- reacciones ----------------

@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if payload.guild_id is None or not es_deaca(payload.emoji):
        return
    if payload.member is not None and payload.member.bot:
        return

    author_id = payload.message_author_id
    if author_id is None:  # por si Discord no lo manda, lo buscamos
        try:
            canal = bot.get_channel(payload.channel_id) or await bot.fetch_channel(payload.channel_id)
            mensaje = await canal.fetch_message(payload.message_id)
            author_id = mensaje.author.id
        except discord.HTTPException:
            log.warning("No pude leer el mensaje %s", payload.message_id)
            return

    if author_id == payload.user_id or author_id == bot.user.id:
        return  # auto-deaca no cuenta, y el bot no compite

    nueva = db.agregar(payload.message_id, payload.user_id, author_id,
                       payload.guild_id, payload.channel_id)
    if not (nueva and ANUNCIAR):
        return

    n = db.reacciones_de_mensaje(payload.message_id)
    if n in HITOS and db.marcar_hito(payload.message_id, n):
        canal = bot.get_partial_messageable(payload.channel_id, guild_id=payload.guild_id)
        try:
            await canal.get_partial_message(payload.message_id).reply(
                texto_hito(n, author_id),
                mention_author=False,
                allowed_mentions=discord.AllowedMentions.none(),  # muestra el nombre sin hacer ping
            )
        except discord.HTTPException as e:
            log.warning("No pude anunciar el hito: %s", e)


@bot.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    if payload.guild_id is not None and es_deaca(payload.emoji):
        db.quitar(payload.message_id, payload.user_id)


@bot.event
async def on_raw_reaction_clear(payload: discord.RawReactionClearEvent):
    db.limpiar_mensaje(payload.message_id)


@bot.event
async def on_raw_reaction_clear_emoji(payload: discord.RawReactionClearEmojiEvent):
    if es_deaca(payload.emoji):
        db.limpiar_mensaje(payload.message_id)


# ---------------- comandos ----------------

PERIODOS = [
    app_commands.Choice(name="Últimos 7 días", value="semana"),
    app_commands.Choice(name="Últimos 30 días", value="mes"),
    app_commands.Choice(name="Desde siempre", value="siempre"),
]


def desde_periodo(valor: str):
    return {"semana": time.time() - SEMANA, "mes": time.time() - MES}.get(valor)


def nombre_periodo(valor: str) -> str:
    return {"semana": "últimos 7 días", "mes": "últimos 30 días"}.get(valor, "desde siempre")


@bot.tree.command(name="deacapoints", description="Mirá cuántos deacapoints tiene alguien")
@app_commands.describe(usuario="La persona (si lo dejás vacío, sos vos)")
@app_commands.guild_only()
async def cmd_deacapoints(interaction: discord.Interaction, usuario: discord.Member | None = None):
    persona = usuario or interaction.user
    total = db.puntos(interaction.guild_id, persona.id)
    semana = db.puntos(interaction.guild_id, persona.id, desde=time.time() - SEMANA)
    puesto = db.puesto(interaction.guild_id, persona.id)

    embed = discord.Embed(title=f"Deacapoints de {persona.display_name}", color=0xF5A623)
    embed.add_field(name="Total", value=f"**{total}**")
    embed.add_field(name="Últimos 7 días", value=str(semana))
    embed.add_field(name="Puesto", value=f"#{puesto}" if puesto else "Sin ranking todavía")
    if total == 0:
        embed.set_footer(text="Limpio. Por ahora.")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="deacatop", description="Ranking de los más diacachimbas del server")
@app_commands.describe(periodo="Qué periodo ver")
@app_commands.choices(periodo=PERIODOS)
@app_commands.guild_only()
async def cmd_deacatop(interaction: discord.Interaction, periodo: app_commands.Choice[str] | None = None):
    valor = periodo.value if periodo else "siempre"
    filas = db.ranking(interaction.guild_id, desde=desde_periodo(valor))
    if not filas:
        await interaction.response.send_message("Nadie tiene deacapoints en ese periodo. Raro.")
        return

    medallas = ["🥇", "🥈", "🥉"]
    lineas = [
        f"{medallas[i] if i < 3 else f'`#{i + 1}`'} <@{uid}> · **{pts}**"
        for i, (uid, pts) in enumerate(filas)
    ]
    embed = discord.Embed(
        title=f"🤡 Deacatop ({nombre_periodo(valor)})",
        description="\n".join(lineas),
        color=0xF5A623,
    )
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="diacachimba", description="El mensaje con más deacapoints del periodo")
@app_commands.describe(periodo="Qué periodo ver")
@app_commands.choices(periodo=PERIODOS)
@app_commands.guild_only()
async def cmd_diacachimba(interaction: discord.Interaction, periodo: app_commands.Choice[str] | None = None):
    valor = periodo.value if periodo else "semana"
    filas = db.top_mensajes(interaction.guild_id, desde=desde_periodo(valor))
    if not filas:
        await interaction.response.send_message("No hubo diacachimbas en ese periodo. Sospechoso.")
        return

    message_id, channel_id, author_id, n = filas[0]
    link = f"https://discord.com/channels/{interaction.guild_id}/{channel_id}/{message_id}"
    embed = discord.Embed(
        title=f"👑 La diacachimba ({nombre_periodo(valor)})",
        description=f"<@{author_id}> con **{n}** reacciones.\n[Ver el mensaje]({link})",
        color=0xF5A623,
    )
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="deaca-recalcular",
                  description="(Admin) Lee el historial de un canal y suma las reacciones de deaca viejas")
@app_commands.describe(canal="Canal a revisar", dias="Cuántos días hacia atrás (máx. 365)")
@app_commands.default_permissions(manage_guild=True)
@app_commands.guild_only()
async def cmd_recalcular(interaction: discord.Interaction, canal: discord.TextChannel,
                         dias: app_commands.Range[int, 1, 365] = 30):
    await interaction.response.defer(ephemeral=True, thinking=True)
    despues = discord.utils.utcnow() - timedelta(days=dias)
    revisados = nuevas = 0
    try:
        async for mensaje in canal.history(limit=None, after=despues):
            revisados += 1
            if mensaje.author.bot:
                continue
            for reaccion in mensaje.reactions:
                emoji = reaccion.emoji
                parcial = emoji if isinstance(emoji, discord.PartialEmoji) else (
                    discord.PartialEmoji(name=emoji) if isinstance(emoji, str)
                    else discord.PartialEmoji(name=emoji.name, id=emoji.id))
                if not es_deaca(parcial):
                    continue
                async for usuario in reaccion.users():
                    if usuario.bot or usuario.id == mensaje.author.id:
                        continue
                    if db.agregar(mensaje.id, usuario.id, mensaje.author.id, interaction.guild_id,
                                  canal.id, creado=mensaje.created_at.timestamp()):
                        nuevas += 1
    except discord.Forbidden:
        await interaction.followup.send(f"No tengo permiso para leer el historial de {canal.mention}.")
        return

    await interaction.followup.send(
        f"Listo. Revisé {revisados} mensajes de {canal.mention} y sumé **{nuevas}** deacapoints que faltaban."
    )


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Falta DISCORD_TOKEN en el archivo .env")
    bot.run(TOKEN, log_handler=None)
