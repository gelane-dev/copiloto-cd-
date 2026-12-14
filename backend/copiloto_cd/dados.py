"""Geração de dados simulados e leitura/validação dos CSVs de entrada."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import IO

import numpy as np
import pandas as pd

STATUS = [
    "aguardando_separacao",
    "em_separacao",
    "separado",
    "conferido",
    "expedido",
]

COLUNAS_PEDIDOS = [
    "pedido_id",
    "marca",
    "canal",
    "transportadora",
    "data_hora_pedido",
    "prazo_prometido",
    "status",
    "qtd_itens",
    "valor_total",
]
COLUNAS_TRANSPORTADORAS = ["transportadora", "horario_corte"]

# Nomes fictícios.
MARCAS = ["Maré Alta", "Vila Linho", "Bruma", "Casa Ocre", "Trama Urbana", "Lume Jeans"]
TRANSPORTADORAS = {
    "Ipê Express": "11:00",
    "Rota Aurora": "14:00",
    "Lince Log": "14:00",
    "Serra Lume Cargas": "16:00",
    "Vento Sul Cargas": "18:00",
}


def gerar_transportadoras() -> pd.DataFrame:
    return pd.DataFrame(
        {"transportadora": list(TRANSPORTADORAS), "horario_corte": list(TRANSPORTADORAS.values())}
    )


def gerar_pedidos(data_ref: date | None = None, n: int = 3000, seed: int = 42) -> pd.DataFrame:
    """Gera pedidos realistas dos últimos 3 dias em relação a `data_ref` (padrão: hoje).

    Pedidos mais antigos tendem a já estar expedidos; os de hoje, na fila.
    """
    data_ref = data_ref or date.today()
    rng = np.random.default_rng(seed)

    canal = rng.choice(["ecommerce", "loja", "atacado"], size=n, p=[0.75, 0.17, 0.08])
    marca = rng.choice(MARCAS, size=n, p=[0.24, 0.20, 0.17, 0.15, 0.14, 0.10])
    transportadora = rng.choice(
        list(TRANSPORTADORAS), size=n, p=[0.26, 0.20, 0.14, 0.24, 0.16]
    )

    # Pedido feito entre 3 dias atrás e hoje às 07:00 (início do turno),
    # com mais volume recente (a madrugada do e-commerce enche a fila do dia).
    dia = rng.choice([3, 2, 1, 0], size=n, p=[0.15, 0.20, 0.35, 0.30])
    seg_no_dia = np.where(dia == 0, rng.integers(0, 7 * 3600, size=n), rng.integers(0, 24 * 3600, size=n))
    data_hora = sorted(
        datetime.combine(data_ref - timedelta(days=int(d)), time(0, 0)) + timedelta(seconds=int(s))
        for d, s in zip(dia, seg_no_dia)
    )
    dias_atras = np.array([(data_ref - d.date()).days for d in data_hora])

    # Prazo: e-commerce 1-3 dias após o pedido; loja/atacado 2-5 dias.
    prazo_dias = np.where(
        canal == "ecommerce", rng.integers(1, 4, size=n), rng.integers(2, 6, size=n)
    )
    prazo = [d.date() + timedelta(days=int(p)) for d, p in zip(data_hora, prazo_dias)]

    # Status: quanto mais antigo, maior a chance de já ter saído.
    status = []
    for dias in dias_atras:
        if dias >= 2:
            p = [0.03, 0.01, 0.02, 0.02, 0.92]
        elif dias == 1:
            p = [0.40, 0.05, 0.10, 0.05, 0.40]
        else:
            p = [0.80, 0.08, 0.06, 0.04, 0.02]
        status.append(rng.choice(STATUS, p=p))

    qtd = np.where(
        canal == "ecommerce",
        rng.integers(1, 6, size=n),
        np.where(canal == "loja", rng.integers(20, 201, size=n), rng.integers(50, 501, size=n)),
    )
    preco_medio = rng.uniform(60, 260, size=n)
    valor = np.round(qtd * preco_medio, 2)

    df = pd.DataFrame(
        {
            "pedido_id": [f"PED-{100000 + i}" for i in range(n)],
            "marca": marca,
            "canal": canal,
            "transportadora": transportadora,
            "data_hora_pedido": pd.to_datetime(data_hora),
            "prazo_prometido": pd.to_datetime(prazo),
            "status": status,
            "qtd_itens": qtd,
            "valor_total": valor,
        }
    )
    return df


COLUNAS_PRODUTIVIDADE = ["data", "turno", "hora", "etapa", "volumes", "meta_por_hora", "pessoas"]

# etapa: (faixa de pessoas, meta por pessoa por hora)
_ETAPAS_SIM = {"separacao": ((7, 10), 15), "conferencia": ((4, 6), 30), "expedicao": ((3, 4), 45)}
_TURNOS_SIM = {"manha": 6, "tarde": 14, "noite": 22}


def gerar_produtividade(data_ref: date | None = None, dias: int = 7, seed: int = 7) -> pd.DataFrame:
    """Produtividade hora a hora dos `dias` dias anteriores a `data_ref`, 3 turnos de 8 horas.

    Padrões simulados: primeira hora mais lenta (aquecimento), queda na hora do intervalo
    e um incidente por turno (uma hora ruim numa etapa sorteada).
    """
    data_ref = data_ref or date.today()
    rng = np.random.default_rng(seed)
    linhas = []
    for d in range(dias, 0, -1):
        dia = data_ref - timedelta(days=d)
        for turno, inicio in _TURNOS_SIM.items():
            incidente = (rng.integers(0, 8), rng.choice(list(_ETAPAS_SIM)))
            equipe = {e: int(rng.integers(lo, hi + 1)) for e, ((lo, hi), _) in _ETAPAS_SIM.items()}
            for h in range(8):
                hora = (inicio + h) % 24
                for etapa, (_, meta_pessoa) in _ETAPAS_SIM.items():
                    pessoas = max(1, equipe[etapa] - (1 if rng.random() < 0.1 else 0))
                    meta = pessoas * meta_pessoa
                    fator = rng.normal(0.97, 0.07)
                    if h == 0:
                        fator *= 0.80
                    if h == 4:
                        fator *= 0.85
                    if (h, etapa) == incidente:
                        fator *= 0.55
                    linhas.append({
                        "data": dia.isoformat(), "turno": turno, "hora": f"{hora:02d}:00", "etapa": etapa,
                        "volumes": max(0, int(round(meta * fator))), "meta_por_hora": meta, "pessoas": pessoas,
                    })
    return pd.DataFrame(linhas)


def ler_produtividade(arquivo: str | IO) -> pd.DataFrame:
    return normalizar_produtividade(pd.read_csv(arquivo, dtype={"hora": str}))


def normalizar_produtividade(df: pd.DataFrame) -> pd.DataFrame:
    """Valida colunas e converte `hora` ("06:00" ou "6") para inteiro 0-23."""
    faltando = set(COLUNAS_PRODUTIVIDADE) - set(df.columns)
    if faltando:
        raise ValueError(f"produtividade.csv sem as colunas: {', '.join(sorted(faltando))}")
    df = df.copy()
    df["data"] = pd.to_datetime(df["data"]).dt.strftime("%Y-%m-%d")
    hora = df["hora"].astype(str).str.split(":").str[0]
    if not hora.str.fullmatch(r"\d{1,2}").all() or not hora.astype(int).between(0, 23).all():
        raise ValueError("hora deve estar no formato HH:MM (00:00 a 23:00)")
    df["hora"] = hora.astype(int)
    for col in ("volumes", "meta_por_hora", "pessoas"):
        df[col] = pd.to_numeric(df[col], errors="raise")
    return df


def ler_pedidos(arquivo: str | IO) -> pd.DataFrame:
    df = pd.read_csv(arquivo)
    faltando = set(COLUNAS_PEDIDOS) - set(df.columns)
    if faltando:
        raise ValueError(f"pedidos.csv sem as colunas: {', '.join(sorted(faltando))}")
    df["data_hora_pedido"] = pd.to_datetime(df["data_hora_pedido"])
    df["prazo_prometido"] = pd.to_datetime(df["prazo_prometido"])
    invalidos = set(df["status"].unique()) - set(STATUS)
    if invalidos:
        raise ValueError(f"status desconhecido(s) em pedidos.csv: {', '.join(sorted(invalidos))}")
    return df


def ler_transportadoras(arquivo: str | IO) -> pd.DataFrame:
    df = pd.read_csv(arquivo, dtype={"horario_corte": str})
    faltando = set(COLUNAS_TRANSPORTADORAS) - set(df.columns)
    if faltando:
        raise ValueError(f"transportadoras.csv sem as colunas: {', '.join(sorted(faltando))}")
    try:
        pd.to_datetime(df["horario_corte"], format="%H:%M")
    except ValueError as e:
        raise ValueError("horario_corte deve estar no formato HH:MM") from e
    return df
