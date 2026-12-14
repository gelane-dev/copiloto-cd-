"""Textos do Copiloto: resumo do Plano do Dia e Relatório do Turno.

Cada texto tem dois caminhos: IA (via `llm`, que recebe só fatos já calculados)
ou template em Python, usado sem IA configurada ou quando a IA falha nas verificações.
"""

from __future__ import annotations

import pandas as pd

from .persona import PERSONA
from . import llm
from .formato import fmt_brl, fmt_int, fmt_num, fmt_pct

REGRAS_NUMEROS = """Regras obrigatórias:
- Use somente os números que aparecem nos FATOS, copiados exatamente como estão escritos.
- Não faça contas, não arredonde, não some, não estime percentuais e não invente números.
- Se um número não está nos FATOS, não o escreva (nem por extenso).
- Não invente causas que não estão nos FATOS."""

# =====================================================================
# Plano do Dia
# =====================================================================

SYSTEM_PLANO = f"""{PERSONA}

Tarefa: escreva o resumo do início do turno em português do Brasil, com no máximo 5 frases curtas,
seguido de uma linha começando com "Ação sugerida:" com uma única ação prática.
Sem markdown, sem títulos, sem listas.

{REGRAS_NUMEROS}"""


def montar_fatos(indicadores: dict, por_corte: pd.DataFrame) -> list[str]:
    i = indicadores
    fatos = [
        f"Data: {i['data_referencia']}, hora de referência: {i['hora_referencia']}",
        f"Pessoas na separação: {fmt_int(i['pessoas_separacao'])}",
        f"Ritmo médio: {fmt_num(i['ritmo_pedidos_pessoa_hora'])} pedidos por pessoa por hora",
        f"Capacidade da equipe: {fmt_num(i['capacidade_por_hora'])} pedidos por hora",
        f"Pedidos pendentes (não expedidos): {fmt_int(i['total_pendentes'])}",
        f"Pedidos na fila de separação: {fmt_int(i['pendentes_na_fila_separacao'])}",
        f"Pedidos já separados aguardando conferência/expedição: {fmt_int(i['pendentes_ja_separados'])}",
        f"Pedidos em risco de perder o corte: {fmt_int(i['pedidos_em_risco'])}",
        f"Valor em risco: {fmt_brl(i['valor_em_risco'])}",
        f"Pedidos com prazo para hoje ou vencido (prioridade máxima): {fmt_int(i['pedidos_prioridade_maxima'])}",
        f"Pedidos de prioridade máxima em risco: {fmt_int(i['prioridade_maxima_em_risco'])}",
        f"Pedidos cujo corte de hoje já passou: {fmt_int(i['pedidos_corte_encerrado'])}",
    ]
    if i["proximo_corte"]:
        fatos.append(f"Próximo corte: {i['proximo_corte']}")
    if i["pessoas_necessarias_sem_risco"] is not None:
        fatos.append(
            "Pessoas necessárias para não perder nenhum corte ainda aberto: "
            f"{fmt_int(i['pessoas_necessarias_sem_risco'])}"
        )
        # A diferença já calculada: a IA não deve fazer conta (a trava de números barraria o texto).
        diferenca = int(i["pessoas_necessarias_sem_risco"]) - int(i["pessoas_separacao"])
        if diferenca > 0:
            fatos.append(f"Pessoas que faltam na separação: {fmt_int(diferenca)}")
        elif diferenca < 0:
            fatos.append(f"Pessoas além do necessário na separação: {fmt_int(-diferenca)}")
    for _, r in por_corte.iterrows():
        situacao = "corte encerrado" if r["corte_encerrado"] else f"{fmt_int(r['em_risco'])} em risco"
        fatos.append(
            f"Corte {r['horario_corte']} - {r['transportadora']}: "
            f"{fmt_int(r['pedidos_na_fila'])} na fila, {situacao}, {fmt_brl(r['valor_em_risco'])} em risco"
        )
    return fatos


def resumo_template(indicadores: dict, por_corte: pd.DataFrame) -> str:
    i = indicadores
    partes = [
        f"Às {i['hora_referencia']} há {fmt_int(i['total_pendentes'])} pedidos pendentes, "
        f"{fmt_int(i['pendentes_na_fila_separacao'])} deles na fila de separação. "
        f"Com {fmt_int(i['pessoas_separacao'])} pessoas a {fmt_num(i['ritmo_pedidos_pessoa_hora'])} pedidos/hora, "
        f"a capacidade é de {fmt_num(i['capacidade_por_hora'])} pedidos por hora."
    ]
    if i["pedidos_em_risco"] == 0:
        partes.append("Nenhum pedido está em risco de perder o corte.")
        acao = "Ação sugerida: manter a ordem de separação sugerida e acompanhar o próximo corte."
    else:
        pior = por_corte[por_corte["em_risco"] > 0].iloc[0]
        partes.append(
            f"{fmt_int(i['pedidos_em_risco'])} pedidos estão em risco ({fmt_brl(i['valor_em_risco'])}), "
            f"a começar pelo corte das {pior['horario_corte']} da {pior['transportadora']}."
        )
        if i["prioridade_maxima_em_risco"]:
            partes.append(
                f"Atenção: {fmt_int(i['prioridade_maxima_em_risco'])} desses têm prazo para hoje ou vencido."
            )
        necessarias = i["pessoas_necessarias_sem_risco"]
        if necessarias and necessarias > i["pessoas_separacao"]:
            acao = (
                f"Ação sugerida: reforçar a separação para {fmt_int(necessarias)} pessoas "
                "e seguir a ordem sugerida."
            )
        else:
            acao = "Ação sugerida: seguir a ordem sugerida e negociar com as transportadoras dos cortes encerrados."
    if i["pedidos_corte_encerrado"]:
        partes.append(f"{fmt_int(i['pedidos_corte_encerrado'])} pedidos são de cortes que já passaram hoje.")
    return " ".join(partes) + "\n\n" + acao


