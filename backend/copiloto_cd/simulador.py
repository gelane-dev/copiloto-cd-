"""Simulador "E se" do Plano do Dia.

Não tem regra própria: roda `regras.calcular_plano` duas vezes (cenário informado e cenário
ajustado) e compara os resultados.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from . import regras
from .formato import fmt_brl_curto, fmt_int, fmt_num, fmt_sinal

AJUSTE_MIN, AJUSTE_MAX = -5, 5


@dataclass
class Comparacao:
    antes: regras.PlanoDoDia
    depois: regras.PlanoDoDia
    pessoas_antes: int
    pessoas_depois: int
    ritmo_antes: float
    ritmo_depois: float
    por_corte: pd.DataFrame

    @property
    def risco_antes(self) -> int:
        return self.antes.indicadores["pedidos_em_risco"]

    @property
    def risco_depois(self) -> int:
        return self.depois.indicadores["pedidos_em_risco"]

    @property
    def dif_pedidos(self) -> int:
        """Negativo = menos pedidos em risco no cenário ajustado."""
        return self.risco_depois - self.risco_antes

    @property
    def dif_valor(self) -> float:
        return self.depois.indicadores["valor_em_risco"] - self.antes.indicadores["valor_em_risco"]

    @property
    def frase(self) -> str:
        return frase_comparacao(self)


def comparar(
    pedidos: pd.DataFrame,
    transportadoras: pd.DataFrame,
    pessoas: int,
    ritmo: float,
    agora: datetime,
    ajuste_pessoas: int = 0,
    ritmo_simulado: float | None = None,
) -> Comparacao:
    if not AJUSTE_MIN <= ajuste_pessoas <= AJUSTE_MAX:
        raise ValueError(f"o ajuste de pessoas deve ficar entre {AJUSTE_MIN} e {fmt_sinal(AJUSTE_MAX)}")
    ritmo_depois = ritmo if ritmo_simulado is None else ritmo_simulado
    if ritmo_depois < 0:
        raise ValueError("o ritmo simulado não pode ser negativo")
    pessoas_depois = max(0, pessoas + ajuste_pessoas)

    antes = regras.calcular_plano(pedidos, transportadoras, pessoas, ritmo, agora)
    depois = regras.calcular_plano(pedidos, transportadoras, pessoas_depois, ritmo_depois, agora)

    chave = ["horario_corte", "transportadora"]
    a = antes.por_corte[chave + ["pedidos_na_fila", "em_risco", "valor_em_risco"]]
    d = depois.por_corte[chave + ["em_risco", "valor_em_risco"]]
    por_corte = a.merge(d, on=chave, suffixes=("_antes", "_depois"))
    por_corte["dif_em_risco"] = por_corte["em_risco_depois"] - por_corte["em_risco_antes"]
    por_corte["dif_valor"] = por_corte["valor_em_risco_depois"] - por_corte["valor_em_risco_antes"]

    return Comparacao(antes, depois, pessoas, pessoas_depois, ritmo, ritmo_depois, por_corte)


def _descricao_ajuste(c: Comparacao) -> str:
    partes = []
    if c.pessoas_depois != c.pessoas_antes:
        dif = c.pessoas_depois - c.pessoas_antes
        partes.append(f"{fmt_sinal(dif)} {'pessoa' if abs(dif) == 1 else 'pessoas'}")
    if c.ritmo_depois != c.ritmo_antes:
        partes.append(f"ritmo de {fmt_num(c.ritmo_depois)} pedidos/pessoa/hora")
    return " e ".join(partes)


def frase_comparacao(c: Comparacao) -> str:
    ajuste = _descricao_ajuste(c)
    if not ajuste:
        return (f"Cenário atual: {fmt_int(c.risco_antes)} pedidos em risco. "
                "Mova os controles para simular outro cenário.")
    if c.dif_pedidos < 0:
        return (f"Com {ajuste}, os pedidos em risco caem de {fmt_int(c.risco_antes)} para "
                f"{fmt_int(c.risco_depois)} ({fmt_brl_curto(c.dif_valor)} protegidos).")
    if c.dif_pedidos > 0:
        return (f"Com {ajuste}, os pedidos em risco sobem de {fmt_int(c.risco_antes)} para "
                f"{fmt_int(c.risco_depois)} ({fmt_brl_curto(c.dif_valor)} a mais em risco).")
    return f"Com {ajuste}, os pedidos em risco continuam em {fmt_int(c.risco_antes)}."
