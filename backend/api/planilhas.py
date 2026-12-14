"""Planilhas enviadas pelo gestor: guardadas só em memória, por pouco tempo, e só para quem enviou.

Segurança e privacidade:
- Nunca vão para disco, banco ou log. Expiram em 2 horas (ou quando o gestor clica em remover).
- Cada planilha fica presa ao visitante que a enviou: outro visitante não consegue usá-la, mesmo com o id.
- O id é aleatório (128 bits), impossível de adivinhar.
- Colunas que o plano não usa (nome, CPF, endereço...) nunca entram no plano nem vão para a IA.
"""

from __future__ import annotations

import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd

from copiloto_cd import importar
from repositorio import DadosOperacao

FUSO = ZoneInfo("America/Sao_Paulo")
VALIDADE_S = 2 * 60 * 60
MAX_TOTAL = 200
MAX_POR_DONO = 3


def hoje() -> date:
    return datetime.now(FUSO).date()


def nome_seguro(nome: str | None) -> str:
    nome = (nome or "planilha").replace("\\", "/").rsplit("/", 1)[-1]
    nome = re.sub(r"[^\w .()\-]", "", nome, flags=re.UNICODE).strip()
    return nome[:80] or "planilha"


@dataclass
class Planilha:
    id: str
    dono: str
    arquivo: str
    tabela: pd.DataFrame
    aba: str | None
    data_ref: date
    conhecidos: dict[str, str]
    mapa: dict[str, str | None] = field(default_factory=dict)
    cortes_informados: dict[str, str] = field(default_factory=dict)
    resultado: importar.Resultado | None = None
    cortes: dict[str, str] = field(default_factory=dict)
    faltam_cortes: list[str] = field(default_factory=list)
    criada: float = field(default_factory=time.monotonic)
    revisao: int = 0

    def organizar(self) -> None:
        self.resultado = importar.organizar(self.tabela, self.mapa, self.data_ref)
        transportadoras = sorted(self.resultado.pedidos["transportadora"].unique())
        self.cortes, self.faltam_cortes = importar.casar_cortes(
            transportadoras, self.conhecidos, self.resultado.cortes_planilha, self.cortes_informados)
        self.revisao += 1

    @property
    def pronta(self) -> bool:
        return self.resultado is not None and not self.faltam_cortes

    @property
    def versao(self) -> str:
        return f"planilha-{self.id}-{self.revisao}"

    def dados(self, base: DadosOperacao) -> DadosOperacao:
        if not self.pronta:
            raise ValueError("Informe o horário de corte de todas as transportadoras da planilha.")
        assert self.resultado is not None
        transp = pd.DataFrame({"transportadora": list(self.cortes), "horario_corte": list(self.cortes.values())})
        return DadosOperacao(self.data_ref, self.resultado.pedidos, transp, base.produtividade, "planilha",
                             self.versao)

    def estado(self) -> dict:
        r = self.resultado
        pedidos = r.pedidos if r is not None else None
        restante = max(0, int(VALIDADE_S - (time.monotonic() - self.criada)))
        return {
            "id": self.id,
            "arquivo": self.arquivo,
            "aba": self.aba,
            "data_referencia": self.data_ref.isoformat(),
            "linhas_lidas": int(len(self.tabela)),
            "pedidos": int(len(pedidos)) if pedidos is not None else 0,
            "pendentes": int((pedidos["status"] != "expedido").sum()) if pedidos is not None else 0,
            "colunas": [str(c) for c in self.tabela.columns],
            "campos": [{"campo": c, "nome": importar.NOME_CAMPO[c], "coluna": self.mapa.get(c)}
                       for c in importar.CAMPOS],
            "cortes": [{"transportadora": t, "horario": self.cortes.get(t)}
                       for t in sorted(set(self.cortes) | set(self.faltam_cortes))],
            "faltam_cortes": self.faltam_cortes,
            "avisos": r.avisos if r is not None else [],
            "pronta": self.pronta,
            "expira_em_min": restante // 60,
        }


class ArmazemPlanilhas:
    def __init__(self, validade_s: int = VALIDADE_S):
        self.validade = validade_s
        self._itens: dict[str, Planilha] = {}
        self._trava = threading.Lock()

    def _limpar(self) -> None:
        agora = time.monotonic()
        for k in [k for k, p in self._itens.items() if agora - p.criada > self.validade]:
            del self._itens[k]

    def criar(self, dono: str, conteudo: bytes, nome: str, conhecidos: dict[str, str]) -> Planilha:
        leitura = importar.ler(conteudo, nome)  # fora da trava: pode demorar
        p = Planilha(id=secrets.token_urlsafe(16), dono=dono, arquivo=nome_seguro(nome), tabela=leitura.tabela,
                     aba=leitura.aba, data_ref=hoje(), conhecidos=conhecidos)
        p.mapa = importar.sugerir_mapeamento(leitura.tabela)
        p.organizar()
        with self._trava:
            self._limpar()
            meus = sorted((x for x in self._itens.values() if x.dono == dono), key=lambda x: x.criada)
            for velho in meus[: max(0, len(meus) - MAX_POR_DONO + 1)]:
                del self._itens[velho.id]
            if len(self._itens) >= MAX_TOTAL:
                del self._itens[min(self._itens.values(), key=lambda x: x.criada).id]
            self._itens[p.id] = p
        return p

    def obter(self, id_: str, dono: str) -> Planilha:
        with self._trava:
            self._limpar()
            p = self._itens.get(id_)
        # Mesmo erro para "não existe" e "é de outro visitante": não revela que o id existe.
        if p is None or not secrets.compare_digest(p.dono, dono):
            raise LookupError("planilha não encontrada ou expirada")
        return p

    def ajustar(self, id_: str, dono: str, mapa: dict[str, str | None] | None,
                cortes: dict[str, str] | None) -> Planilha:
        p = self.obter(id_, dono)
        if mapa is not None:
            colunas = {str(c) for c in p.tabela.columns}
            novo = dict(p.mapa)
            for campo, coluna in mapa.items():
                if campo not in importar.CAMPOS:
                    raise ValueError(f"campo desconhecido: {campo[:40]}")
                if coluna is not None and coluna not in colunas:
                    raise ValueError("coluna inexistente na planilha")
                novo[campo] = coluna
            usadas = [c for c in novo.values() if c]
            if len(usadas) != len(set(usadas)):
                raise ValueError("a mesma coluna foi escolhida para dois campos")
            p.mapa = novo
        if cortes is not None:
            for t, h in cortes.items():
                if h and not importar.hora_valida(h):
                    raise ValueError("horário de corte deve estar no formato HH:MM")
            p.cortes_informados = {**p.cortes_informados, **{t: h for t, h in cortes.items() if h}}
        p.organizar()
        return p

    def remover(self, id_: str, dono: str) -> None:
        p = self.obter(id_, dono)
        with self._trava:
            self._itens.pop(p.id, None)


