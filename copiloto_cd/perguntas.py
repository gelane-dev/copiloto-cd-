"""Pergunte ao Copiloto: perguntas em português respondidas com function calling.

A IA não lê a planilha. Ela só pode chamar as ferramentas abaixo, que devolvem números
AGREGADOS já calculados em Python (por marca, transportadora, canal, etapa). Nada de pedido
individual ou dado de cliente sai daqui. A resposta passa pela mesma trava do resto do app:
todo número citado precisa ter vindo de uma ferramenta (ou da própria pergunta).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

from . import llm
from .formato import fmt_brl, fmt_int, fmt_pct
from .regras import PlanoDoDia
from .relatorio import RelatorioTurno

MAX_RODADAS = 3  # rodadas de ferramentas por pergunta
NAO_SEI = "Não tenho essa informação nos dados do dia."
SEM_SEGURANCA = ("Não consegui responder com segurança usando só os números do app. "
                 "Tente perguntar de outro jeito.")

PERGUNTAS_EXEMPLO = [
    "Quantos pedidos estão em risco hoje e quanto isso vale?",
    "Qual transportadora tem mais pedidos em risco?",
    "Qual marca concentra o maior valor em risco?",
]

SYSTEM = """Você é o Copiloto do CD, assistente de um gestor de centro de distribuição de moda.
Responda em português do Brasil, em no máximo 4 frases curtas, sem markdown.

Regras obrigatórias:
- Para qualquer número, chame as ferramentas. Você não tem acesso à planilha, só às ferramentas.
- Use somente números que vieram das ferramentas, copiados exatamente como estão escritos.
- Não faça contas, não some, não arredonde, não estime percentuais.
- Se as ferramentas não trazem o que foi perguntado (por exemplo, um pedido ou cliente específico,
  ou dados de outro dia), responda exatamente: "Não tenho essa informação nos dados do dia."
