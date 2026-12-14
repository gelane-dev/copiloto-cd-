"""Administra o banco: aplica as migrações e carrega os dados fictícios de exemplo.

Uso (rodar no seu computador, nunca no servidor da API):
    set DATABASE_URL_ADMIN=postgresql://...   (conexão de DONO do banco, do painel do Neon)
    python -m scripts.banco migrar
    python -m scripts.banco carregar-exemplo [--data 2026-12-14]

Segurança:
- Usa DATABASE_URL_ADMIN (dono), separada da DATABASE_URL da API (só leitura).
- A URL nunca é impressa; erros mostram só o tipo, sem host, usuário ou senha.
- Os dados carregados são fictícios e não têm dado pessoal.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from copiloto_cd import dados  # noqa: E402
from repositorio.postgres import _exigir_tls  # noqa: E402

MIGRACOES = Path(__file__).resolve().parents[2] / "database" / "migrations"


def _conectar() -> psycopg.Connection:
    url = os.environ.get("DATABASE_URL_ADMIN", "").strip()
    if not url:
        sys.exit("Defina DATABASE_URL_ADMIN com a conexão de dono do banco (painel do Neon > Connect).")
    try:
        return psycopg.connect(_exigir_tls(url), connect_timeout=15, application_name="copiloto-admin")
    except psycopg.Error as e:
        sys.exit(f"Não consegui conectar ao banco ({type(e).__name__}). Confira a URL e a rede.")


def migrar() -> None:
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS schema_migracoes (nome text PRIMARY KEY, aplicada_em timestamptz DEFAULT now())")
        cur.execute("SELECT nome FROM schema_migracoes")
        feitas = {r[0] for r in cur.fetchall()}
        for arq in sorted(MIGRACOES.glob("*.sql")):
            if arq.name in feitas:
                print(f"  já aplicada: {arq.name}")
                continue
            cur.execute(arq.read_text(encoding="utf-8"))
            cur.execute("INSERT INTO schema_migracoes (nome) VALUES (%s)", (arq.name,))
            print(f"  aplicada:    {arq.name}")
        conn.commit()


def carregar_exemplo(dia: date) -> None:
    pedidos = dados.gerar_pedidos(dia)
    transp = dados.gerar_transportadoras()
    prod = dados.gerar_produtividade(dia)
    with _conectar() as conn, conn.cursor() as cur:
        cur.execute("TRUNCATE pedidos, produtividade, transportadoras, operacao")
        cur.executemany("INSERT INTO transportadoras (nome, horario_corte) VALUES (%s, %s)",
                        list(transp.itertuples(index=False, name=None)))
        cur.executemany(
            "INSERT INTO pedidos (pedido_id, marca, canal, transportadora, data_hora_pedido, prazo_prometido, "
            "status, qtd_itens, valor_total) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            [(r.pedido_id, r.marca, r.canal, r.transportadora, r.data_hora_pedido.to_pydatetime(),
              r.prazo_prometido.date(), r.status, int(r.qtd_itens), float(r.valor_total))
             for r in pedidos.itertuples(index=False)])
        cur.executemany(
            "INSERT INTO produtividade (data, turno, hora, etapa, volumes, meta_por_hora, pessoas) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            [(r.data, r.turno, int(r.hora[:2]), r.etapa, int(r.volumes), int(r.meta_por_hora), int(r.pessoas))
             for r in prod.itertuples(index=False)])
        cur.execute("INSERT INTO operacao (id, data_referencia) VALUES (1, %s)", (dia,))
        conn.commit()
    print(f"  carregados: {len(pedidos)} pedidos, {len(transp)} transportadoras, {len(prod)} linhas de "
          f"produtividade; dia de referência {dia:%d/%m/%Y}.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="comando", required=True)
    sub.add_parser("migrar", help="aplica database/migrations/*.sql que ainda não foram aplicadas")
    c = sub.add_parser("carregar-exemplo", help="apaga e recarrega os dados fictícios")
    c.add_argument("--data", type=date.fromisoformat, default=date.today(), help="dia de referência (AAAA-MM-DD)")
    args = p.parse_args()
    migrar() if args.comando == "migrar" else carregar_exemplo(args.data)


if __name__ == "__main__":
    main()
