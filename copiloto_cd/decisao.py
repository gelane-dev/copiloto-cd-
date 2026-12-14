"""A frase "Agora" do topo de cada aba: a decisão que o gestor precisa tomar, em uma linha.

Tudo é calculado aqui em Python a partir dos indicadores (a IA não participa). Cada função devolve
um título curto (a ação), um detalhe (o porquê, com os números) e o tom ("risco", "atencao" ou "prazo"),
que define a cor da faixa e o rótulo escrito ao lado; a cor nunca aparece sozinha.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from copiloto_cd.formato import fmt_int, fmt_pct


@dataclass(frozen=True)
class Decisao:
    titulo: str
    detalhe: str
    tom: str  # "risco", "atencao" ou "prazo"
    contexto: str = "agora"  # "agora" (plano do dia) ou "turno" (relatório de um turno que já passou)

    @property
    def rotulo(self) -> str:
        if self.contexto == "turno":
            return {"risco": "Para o próximo turno", "atencao": "Para o próximo turno", "prazo": "Turno na meta"}[self.tom]
        return {"risco": "Ação agora", "atencao": "Atenção", "prazo": "Tudo certo"}[self.tom]


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{fmt_int(n)} {singular if n == 1 else plural}"


def _proximo_corte_em_risco(por_corte: pd.DataFrame) -> str:
    """'Comece pelo corte das 11:00 (Ipê Express): 80 pedidos em risco.' ou '' se nenhum corte aberto tem risco."""
    abertos = por_corte[(~por_corte["corte_encerrado"]) & (por_corte["em_risco"] > 0)]
    if abertos.empty:
        return ""
    hora = abertos["horario_corte"].min()
    do_corte = abertos[abertos["horario_corte"] == hora]
    nomes = ", ".join(do_corte["transportadora"])
    risco = int(do_corte["em_risco"].sum())
    return f"Comece pelo corte das {hora} ({nomes}): {_plural(risco, 'pedido', 'pedidos')} em risco."


def decisao_plano(ind: dict, por_corte: pd.DataFrame) -> Decisao:
    pessoas = int(ind["pessoas_separacao"])
    necessarias = ind["pessoas_necessarias_sem_risco"]
    em_risco = int(ind["pedidos_em_risco"])
    encerrados = int(ind["pedidos_corte_encerrado"])
    comece = _proximo_corte_em_risco(por_corte)

    if em_risco == 0:
        return Decisao("Todos os pedidos saem no prazo",
                       f"Com {_plural(pessoas, 'pessoa', 'pessoas')} na separação, nenhum corte aberto perde pedidos.",
                       "prazo")
    if necessarias is None:
        return Decisao("Informe o ritmo da equipe",
                       "Com ritmo zero não dá para calcular quantas pessoas são necessárias.", "atencao")
    if necessarias > pessoas:
        faltam = necessarias - pessoas
        detalhe = (f"Com {fmt_int(necessarias)} pessoas nenhum corte aberto perde pedidos; hoje são "
                   f"{fmt_int(pessoas)}. {comece}").strip()
        verbo = "Falta" if faltam == 1 else "Faltam"
        return Decisao(f"{verbo} {_plural(faltam, 'pessoa', 'pessoas')} na separação", detalhe, "risco")
    # A equipe dá conta dos cortes abertos: o que sobra em risco é de cortes que já passaram.
    if bool(por_corte["corte_encerrado"].all()):
        return Decisao("Todos os cortes de hoje já passaram",
                       f"{_plural(encerrados, 'pedido ficou', 'pedidos ficaram')} para o próximo corte. "
                       "Remaneje esses pedidos com as transportadoras.", "atencao")
    return Decisao(f"{_plural(encerrados, 'pedido perdeu', 'pedidos perderam')} o corte",
                   "A equipe atual dá conta dos cortes que ainda estão abertos. Remaneje esses pedidos "
                   "para o próximo corte da transportadora.", "atencao")


def decisao_relatorio(ind: dict) -> Decisao:
    lenta = ind["etapa_mais_lenta_nome"]
    pct_lenta = float(ind["pct_etapa_mais_lenta"])
    pior = f"Pior hora: {ind['pior_hora']} ({fmt_pct(ind['pct_pior_hora'])} da meta)."
    if pct_lenta >= 100:
        return Decisao("Todas as etapas bateram a meta",
                       f"Turno com {fmt_pct(ind['pct_geral'])} da meta. {pior}", "prazo", "turno")
    deficit = int(ind["deficit_etapa_mais_lenta"])
    return Decisao(f"{lenta} ficou em {fmt_pct(pct_lenta)} da meta",
                   f"{_plural(deficit, 'volume', 'volumes')} abaixo da meta nessa etapa. {pior} "
                   f"Reforce a {lenta.lower()} no próximo turno.",
                   "risco" if pct_lenta < 90 else "atencao", "turno")
