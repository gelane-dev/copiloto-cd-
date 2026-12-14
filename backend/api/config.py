"""Configuração da API, toda vinda de variáveis de ambiente (nada de segredo no código).

| Variável            | Para quê                                                                 |
|---------------------|--------------------------------------------------------------------------|
| AMBIENTE            | "producao" ou "desenvolvimento" (padrão). Produção exige API_TOKEN e CORS. |
| API_TOKEN           | Segredo compartilhado só com o servidor do frontend (Vercel).            |
| DATABASE_URL        | Postgres (Neon) com o papel só-leitura `copiloto_api`. Vazio = dados de exemplo. |
| CORS_ORIGINS        | Origens do navegador aceitas, separadas por vírgula.                     |
| GEMINI_API_KEY etc. | Chaves das IAs gratuitas (ver copiloto_cd/llm.py). Ficam só no servidor. |
| LIMITE_PERGUNTAS_MIN| Perguntas ao chat por minuto por cliente (padrão 8).                     |
| LIMITE_TEXTOS_MIN   | Resumos, relatórios e Excel por minuto por cliente (padrão 30).          |
| LIMITE_PLANILHAS_MIN| Envios de planilha por minuto por cliente (padrão 6).                    |
| LIMITE_GERAL_MIN    | Demais chamadas por minuto por cliente (padrão 120).                     |
| AQUECER             | "1" (padrão): ao subir, deixa prontos os textos da IA da tela inicial.   |
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


class ConfiguracaoInvalida(RuntimeError):
    pass


@dataclass(frozen=True)
class Config:
    ambiente: str = "desenvolvimento"
    api_token: str | None = None
    database_url: str | None = None
    cors_origins: tuple[str, ...] = field(default_factory=tuple)
    limite_perguntas_min: int = 8
    limite_geral_min: int = 120
    limite_textos_min: int = 30
    limite_planilhas_min: int = 6
    aquecer: bool = False

    @property
    def producao(self) -> bool:
        return self.ambiente == "producao"

    @classmethod
    def do_ambiente(cls) -> "Config":
        def inteiro(nome: str, padrao: int) -> int:
            try:
                return max(1, int(os.environ.get(nome, padrao)))
            except ValueError as e:
                raise ConfiguracaoInvalida(f"{nome} precisa ser um número inteiro") from e

        origens = tuple(o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip())
        cfg = cls(
            ambiente=os.environ.get("AMBIENTE", "desenvolvimento").strip().lower(),
            api_token=os.environ.get("API_TOKEN", "").strip() or None,
            database_url=os.environ.get("DATABASE_URL", "").strip() or None,
            cors_origins=origens,
            limite_perguntas_min=inteiro("LIMITE_PERGUNTAS_MIN", 8),
            limite_geral_min=inteiro("LIMITE_GERAL_MIN", 120),
            limite_textos_min=inteiro("LIMITE_TEXTOS_MIN", 30),
            limite_planilhas_min=inteiro("LIMITE_PLANILHAS_MIN", 6),
            aquecer=os.environ.get("AQUECER", "1").strip() not in {"0", "false", "nao", ""},
        )
        cfg.validar()
        return cfg

    def validar(self) -> None:
        if self.ambiente not in {"producao", "desenvolvimento"}:
            raise ConfiguracaoInvalida("AMBIENTE deve ser 'producao' ou 'desenvolvimento'")
        if self.producao:
            # Em produção a API não sobe "aberta": sem token, qualquer um usaria a cota de IA e os dados.
            if not self.api_token or len(self.api_token) < 32:
                raise ConfiguracaoInvalida("em produção, API_TOKEN é obrigatório e precisa ter 32+ caracteres")
            if not self.database_url:
                raise ConfiguracaoInvalida("em produção, DATABASE_URL é obrigatório")
            if any(o == "*" or o.startswith("http://") for o in self.cors_origins):
                raise ConfiguracaoInvalida("em produção, CORS_ORIGINS só aceita origens https específicas")
