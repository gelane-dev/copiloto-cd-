"""Camadas de segurança da API.

1. Token de serviço: só o servidor do frontend (Vercel) conhece o API_TOKEN. O navegador nunca o vê,
   porque fala com o Vercel, que repassa a chamada para cá (padrão "backend for frontend").
2. Limite de requisições por cliente (janela deslizante de 60 s), mais rígido no chat com IA.
3. Cabeçalhos de segurança em toda resposta e nada de detalhes internos em mensagens de erro.
"""

from __future__ import annotations

import hashlib
import hmac
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware

CABECALHO_TOKEN = "x-api-token"
CABECALHO_CLIENTE = "x-cliente-id"  # identificador anônimo do visitante, enviado pelo servidor do frontend

CABECALHOS_SEGURANCA = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
    "Cache-Control": "no-store",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def token_valido(recebido: str | None, esperado: str | None) -> bool:
    """Comparação em tempo constante (não deixa descobrir o token medindo o tempo de resposta)."""
    if not esperado:
        return True  # desenvolvimento sem token configurado
    if not recebido:
        return False
    return hmac.compare_digest(recebido.encode(), esperado.encode())


def identificar_cliente(request: Request, token_ok: bool) -> str:
    """Chave do limite de uso. Só confia no X-Cliente-Id vindo de quem tem o token (o servidor do frontend);
    sem isso, usa o IP da conexão. O valor é transformado em hash: a API não guarda IP de ninguém."""
    bruto = request.headers.get(CABECALHO_CLIENTE) if token_ok else None
    if not bruto:
        bruto = request.client.host if request.client else "desconhecido"
    return hashlib.sha256(bruto[:200].encode()).hexdigest()[:16]


class LimitadorJanela:
    """Limite de N chamadas por 60 s por (cliente, grupo). Em memória: suficiente para uma instância."""

    def __init__(self, janela_s: float = 60.0, max_chaves: int = 10_000):
        self.janela = janela_s
        self.max_chaves = max_chaves
        self._eventos: dict[str, deque[float]] = defaultdict(deque)
        self._trava = threading.Lock()

    def permitir(self, chave: str, limite: int) -> tuple[bool, int]:
        """(permitido, segundos até liberar)."""
        agora = time.monotonic()
        with self._trava:
            if len(self._eventos) > self.max_chaves:  # proteção de memória contra enxurrada de chaves
                self._eventos.clear()
            fila = self._eventos[chave]
            while fila and agora - fila[0] > self.janela:
                fila.popleft()
            if len(fila) >= limite:
                return False, max(1, int(self.janela - (agora - fila[0])) + 1)
            fila.append(agora)
            return True, 0


class CabecalhosSeguranca(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        resposta = await call_next(request)
        for nome, valor in CABECALHOS_SEGURANCA.items():
            resposta.headers.setdefault(nome, valor)
        if "server" in resposta.headers:
            del resposta.headers["server"]
        return resposta


def exigir_acesso(grupo: str):
    """Dependência do FastAPI: confere o token e aplica o limite do grupo:
    "geral" (telas), "texto" (resumos, relatórios e Excel), "ia" (chat) ou "planilha" (envio de arquivo)."""

    def _dep(request: Request) -> str:
        cfg = request.app.state.config
        token_ok = token_valido(request.headers.get(CABECALHO_TOKEN), cfg.api_token)
        if not token_ok:
            raise HTTPException(status_code=401, detail="Acesso não autorizado.")
        cliente = identificar_cliente(request, token_ok and bool(cfg.api_token))
        limite = {"ia": cfg.limite_perguntas_min, "texto": cfg.limite_textos_min,
                  "planilha": cfg.limite_planilhas_min}.get(grupo, cfg.limite_geral_min)
        ok, espera = request.app.state.limitador.permitir(f"{grupo}:{cliente}", limite)
        if not ok:
            raise HTTPException(status_code=429, detail=f"Muitas solicitações. Tente de novo em {espera} s.",
                                headers={"Retry-After": str(espera)})
        return cliente

    return _dep