"""


def _ferramenta(nome: str, descricao: str) -> dict:
    return {"type": "function", "function": {
        "name": nome, "description": descricao,
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}}


FERRAMENTAS = [
    _ferramenta("resumo_geral", "Totais do dia: pedidos pendentes (não expedidos), pedidos na fila de "
                "separação, pedidos em risco de perder o corte e valor em risco, com a equipe e o ritmo informados."),
    _ferramenta("risco_por_marca", "Por marca: pedidos na fila de separação, pedidos em risco e valor em risco."),
    _ferramenta("risco_por_transportadora", "Por transportadora e horário de corte: pedidos na fila, "
                "pedidos em risco, valor em risco e se o corte de hoje já passou."),
    _ferramenta("risco_por_canal", "Por canal (e-commerce, loja, atacado): pedidos na fila, em risco e valor em risco."),
    _ferramenta("produtividade_turno", "Produtividade do turno escolhido na aba Relatório do Turno: volumes e % da "
                "meta por etapa, total do turno, etapa mais lenta e pior hora."),
]
NOMES_FERRAMENTAS = [f["function"]["name"] for f in FERRAMENTAS]


@dataclass
class Contexto:
    plano: PlanoDoDia | None = None
    relatorio: RelatorioTurno | None = None


@dataclass
class Resposta:
    texto: str
    ferramentas_usadas: list[str] = field(default_factory=list)
    aviso: str | None = None


# ---------- ferramentas (só agregados) ----------

def _risco_por(fila: pd.DataFrame, coluna: str, nomes: dict | None = None) -> list[dict]:
    if fila.empty:
        return []
    g = (fila.assign(valor_risco=fila["valor_total"].where(fila["em_risco"], 0.0))
         .groupby(coluna, as_index=False)
         .agg(na_fila=("pedido_id", "count"), em_risco=("em_risco", "sum"), valor=("valor_risco", "sum"))
         .sort_values(["em_risco", "valor"], ascending=False))
    return [{coluna: (nomes or {}).get(r[coluna], r[coluna]), "pedidos_na_fila": fmt_int(r["na_fila"]),
             "pedidos_em_risco": fmt_int(r["em_risco"]), "valor_em_risco": fmt_brl(r["valor"])}
            for _, r in g.iterrows()]


def _sem_plano() -> dict:
    return {"disponivel": False, "motivo": "o Plano do Dia não foi carregado"}


def executar(nome: str, ctx: Contexto) -> dict:
    """Roda uma ferramenta e devolve só números agregados, já formatados em pt-BR."""
    if nome == "produtividade_turno":
        if ctx.relatorio is None:
            return {"disponivel": False, "motivo": "o arquivo de produtividade do turno não foi carregado"}
        i, pe = ctx.relatorio.indicadores, ctx.relatorio.por_etapa
        return {
            "turno": i["turno_nome"], "data": i["data_fmt"], "horario": f"{i['hora_inicio']} às {i['hora_fim']}",
            "volumes_total_turno": fmt_int(i["total_volumes"]), "meta_total": fmt_int(i["meta_total"]),
            "pct_meta_geral": fmt_pct(i["pct_geral"]),
            "por_etapa": [{"etapa": r["etapa_nome"], "volumes": fmt_int(r["volumes"]), "meta": fmt_int(r["meta"]),
                           "pct_meta": fmt_pct(r["pct_meta"])} for _, r in pe.iterrows()],
            "etapa_mais_lenta": i["etapa_mais_lenta_nome"], "pct_etapa_mais_lenta": fmt_pct(i["pct_etapa_mais_lenta"]),
            "pior_hora": i["pior_hora"], "pct_pior_hora": fmt_pct(i["pct_pior_hora"]),
        }
    if nome not in NOMES_FERRAMENTAS:
        return {"erro": f"ferramenta desconhecida: {nome}"}
    if ctx.plano is None:
        return _sem_plano()
    p = ctx.plano
    if nome == "resumo_geral":
        i = p.indicadores
        return {
            "hora_referencia": i["hora_referencia"], "data": i["data_referencia"],
            "pedidos_pendentes": fmt_int(i["total_pendentes"]),
            "pedidos_na_fila_separacao": fmt_int(i["pendentes_na_fila_separacao"]),
            "pedidos_em_risco": fmt_int(i["pedidos_em_risco"]), "valor_em_risco": fmt_brl(i["valor_em_risco"]),
            "pessoas_separacao": fmt_int(i["pessoas_separacao"]),
            "pessoas_necessarias_para_nao_perder_corte": (fmt_int(i["pessoas_necessarias_sem_risco"])
                                                          if i["pessoas_necessarias_sem_risco"] is not None else None),
        }
    if nome == "risco_por_marca":
        return {"marcas": _risco_por(p.fila, "marca")}
    if nome == "risco_por_canal":
        return {"canais": _risco_por(p.fila, "canal", {"ecommerce": "e-commerce"})}
    # risco_por_transportadora: reaproveita o agregado do próprio plano
    return {"cortes": [{"transportadora": r["transportadora"], "horario_corte": r["horario_corte"],
                        "pedidos_na_fila": fmt_int(r["pedidos_na_fila"]), "pedidos_em_risco": fmt_int(r["em_risco"]),
                        "valor_em_risco": fmt_brl(r["valor_em_risco"]),
                        "corte_ja_passou": bool(r["corte_encerrado"])}
                       for _, r in p.por_corte.sort_values("horario_corte").iterrows()]}


# ---------- laço de function calling ----------

ChamadaFerramentas = Callable[[list[dict], list[dict] | None], dict]


def responder(pergunta: str, ctx: Contexto, chamar: ChamadaFerramentas, max_rodadas: int = MAX_RODADAS) -> Resposta:
    """Responde à pergunta usando só o que as ferramentas devolverem.

    `chamar(mensagens, ferramentas)` devolve a mensagem do assistente no formato de chat da OpenAI
    ({"content": ..., "tool_calls": [...]}); `ferramentas=None` pede a resposta final sem ferramentas.
    """
    pergunta = pergunta.strip()
    if not pergunta:
        return Resposta("Escreva uma pergunta sobre os dados do dia.")
    mensagens: list[dict] = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": pergunta}]
    usadas: list[str] = []
    resultados: list[str] = []

    msg: dict = {}
    for rodada in range(max_rodadas + 1):
        ultima = rodada == max_rodadas
        msg = chamar(mensagens, None if ultima else FERRAMENTAS)
        chamadas = msg.get("tool_calls") or []
        if not chamadas or ultima:
            break
        mensagens.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": chamadas})
        for c in chamadas:
            nome = c.get("function", {}).get("name", "")
            resultado = json.dumps(executar(nome, ctx), ensure_ascii=False)
            usadas.append(nome)
            resultados.append(resultado)
            mensagens.append({"role": "tool", "tool_call_id": c.get("id", nome), "content": resultado})

    texto = (msg.get("content") or "").strip()
    aviso = None
    if not texto:
        return Resposta(SEM_SEGURANCA, usadas, "a IA não devolveu uma resposta")
    if (msg.get("tool_calls") or []) and rodada == max_rodadas:
        aviso = f"limite de {max_rodadas} rodadas de ferramentas atingido"

    fatos = resultados + [pergunta]
    inventados = llm.numeros_inventados(texto, fatos)
    if inventados:
        mensagens += [{"role": "assistant", "content": texto}, {"role": "user", "content": (
            f"Sua resposta tem números que não vieram das ferramentas: {', '.join(sorted(inventados))}. "
            "Reescreva usando apenas números copiados dos resultados das ferramentas.")}]
        texto = (chamar(mensagens, None).get("content") or "").strip()
        inventados = llm.numeros_inventados(texto, fatos) if texto else {"(vazia)"}
        if inventados:
            return Resposta(SEM_SEGURANCA, usadas,
                            f"a IA citou números que não vieram das ferramentas: {', '.join(sorted(inventados))}")
    return Resposta(texto, usadas, aviso)
