"""Base de datos de deacapoints (SQLite).

Cada fila de `reacciones` es una reacción válida: una persona que le dio el
emoji de deaca al mensaje de otra. Los puntos de alguien son simplemente
cuántas reacciones válidas tienen sus mensajes, así que quitar una reacción
quita el punto y no hay forma de que los números se desincronicen.
"""

import sqlite3
import time
from pathlib import Path


class DeacaDB:
    def __init__(self, path: str = "deacapoints.db"):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS reacciones (
                message_id  INTEGER NOT NULL,
                reactor_id  INTEGER NOT NULL,
                author_id   INTEGER NOT NULL,
                guild_id    INTEGER NOT NULL,
                channel_id  INTEGER NOT NULL,
                creado      REAL    NOT NULL,
                PRIMARY KEY (message_id, reactor_id)
            );
            CREATE INDEX IF NOT EXISTS idx_autor ON reacciones (guild_id, author_id);
            CREATE INDEX IF NOT EXISTS idx_fecha ON reacciones (guild_id, creado);

            -- Hitos ya anunciados, para no repetir el aviso si alguien
            -- quita y vuelve a poner su reacción.
            CREATE TABLE IF NOT EXISTS hitos (
                message_id INTEGER NOT NULL,
                hito       INTEGER NOT NULL,
                PRIMARY KEY (message_id, hito)
            );
            """
        )
        self.conn.commit()

    # ---------- escribir ----------

    def agregar(self, message_id, reactor_id, author_id, guild_id, channel_id, creado=None) -> bool:
        """Registra una reacción. Devuelve True si era nueva."""
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO reacciones VALUES (?, ?, ?, ?, ?, ?)",
            (message_id, reactor_id, author_id, guild_id, channel_id, creado or time.time()),
        )
        self.conn.commit()
        return cur.rowcount == 1

    def quitar(self, message_id, reactor_id):
        """Quita una reacción. Devuelve el author_id si existía, si no None."""
        row = self.conn.execute(
            "SELECT author_id FROM reacciones WHERE message_id=? AND reactor_id=?",
            (message_id, reactor_id),
        ).fetchone()
        if row is None:
            return None
        self.conn.execute(
            "DELETE FROM reacciones WHERE message_id=? AND reactor_id=?",
            (message_id, reactor_id),
        )
        self.conn.commit()
        return row[0]

    def limpiar_mensaje(self, message_id):
        """Borra todas las reacciones de un mensaje (cuando un mod las limpia)."""
        self.conn.execute("DELETE FROM reacciones WHERE message_id=?", (message_id,))
        self.conn.commit()

    def marcar_hito(self, message_id, hito) -> bool:
        """Devuelve True si el hito no se había anunciado antes."""
        cur = self.conn.execute("INSERT OR IGNORE INTO hitos VALUES (?, ?)", (message_id, hito))
        self.conn.commit()
        return cur.rowcount == 1

    # ---------- leer ----------

    def reacciones_de_mensaje(self, message_id) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM reacciones WHERE message_id=?", (message_id,)
        ).fetchone()[0]

    def puntos(self, guild_id, user_id, desde=None) -> int:
        sql = "SELECT COUNT(*) FROM reacciones WHERE guild_id=? AND author_id=?"
        args = [guild_id, user_id]
        if desde:
            sql += " AND creado >= ?"
            args.append(desde)
        return self.conn.execute(sql, args).fetchone()[0]

    def puesto(self, guild_id, user_id):
        """Posición en el ranking histórico (1 = el más diacachimba). None si no tiene puntos."""
        mios = self.puntos(guild_id, user_id)
        if mios == 0:
            return None
        arriba = self.conn.execute(
            """SELECT COUNT(*) FROM (
                   SELECT author_id, COUNT(*) c FROM reacciones
                   WHERE guild_id=? GROUP BY author_id HAVING c > ?
               )""",
            (guild_id, mios),
        ).fetchone()[0]
        return arriba + 1

    def ranking(self, guild_id, desde=None, limite=10):
        sql = "SELECT author_id, COUNT(*) c FROM reacciones WHERE guild_id=?"
        args = [guild_id]
        if desde:
            sql += " AND creado >= ?"
            args.append(desde)
        sql += " GROUP BY author_id ORDER BY c DESC LIMIT ?"
        args.append(limite)
        return self.conn.execute(sql, args).fetchall()

    def top_mensajes(self, guild_id, desde=None, limite=1):
        """Los mensajes con más reacciones (cuenta reacciones hechas desde `desde`)."""
        sql = """SELECT message_id, channel_id, author_id, COUNT(*) c
                 FROM reacciones WHERE guild_id=?"""
        args = [guild_id]
        if desde:
            sql += " AND creado >= ?"
            args.append(desde)
        sql += " GROUP BY message_id ORDER BY c DESC, MIN(creado) ASC LIMIT ?"
        args.append(limite)
        return self.conn.execute(sql, args).fetchall()
