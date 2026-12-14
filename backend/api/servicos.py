"""Casos de uso da API: junta a fonte de dados com as regras do domínio (copiloto_cd).

As regras de negócio continuam no pacote `copiloto_cd`, testadas sem rede nem banco.
Aqui só se escolhe a data/hora de referência, guarda resultados em cache e converte para JSON.
"""

from __future__ import annotations

import json
import logging
import threading
import time as relogio
from collections import OrderedDict
from datetime import date, datetime, time

import pandas as pd

from copiloto_cd import decisao, ia, llm, perguntas, regras, relatorio, simulador
from repositorio import DadosOperacao, FonteDados

log = logging.getLogger("copiloto.api")


# ---------------------------------------------------------------- conversão para JSON

def _nativo(valor):
    if hasattr(valor, "item"):  # numpy
        return valor.item()
    if isinstance(valor, (pd.Timestamp, datetime, date)):
        return valor.isoformat()
    return str(valor)


def nativo(obj) -> dict | list:
    """Dicionário/lista com tipos numpy e datas -> tipos que o JSON aceita."""
    return json.loads(json.dumps(obj, default=_nativo))


def registros(df: pd.DataFrame, colunas: list[str]) -> list[dict]:
    return json.loads(df[colunas].to_json(orient="records", date_format="iso", force_ascii=False))


# ---------------------------------------------------------------- cache pequeno (LRU com validade)

class CacheTTL:
    def __init__(self, tamanho: int = 128, segundos: int = 600):
        self.tamanho, self.segundos = tamanho, segundos
        self._d: OrderedDict = OrderedDict()
        self._trava = threading.Lock()

    def obter(self, chave, gerar):
        with self._trava:
            item = self._d.get(chave)
            if item and relogio.monotonic() - item[0] < self.segundos:
                self._d.move_to_end(chave)
                return item[1]
        valor = gerar()  # fora da trava: chamadas à IA podem demorar
        with self._trava:
            self._d[chave] = (relogio.monotonic(), valor)
            self._d.move_to_end(chave)
            while len(self._d) > self.tamanho:
                self._d.popitem(last=False)
        return valor


# ---------------------------------------------------------------- IA (só no servidor)

class GerenteIA:
    """Escolhe o provedor de IA pelas chaves do ambiente do servidor. O cliente não escolhe modelo
    nem envia chave: assim ninguém usa a API para gastar cota com outro modelo ou vazar a chave."""

    def __init__(self, validade_s: int = 600):
        self._validade = validade_s
        self._quando = 0.0
        self._provedor: llm.Provedor | None = None
        self._trava = threading.Lock()

    def provedor(self) -> llm.Provedor | None:
        with self._trava:
            if relogio.monotonic() - self._quando > self._validade:
                opcoes, avisos = llm.listar_opcoes()
                for aviso in avisos:
                    log.warning("IA indisponível: %s", aviso.split("(")[0].strip())  # sem detalhes da exceção
                self._provedor = opcoes[0].provedor() if opcoes else None
                self._quando = relogio.monotonic()
            return self._provedor

    def descricao(self) -> str | None:
        p = self.provedor()
        return p.nome if p else None


# ---------------------------------------------------------------- serviço

