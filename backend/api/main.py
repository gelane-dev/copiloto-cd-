"""Ponto de entrada da API do Copiloto do CD (FastAPI).

Local:      uvicorn api.main:app --reload            (dentro de backend/)
Produção:   uvicorn api.main:app --host 0.0.0.0 --port $PORT   (Render, ver render.yaml)
"""

from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from api.config import Config
from api.rotas import rotas
from api.seguranca import CABECALHO_CLIENTE, CABECALHO_TOKEN, CabecalhosSeguranca, LimitadorJanela
from api.servicos import GerenteIA, Servico
from copiloto_cd import llm
from repositorio import FonteDados
from repositorio.exemplo import FonteExemplo
from repositorio.postgres import ErroBanco, FontePostgres

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("copiloto.api")


INTERVALO_AQUECER_S = 30 * 60


def _aquecer_sempre(servico: Servico, parar: threading.Event) -> None:
    """Na subida e a cada 30 min: deixa prontos os textos da tela inicial e as perguntas sugeridas.
    Se os dados não mudaram, tudo já está no cache e nenhuma chamada à IA é feita."""
    while not parar.is_set():
        try:
            n = servico.aquecer()
            log.info("aquecimento: %d texto(s) prontos", n)
        except Exception as e:  # noqa: BLE001
            log.warning("aquecimento falhou: %s", type(e).__name__)
        parar.wait(INTERVALO_AQUECER_S)


def criar_app(config: Config | None = None, fonte: FonteDados | None = None, ia: GerenteIA | None = None) -> FastAPI:
    cfg = config or Config.do_ambiente()
    fonte = fonte or (FontePostgres(cfg.database_url) if cfg.database_url else FonteExemplo())

    @asynccontextmanager
    async def ciclo(app_: FastAPI):
        if cfg.aquecer:
            parar = threading.Event()
            threading.Thread(target=_aquecer_sempre, args=(app_.state.servico, parar), daemon=True,
                             name="aquecimento").start()
            yield
            parar.set()
        else:
            yield

    app = FastAPI(
        lifespan=ciclo,
        title="Copiloto do CD — API",
        version="2.0.0",
        # Documentação interativa só em desenvolvimento: em produção não se expõe o mapa da API.
        docs_url=None if cfg.producao else "/docs",
        redoc_url=None,
        openapi_url=None if cfg.producao else "/openapi.json",
    )
    app.state.config = cfg
    app.state.limitador = LimitadorJanela()
    app.state.servico = Servico(fonte, ia)

    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(CabecalhosSeguranca)
    if cfg.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(cfg.cors_origins), allow_credentials=False,
                           allow_methods=["GET", "POST", "DELETE"],
                           allow_headers=["content-type", "x-arquivo-nome", CABECALHO_TOKEN, CABECALHO_CLIENTE], max_age=600)
    app.include_router(rotas)

    # ----- erros: mensagem clara para o usuário, detalhe só no log do servidor
    @app.exception_handler(RequestValidationError)
    async def _validacao(_: Request, exc: RequestValidationError):
        campos = sorted({".".join(str(p) for p in e["loc"][1:]) or "corpo" for e in exc.errors()})
        return JSONResponse({"detail": f"Dados inválidos em: {', '.join(campos)}."}, status_code=422)

    @app.exception_handler(ErroBanco)
    async def _banco(_: Request, exc: ErroBanco):
        log.error("banco: %s", exc)
        return JSONResponse({"detail": "Banco de dados indisponível no momento."}, status_code=503)

    @app.exception_handler(llm.ErroIA)
    async def _ia(_: Request, exc: llm.ErroIA):
        log.warning("ia: %s", str(exc)[:300])
        return JSONResponse({"detail": "O Téo não conseguiu responder agora. Tente de novo em instantes."}, status_code=503)

    @app.exception_handler(LookupError)
    async def _nao_encontrado(_: Request, exc: LookupError):
        return JSONResponse({"detail": "Não encontrado."}, status_code=404)

    @app.exception_handler(ValueError)
    async def _valor(_: Request, exc: ValueError):
        # ValueError vem das regras (ex.: "o ajuste deve ficar entre..."): mensagem de negócio, sem dados internos.
        return JSONResponse({"detail": str(exc)[:200]}, status_code=400)

    @app.exception_handler(Exception)
    async def _inesperado(request: Request, exc: Exception):
        if isinstance(exc, HTTPException):
            raise exc
        log.exception("erro inesperado em %s", request.url.path)
        return JSONResponse({"detail": "Erro interno. Tente de novo."}, status_code=500)

    log.info("API pronta: ambiente=%s, dados=%s, cors=%d origem(ns)", cfg.ambiente,
             "banco" if cfg.database_url else "exemplo", len(cfg.cors_origins))
    return app


app = criar_app()
