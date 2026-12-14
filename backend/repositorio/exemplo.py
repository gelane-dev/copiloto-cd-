"""Dados fictícios gerados em memória: usados quando não há DATABASE_URL (desenvolvimento e testes)."""

from __future__ import annotations

from datetime import date
from functools import lru_cache

from copiloto_cd import dados
from repositorio import DadosOperacao


class FonteExemplo:
    def __init__(self, data_referencia: date | None = None):
        self.data_referencia = data_referencia or date.today()

    def carregar(self) -> DadosOperacao:
        return _gerar(self.data_referencia)


@lru_cache(maxsize=4)
def _gerar(dia: date) -> DadosOperacao:
    return DadosOperacao(
        data_referencia=dia,
        pedidos=dados.gerar_pedidos(dia),
        transportadoras=dados.gerar_transportadoras(),
        produtividade=dados.normalizar_produtividade(dados.gerar_produtividade(dia)),
        origem="exemplo",
        versao=f"exemplo-{dia.isoformat()}",
    )