def gerar_resumo(indicadores: dict, por_corte: pd.DataFrame, provedor: llm.Provedor | None,
                 chamar: llm.Chamada | None = None) -> tuple[str, str, str | None]:
    return llm.redigir_ou_template(
        SYSTEM_PLANO,
        montar_fatos(indicadores, por_corte),
        lambda: resumo_template(indicadores, por_corte),
        provedor,
        chamar,
    )


# =====================================================================
# Relatório do Turno
# =====================================================================

SYSTEM_RELATORIO = f"""{PERSONA}

Tarefa: escreva um relatório curto do turno, em português do Brasil, para o gestor colar no WhatsApp
ou no e-mail da liderança. Formato exato, até 8 linhas:

*Relatório do Turno – <turno> <data>*
Resultado: <volumes do turno e % da meta geral, uma ou duas frases>
O que atrasou: <etapa mais lenta e pior hora, com os números dos FATOS>
Ponto de atenção para o próximo turno: <uma ação prática, coerente com o que atrasou>

Este texto vai para a liderança: mantenha o seu jeito direto, mas sem gírias. Sem emojis, sem cumprimentos, sem assinatura.

{REGRAS_NUMEROS}"""


def montar_fatos_relatorio(ind: dict, por_etapa: pd.DataFrame) -> list[str]:
    fatos = [
        f"Turno: {ind['turno_nome']}, data: {ind['data_fmt']}, das {ind['hora_inicio']} às {ind['hora_fim']}",
        f"Volumes totais do turno (soma das etapas): {fmt_int(ind['total_volumes'])}",
        f"Meta total do turno: {fmt_int(ind['meta_total'])}",
        f"Meta geral atingida: {fmt_pct(ind['pct_geral'])}",
    ]
    for _, r in por_etapa.iterrows():
        fatos.append(
            f"Etapa {r['etapa_nome']}: {fmt_int(r['volumes'])} volumes de meta {fmt_int(r['meta'])} "
            f"({fmt_pct(r['pct_meta'])} da meta), {fmt_num(r['pessoas_media'])} pessoas em média"
        )
    fatos += [
        f"Etapa mais lenta: {ind['etapa_mais_lenta_nome']} ({fmt_pct(ind['pct_etapa_mais_lenta'])} da meta, "
        f"{fmt_int(ind['deficit_etapa_mais_lenta'])} volumes abaixo da meta)",
        f"Pior hora do turno: {ind['pior_hora']} ({fmt_pct(ind['pct_pior_hora'])} da meta somando as etapas)",
        f"Na pior hora, a etapa mais abaixo da meta foi {ind['etapa_pior_hora_nome']} "
        f"({fmt_pct(ind['pct_etapa_pior_hora'])} da meta)",
        f"Etapas que bateram a meta: {ind['etapas_na_meta_nomes'] or 'nenhuma'}",
    ]
    return fatos


def ponto_de_atencao(ind: dict) -> str:
    """Regra simples (em Python) para o ponto de atenção do template."""
    if ind["pct_geral"] >= 100:
        return "manter a mesma escala e o mesmo ritmo."
    if ind["pior_hora"] == ind["hora_inicio"]:
        return (f"o início do turno foi o ponto mais fraco; deixar a {ind['etapa_pior_hora_nome'].lower()} "
                "pronta antes da troca de turno.")
    return f"reforçar a {ind['etapa_mais_lenta_nome'].lower()} e acompanhar o ritmo hora a hora."


def relatorio_template(ind: dict, por_etapa: pd.DataFrame) -> str:
    etapas = "; ".join(
        f"{r['etapa_nome']} {fmt_int(r['volumes'])} ({fmt_pct(r['pct_meta'])})" for _, r in por_etapa.iterrows()
    )
    if ind["pct_etapa_mais_lenta"] >= 100:
        atraso = (f"O que atrasou: nenhuma etapa ficou abaixo da meta; a mais apertada foi "
                  f"{ind['etapa_mais_lenta_nome'].lower()} ({fmt_pct(ind['pct_etapa_mais_lenta'])}).")
    else:
        atraso = (f"O que atrasou: {ind['etapa_mais_lenta_nome']} foi a etapa mais lenta "
                  f"({fmt_pct(ind['pct_etapa_mais_lenta'])} da meta, "
                  f"{fmt_int(ind['deficit_etapa_mais_lenta'])} volumes abaixo).")
    atraso += (f" Pior hora: {ind['pior_hora']} ({fmt_pct(ind['pct_pior_hora'])} da meta), "
               f"puxada pela {ind['etapa_pior_hora_nome'].lower()}.")
    return "\n".join([
        f"*Relatório do Turno – {ind['turno_nome']} {ind['data_fmt']}*",
        f"Resultado: {fmt_int(ind['total_volumes'])} volumes movimentados, {fmt_pct(ind['pct_geral'])} da meta. "
        f"Por etapa: {etapas}.",
        atraso,
        f"Ponto de atenção para o próximo turno: {ponto_de_atencao(ind)}",
    ])


def gerar_relatorio(ind: dict, por_etapa: pd.DataFrame, provedor: llm.Provedor | None,
                    chamar: llm.Chamada | None = None) -> tuple[str, str, str | None]:
    return llm.redigir_ou_template(
        SYSTEM_RELATORIO,
        montar_fatos_relatorio(ind, por_etapa),
        lambda: relatorio_template(ind, por_etapa),
        provedor,
        chamar,
    )
