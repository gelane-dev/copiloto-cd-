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
from api.planilhas import ArmazemPlanilhas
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

    def obter(self, chave, gerar, guardar_se=lambda valor: True):
        """Devolve do cache ou gera. `guardar_se` evita guardar resultados ruins (ex.: a IA falhou)."""
        with self._trava:
            item = self._d.get(chave)
            if item and relogio.monotonic() - item[0] < self.segundos:
                self._d.move_to_end(chave)
                return item[1]
        valor = gerar()  # fora da trava: chamadas à IA podem demorar
        if not guardar_se(valor):
            return valor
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
    def __init__(self, fonte: FonteDados, ia_: GerenteIA | None = None, planilhas: ArmazemPlanilhas | None = None):
        self.fonte = fonte
        self.ia = ia_ or GerenteIA()
        self.planilhas = planilhas or ArmazemPlanilhas()
        # As chaves incluem a versão dos dados: o texto só é reaproveitado enquanto os números forem os mesmos.
        self._textos = CacheTTL(tamanho=512, segundos=6 * 60 * 60)

    # dados ---------------------------------------------------------------
    def dados(self, planilha: str | None = None, dono: str = "") -> DadosOperacao:
        base = self.fonte.carregar()
        if planilha:
            return self.planilhas.obter(planilha, dono).dados(base)
        return base

    def agora(self, d: DadosOperacao, hora: time) -> datetime:
        return datetime.combine(d.data_referencia, hora)

    def plano(self, pessoas: int, ritmo: float, hora: time, planilha: str | None = None,
              dono: str = "") -> tuple[DadosOperacao, regras.PlanoDoDia]:
        d = self.dados(planilha, dono)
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

    def plano_json(self, pessoas: int, ritmo: float, hora: time, so_risco: bool, limite: int,
                   planilha: str | None = None, dono: str = "") -> dict:
        d, p = self.plano(pessoas, ritmo, hora, planilha, dono)
        dec = decisao.decisao_plano(p.indicadores, p.por_corte)
        fila = p.fila[p.fila["em_risco"]] if so_risco else p.fila
        return {
            "data_referencia": d.data_referencia.isoformat(),
            "origem": d.origem,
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

    def resumo_json(self, pessoas: int, ritmo: float, hora: time, planilha: str | None = None,
                    dono: str = "") -> dict:
        d, p = self.plano(pessoas, ritmo, hora, planilha, dono)
        prov = self.ia.provedor()
        chave = ("plano", d.versao, pessoas, ritmo, hora, prov.nome if prov else None)
        texto, origem, aviso = self._textos.obter(
            chave, lambda: ia.gerar_resumo(p.indicadores, p.por_corte, prov), guardar_se=lambda v: v[2] is None)
        return {"texto": texto, "origem": origem, "aviso": _aviso_publico(aviso)}

    def simulacao_json(self, pessoas: int, ritmo: float, hora: time, ajuste: int, ritmo_sim: float,
                       planilha: str | None = None, dono: str = "") -> dict:
        d = self.dados(planilha, dono)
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
        chave = ("relatorio", d.versao, str(ind["data"]), ind["turno"], prov.nome if prov else None)
        texto, origem, aviso = self._textos.obter(
            chave, lambda: ia.gerar_relatorio(ind, r.por_etapa, prov), guardar_se=lambda v: v[2] is None)
        return {"texto": texto, "origem": origem, "aviso": _aviso_publico(aviso)}

    def perguntar_json(self, pergunta: str, pessoas: int, ritmo: float, hora: time,
                       dia: date | None, turno: str | None, planilha: str | None = None, dono: str = "") -> dict:
        prov = self.ia.provedor()
        if prov is None:
            raise PermissionError("nenhuma IA configurada no servidor")
        d, p = self.plano(pessoas, ritmo, hora, planilha, dono)
        try:
            _, r = self.relatorio(dia, turno)
        except (ValueError, LookupError):
            r = None
        turno_chave = (str(r.indicadores["data"]), r.indicadores["turno"]) if r else None
        chave = ("chat", " ".join(pergunta.lower().split()), d.versao, pessoas, ritmo, hora, turno_chave, prov.nome)

        def gerar() -> dict:
            # Uma chamada só: a IA recebe os mesmos totais agregados das ferramentas, nunca pedidos.
            chamar = llm.chamada_http(prov, max_tokens=400)
            resp = perguntas.responder_direto(pergunta, perguntas.Contexto(plano=p, relatorio=r), chamar)
            return {"texto": resp.texto, "consultas": resp.ferramentas_usadas, "aviso_interno": resp.aviso,
                    "ia": f"{prov.nome} · {getattr(chamar, 'modelo_usado', prov.modelo)}"}

        resp = self._textos.obter(chave, gerar, guardar_se=lambda v: v["aviso_interno"] is None)
        aviso = _aviso_publico(resp["aviso_interno"], "Conferi os números, mas vale olhar a tela do plano para confirmar.")
        return {"texto": resp["texto"], "consultas": resp["consultas"], "aviso": aviso, "ia": resp["ia"]}

    # planilha do gestor ----------------------------------------------------
    def _cortes_conhecidos(self) -> dict[str, str]:
        t = self.fonte.carregar().transportadoras
        return dict(zip(t["transportadora"].astype(str), t["horario_corte"].astype(str)))

    def enviar_planilha(self, dono: str, conteudo: bytes, nome: str) -> dict:
        return self.planilhas.criar(dono, conteudo, nome, self._cortes_conhecidos()).estado()

    def ajustar_planilha(self, id_: str, dono: str, mapa: dict | None, cortes: dict | None) -> dict:
        return self.planilhas.ajustar(id_, dono, mapa, cortes).estado()

    def ver_planilha(self, id_: str, dono: str) -> dict:
        return self.planilhas.obter(id_, dono).estado()

    def remover_planilha(self, id_: str, dono: str) -> None:
        self.planilhas.remover(id_, dono)

    # aquecimento -----------------------------------------------------------
    def aquecer(self, pessoas: int = 8, ritmo: float = 15, hora: time = time(8, 0)) -> int:
        """Deixa prontos os textos da tela inicial e as respostas das perguntas sugeridas.
        Como o cache depende da versão dos dados, chamadas repetidas não gastam IA à toa."""
        if self.ia.provedor() is None:
            return 0
        feitos = 0
        tarefas = [lambda: self.resumo_json(pessoas, ritmo, hora), lambda: self.texto_relatorio_json(None, None)]
        tarefas += [lambda q=q: self.perguntar_json(q, pessoas, ritmo, hora, None, None)
                    for q in perguntas.PERGUNTAS_EXEMPLO]
        for tarefa in tarefas:
            try:
                tarefa()
                feitos += 1
            except Exception as e:  # noqa: BLE001 - aquecer nunca pode derrubar a API
                log.warning("aquecimento: %s", type(e).__name__)
        return feitos

    # Excel -----------------------------------------------------------------
    def plano_xlsx(self, pessoas: int, ritmo: float, hora: time, planilha: str | None = None,
                   dono: str = "") -> tuple[bytes, str]:
        from copiloto_cd import exportar
        d, p = self.plano(pessoas, ritmo, hora, planilha, dono)
        texto = self.resumo_json(pessoas, ritmo, hora, planilha, dono)["texto"]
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
    return mensagem or "Hoje saiu o resumo padrão, com os mesmos números do sistema."
