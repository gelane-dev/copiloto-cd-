"""Acesso aos dados da operação (pedidos, transportadoras, produtividade).

A API não sabe de onde os dados vêm: ela pede a uma `FonteDados`.
- `FontePostgres`: banco Neon em produção (só leitura, consultas parametrizadas).
- `FonteExemplo`: dados fictícios gerados em memória (desenvolvimento e testes, sem banco).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol

import pandas as pd


@dataclass(frozen=True)
class DadosOperacao:
    data_referencia: date
    pedidos: pd.DataFrame
    transportadoras: pd.DataFrame
    produtividade: pd.DataFrame
    origem: str  # "banco", "exemplo" ou "planilha"
    versao: str = ""  # muda quando os dados mudam: entra na chave dos caches de texto da IA


class FonteDados(Protocol):
    def carregar(self) -> DadosOperacao: ...