class Servico:
    def __init__(self, fonte: FonteDados, ia_: GerenteIA | None = None):
        self.fonte = fonte
        self.ia = ia_ or GerenteIA()
        self._textos = CacheTTL(tamanho=256, segundos=900)

    # dados ---------------------------------------------------------------
    def dados(self) -> DadosOperacao:
        return self.fonte.carregar()

    def agora(self, d: DadosOperacao, hora: time) -> datetime:
        return datetime.combine(d.data_referencia, hora)

    def plano(self, pessoas: int, ritmo: float, hora: time) -> tuple[DadosOperacao, regras.PlanoDoDia]:
        d = self.dados()
        return d, regras.calcular_plano(d.pedidos, d.transportadoras, pessoas, ritmo, self.agora(d, hora))

    def relatorio(self, dia: date | None, turno: str | None) -> tuple[DadosOperacao, relatorio.RelatorioTurno]:
        d = self.dados()
        opcoes = relatorio.turnos_disponiveis(d.produtividade)
        if not opcoes:
            raise ValueError("não há dados de produtividade")
        escolha = (pd.Timestamp(dia).strftime("%Y-%m-%d"), turno) if dia and turno else None
        if escolha and escolha not in {(str(a), b) for a, b in opcoes}:
            raise LookupError("turno não encontrado")
        alvo = next((o for o in opcoes if (str(o[0]), o[1]) == escolha), opcoes[0])
        return d, relatorio.calcular_relatorio(d.produtividade, *alvo)

    # respostas JSON ------------------------------------------------------
    def status(self) -> dict:
        d = self.dados()
        return {"data_referencia": d.data_referencia.isoformat(), "dados": d.origem, "ia": self.ia.descricao(),
                "perguntas_exemplo": perguntas.PERGUNTAS_EXEMPLO}

    def plano_json(self, pessoas: int, ritmo: float, hora: time, so_risco: bool, limite: int) -> dict:
        d, p = self.plano(pessoas, ritmo, hora)
        dec = decisao.decisao_plano(p.indicadores, p.por_corte)
        fila = p.fila[p.fila["em_risco"]] if so_risco else p.fila
        return {
            "data_referencia": d.data_referencia.isoformat(),
            "indicadores": nativo(p.indicadores),
            "decisao": {"rotulo": dec.rotulo, "titulo": dec.titulo, "detalhe": dec.detalhe, "tom": dec.tom},
            "por_corte": registros(p.por_corte, ["horario_corte", "transportadora", "pedidos_na_fila", "em_risco",
                                                  "valor_em_risco", "capacidade_ate_corte", "corte_encerrado"]),
            "fila": {
                "total": int(len(fila)),
                "itens": registros(fila.head(limite), ["posicao", "pedido_id", "marca", "canal", "transportadora",
                                                        "horario_corte", "prazo_prometido", "qtd_itens",
                                                        "valor_total", "status", "em_risco"]),
            },
        }

    def resumo_json(self, pessoas: int, ritmo: float, hora: time) -> dict:
        d, p = self.plano(pessoas, ritmo, hora)
        prov = self.ia.provedor()
        chave = ("plano", d.data_referencia, d.origem, pessoas, ritmo, hora, prov.nome if prov else None)
        texto, origem, aviso = self._textos.obter(chave, lambda: ia.gerar_resumo(p.indicadores, p.por_corte, prov))
        return {"texto": texto, "origem": origem, "aviso": _aviso_publico(aviso)}

    def simulacao_json(self, pessoas: int, ritmo: float, hora: time, ajuste: int, ritmo_sim: float) -> dict:
        d = self.dados()
        c = simulador.comparar(d.pedidos, d.transportadoras, pessoas, ritmo, self.agora(d, hora), ajuste, ritmo_sim)
        return {
            "frase": c.frase, "risco_antes": c.risco_antes, "risco_depois": c.risco_depois,
            "pessoas_depois": c.pessoas_depois, "ritmo_depois": c.ritmo_depois,
            "dif_pedidos": c.dif_pedidos, "dif_valor": round(float(c.dif_valor), 2),
            "por_corte": registros(c.por_corte, list(c.por_corte.columns)),
        }

    def turnos_json(self) -> list[dict]:
        d = self.dados()
        return [{"data": str(a), "turno": t, "nome": f"{relatorio.nome_turno(t)} – {pd.Timestamp(a):%d/%m/%Y}"}
                for a, t in relatorio.turnos_disponiveis(d.produtividade)]

    def relatorio_json(self, dia: date | None, turno: str | None) -> dict:
        _, r = self.relatorio(dia, turno)
        dec = decisao.decisao_relatorio(r.indicadores)
        return {
            "indicadores": nativo(r.indicadores),
            "decisao": {"rotulo": dec.rotulo, "titulo": dec.titulo, "detalhe": dec.detalhe, "tom": dec.tom},
            "por_etapa": registros(r.por_etapa, ["etapa", "etapa_nome", "volumes", "meta", "pct_meta", "deficit",
                                                  "pessoas_media"]),
            "por_hora": registros(r.por_hora, ["hora_fmt", "volumes", "meta", "pct_meta"]),
        }

    def texto_relatorio_json(self, dia: date | None, turno: str | None) -> dict:
        d, r = self.relatorio(dia, turno)
        prov = self.ia.provedor()
        ind = r.indicadores
        chave = ("relatorio", d.data_referencia, d.origem, str(ind["data"]), ind["turno"], prov.nome if prov else None)
        texto, origem, aviso = self._textos.obter(chave, lambda: ia.gerar_relatorio(ind, r.por_etapa, prov))
        return {"texto": texto, "origem": origem, "aviso": _aviso_publico(aviso)}

    def perguntar_json(self, pergunta: str, pessoas: int, ritmo: float, hora: time,
                       dia: date | None, turno: str | None) -> dict:
        prov = self.ia.provedor()
        if prov is None:
            raise PermissionError("nenhuma IA configurada no servidor")
        _, p = self.plano(pessoas, ritmo, hora)
        try:
            _, r = self.relatorio(dia, turno)
        except (ValueError, LookupError):
            r = None
        # A IA só enxerga o que as ferramentas de perguntas.py devolvem: totais agregados, nunca pedidos.
        ctx = perguntas.Contexto(plano=p, relatorio=r)
        chamar = llm.chamada_http_ferramentas(prov)
        resp = perguntas.responder(pergunta, ctx, chamar)
        aviso = _aviso_publico(resp.aviso, "A resposta passou pela checagem de números com ressalvas.")
        return {"texto": resp.texto, "consultas": resp.ferramentas_usadas, "aviso": aviso,
                "ia": f"{prov.nome} · {getattr(chamar, 'modelo_usado', prov.modelo)}"}

    # Excel -----------------------------------------------------------------
    def plano_xlsx(self, pessoas: int, ritmo: float, hora: time) -> tuple[bytes, str]:
        from copiloto_cd import exportar
        d, p = self.plano(pessoas, ritmo, hora)
        texto = self.resumo_json(pessoas, ritmo, hora)["texto"]
        return exportar.plano_xlsx(p, texto), exportar.nome_arquivo_plano(d.data_referencia)

    def relatorio_xlsx(self, dia: date | None, turno: str | None) -> tuple[bytes, str]:
        from copiloto_cd import exportar
        _, r = self.relatorio(dia, turno)
        texto = self.texto_relatorio_json(dia, turno)["texto"]
        ind = r.indicadores
        return exportar.relatorio_xlsx(r, texto), exportar.nome_arquivo_relatorio(ind["data"], ind["turno"])


def _aviso_publico(aviso: str | None, mensagem: str | None = None) -> str | None:
    """Avisos da IA podem trazer detalhes técnicos (URL do provedor, códigos). Para o usuário, só o essencial."""
    if not aviso:
        return None
    log.info("aviso da IA: %s", aviso[:300])
    return mensagem or "A IA não respondeu agora; mostrando o texto padrão, montado a partir dos mesmos números."
