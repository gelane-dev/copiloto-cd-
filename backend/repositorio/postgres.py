"""Leitura do banco Postgres (Neon).

Segurança:
- A API conecta com um papel só de leitura (`copiloto_api`, ver database/migrations/002_papel_api.sql).
- Conexão sempre com TLS (`sslmode=require` é exigido aqui, não só confiado à URL).
- As consultas são fixas e não recebem texto do usuário; nada é montado por concatenação.
- O resultado fica em memória por alguns segundos para não consultar o banco a cada clique.
"""

from __future__ import annotations

import hashlib
import threading
import time
from datetime import date

import pandas as pd
import psycopg

from copiloto_cd import dados
from repositorio import DadosOperacao

SQL_OPERACAO = "SELECT data_referencia FROM operacao WHERE id = 1"
SQL_TRANSPORTADORAS = "SELECT nome AS transportadora, to_char(horario_corte, 'HH24:MI') AS horario_corte FROM transportadoras ORDER BY nome"
SQL_PEDIDOS = """
SELECT pedido_id, marca, canal, transportadora, data_hora_pedido, prazo_prometido, status,
       qtd_itens, valor_total::float8 AS valor_total
FROM pedidos
ORDER BY pedido_id
"""
SQL_PRODUTIVIDADE = """
SELECT to_char(data, 'YYYY-MM-DD') AS data, turno, hora, etapa, volumes, meta_por_hora, pessoas
FROM produtividade
ORDER BY data, turno, hora, etapa
"""


class ErroBanco(RuntimeError):
    """O banco não respondeu ou não tem os dados esperados (mensagem sem detalhes internos)."""


def _exigir_tls(url: str) -> str:
    if "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    elif "sslmode=disable" in url or "sslmode=allow" in url or "sslmode=prefer" in url:
        raise ErroBanco("a conexão com o banco precisa usar TLS (sslmode=require)")
    return url


class FontePostgres:
    def __init__(self, url: str, segundos_cache: int = 60):
        self._url = _exigir_tls(url)
        self._segundos = segundos_cache
        self._cache: tuple[float, DadosOperacao] | None = None
        self._trava = threading.Lock()

    def carregar(self) -> DadosOperacao:
        with self._trava:
            if self._cache and time.monotonic() - self._cache[0] < self._segundos:
                return self._cache[1]
            dados_op = self._ler()
            self._cache = (time.monotonic(), dados_op)
            return dados_op

    def _ler(self) -> DadosOperacao:
        try:
            with psycopg.connect(self._url, connect_timeout=10, application_name="copiloto-api") as conn:
                conn.read_only = True
                with conn.cursor() as cur:
                    # Limite de tempo garantido pela própria API (vale também atrás do pooler do Neon,
                    # e não depende de ALTER ROLE, que o dono do banco nem sempre pode fazer).
                    cur.execute("SET LOCAL statement_timeout = '10s'")
                    cur.execute(SQL_OPERACAO)
                    linha = cur.fetchone()
                    if not linha:
                        raise ErroBanco("o banco ainda não tem a data de referência (rode a carga de exemplo)")
                    data_ref: date = linha[0]
                    transportadoras = _df(cur, SQL_TRANSPORTADORAS)
                    pedidos = _df(cur, SQL_PEDIDOS)
                    produtividade = _df(cur, SQL_PRODUTIVIDADE)
        except psycopg.Error as e:
            # Não repassa a mensagem do driver: ela pode conter host, usuário ou trechos de SQL.
            raise ErroBanco(f"falha ao ler o banco ({type(e).__name__})") from e

        pedidos["data_hora_pedido"] = pd.to_datetime(pedidos["data_hora_pedido"])
        pedidos["prazo_prometido"] = pd.to_datetime(pedidos["prazo_prometido"])
        h = hashlib.sha256(str(data_ref).encode())
        for df in (pedidos, transportadoras, produtividade):
            h.update(pd.util.hash_pandas_object(df, index=False).values.tobytes())
        return DadosOperacao(
            data_referencia=data_ref,
            pedidos=pedidos,
            transportadoras=transportadoras,
            produtividade=dados.normalizar_produtividade(produtividade),
            origem="banco",
            versao="banco-" + h.hexdigest()[:16],
        )


def _df(cur: psycopg.Cursor, sql: str) -> pd.DataFrame:
    cur.execute(sql)
    colunas = [c.name for c in cur.description]
    return pd.DataFrame(cur.fetchall(), columns=colunas)
