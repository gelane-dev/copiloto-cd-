"""Regras de negócio do Plano do Dia. Todo número mostrado ao gestor (ou à IA) nasce aqui.

Regras:
- Pendente = qualquer pedido não expedido.
- Fila de separação = pedidos `aguardando_separacao` ou `em_separacao`
  (`separado` e `conferido` já passaram pela separação e não consomem capacidade).
- Ordem da fila:
    1. pedidos cujo corte de hoje ainda não passou vêm antes dos de corte encerrado;
    2. prioridade máxima: prazo prometido para hoje (ou já vencido);
    3. horário de corte mais cedo;
    4. prazo prometido mais próximo;
    5. maior valor.
- Capacidade até o corte = pessoas × ritmo × horas restantes até o corte.
- Um pedido na posição k da fila está em risco se k > capacidade até o seu corte
  (ou seja, a equipe não chega nele antes do corte). Corte já encerrado = em risco.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

STATUS_FILA = ("aguardando_separacao", "em_separacao")


@dataclass
class PlanoDoDia:
    fila: pd.DataFrame
    indicadores: dict
    por_corte: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def em_risco(self) -> pd.DataFrame:
        return self.fila[self.fila["em_risco"]]


def _corte_hoje(horario: pd.Series, agora: datetime) -> pd.Series:
    hora = pd.to_datetime(horario, format="%H:%M")
    base = pd.Timestamp(agora.date())
    return base + pd.to_timedelta(hora.dt.hour, unit="h") + pd.to_timedelta(hora.dt.minute, unit="m")


def montar_fila(pedidos: pd.DataFrame, transportadoras: pd.DataFrame, agora: datetime) -> pd.DataFrame:
    """Devolve a fila de separação ordenada, com colunas de apoio."""
    hoje = pd.Timestamp(agora.date())
    fila = pedidos[pedidos["status"].isin(STATUS_FILA)].merge(
        transportadoras[["transportadora", "horario_corte"]], on="transportadora", how="left"
    )
    sem_corte = fila["horario_corte"].isna()
    if sem_corte.any():
        nomes = ", ".join(sorted(fila.loc[sem_corte, "transportadora"].astype(str).unique()))
        raise ValueError(f"Transportadora(s) sem horário de corte cadastrado: {nomes}")

    fila["corte"] = _corte_hoje(fila["horario_corte"], agora)
    fila["horas_ate_corte"] = ((fila["corte"] - pd.Timestamp(agora)).dt.total_seconds() / 3600).clip(lower=0)
    fila["corte_encerrado"] = fila["horas_ate_corte"] <= 0
    prazo = pd.to_datetime(fila["prazo_prometido"]).dt.normalize()
    fila["prioridade_maxima"] = prazo <= hoje
    fila["prazo_vencido"] = prazo < hoje

    fila = fila.sort_values(
        ["corte_encerrado", "prioridade_maxima", "corte", "prazo_prometido", "valor_total", "pedido_id"],
        ascending=[True, False, True, True, False, True],
        kind="mergesort",
    ).reset_index(drop=True)
    fila.insert(0, "posicao", range(1, len(fila) + 1))
    return fila


def calcular_plano(
    pedidos: pd.DataFrame,
    transportadoras: pd.DataFrame,
    pessoas: int,
    ritmo: float,
    agora: datetime,
) -> PlanoDoDia:
    if pessoas < 0 or ritmo < 0:
        raise ValueError("pessoas e ritmo não podem ser negativos")

    fila = montar_fila(pedidos, transportadoras, agora)
    capacidade_hora = pessoas * ritmo
    fila["capacidade_ate_corte"] = capacidade_hora * fila["horas_ate_corte"]
    fila["em_risco"] = fila["corte_encerrado"] | (fila["posicao"] > fila["capacidade_ate_corte"])

    pendentes = pedidos[pedidos["status"] != "expedido"]
    em_risco = fila[fila["em_risco"]]

    # Por corte: quantos pedidos de cada transportadora estão na fila e quantos em risco.
    por_corte = (
        fila.assign(valor_risco=fila["valor_total"].where(fila["em_risco"], 0.0))
        .groupby(["horario_corte", "transportadora"], as_index=False)
        .agg(
            pedidos_na_fila=("pedido_id", "count"),
            em_risco=("em_risco", "sum"),
            valor_em_risco=("valor_risco", "sum"),
            capacidade_ate_corte=("capacidade_ate_corte", "first"),
            corte_encerrado=("corte_encerrado", "first"),
        )
        .sort_values(["horario_corte", "transportadora"])
        .reset_index(drop=True)
    )
    por_corte["em_risco"] = por_corte["em_risco"].astype(int)

    indicadores = {
        "hora_referencia": agora.strftime("%H:%M"),
        "data_referencia": agora.strftime("%d/%m/%Y"),
        "pessoas_separacao": pessoas,
        "ritmo_pedidos_pessoa_hora": ritmo,
        "capacidade_por_hora": capacidade_hora,
        "total_pendentes": int(len(pendentes)),
        "pendentes_na_fila_separacao": int(len(fila)),
        "pendentes_ja_separados": int(len(pendentes) - len(fila)),
        "pedidos_em_risco": int(len(em_risco)),
        "valor_em_risco": float(em_risco["valor_total"].sum()),
        "pedidos_corte_encerrado": int(fila["corte_encerrado"].sum()),
        "pedidos_prioridade_maxima": int(fila["prioridade_maxima"].sum()),
        "pedidos_prazo_vencido": int(fila["prazo_vencido"].sum()),
        "prioridade_maxima_em_risco": int((fila["prioridade_maxima"] & fila["em_risco"]).sum()),
        "pessoas_necessarias_sem_risco": pessoas_necessarias(fila, ritmo),
        "proximo_corte": proximo_corte(transportadoras, agora),
    }
    return PlanoDoDia(fila=fila, indicadores=indicadores, por_corte=por_corte)


def pessoas_necessarias(fila: pd.DataFrame, ritmo: float) -> int | None:
    """Menor número de pessoas que zera o risco dos pedidos cujo corte ainda não passou.

    Para o pedido na posição k com h horas até o corte: pessoas × ritmo × h ≥ k.
    Retorna None se o ritmo for zero (impossível calcular).
    """
    abertos = fila[~fila["corte_encerrado"]]
    if abertos.empty:
        return 0
    if ritmo <= 0:
        return None
    necessidade = abertos["posicao"] / (ritmo * abertos["horas_ate_corte"])
    # Arredonda com folga numérica para evitar 12.000000001 -> 13.
    return int(math.ceil(round(necessidade.max(), 6)))


def proximo_corte(transportadoras: pd.DataFrame, agora: datetime) -> str | None:
    cortes = _corte_hoje(transportadoras["horario_corte"], agora)
    futuros = cortes[cortes > pd.Timestamp(agora)]
    return None if futuros.empty else futuros.min().strftime("%H:%M")
