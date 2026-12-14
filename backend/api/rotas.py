"""Rotas HTTP. Toda entrada é validada aqui (tipo, faixa e tamanho) antes de chegar às regras.

Grupos de limite de uso: "geral" (telas) e "ia" (chat e textos da IA, mais caros).
"""

from __future__ import annotations

from datetime import date, time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator

from api.seguranca import exigir_acesso
from api.servicos import Servico

rotas = APIRouter(prefix="/api")

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# Entradas do plano, com as mesmas faixas da interface.
Pessoas = Annotated[int, Query(ge=0, le=500, description="Pessoas na separação")]
Ritmo = Annotated[float, Query(ge=0, le=500, description="Pedidos por pessoa por hora")]
Hora = Annotated[time, Query(description="Hora de referência, HH:MM")]
Dia = Annotated[date | None, Query(description="Dia do turno, AAAA-MM-DD")]
Turno = Annotated[Literal["manha", "tarde", "noite"] | None, Query()]


def servico(request: Request) -> Servico:
    return request.app.state.servico


Geral = Depends(exigir_acesso("geral"))
IA = Depends(exigir_acesso("ia"))


@rotas.get("/saude", tags=["sistema"])
def saude() -> dict:
    """Usado pelo Render para saber se a API está de pé. Não expõe nada da operação."""
    return {"ok": True}


@rotas.get("/status", tags=["sistema"], dependencies=[Geral])
def status(s: Servico = Depends(servico)) -> dict:
    return s.status()


@rotas.get("/plano", tags=["plano"], dependencies=[Geral])
def plano(pessoas: Pessoas = 8, ritmo: Ritmo = 15, hora: Hora = time(8, 0),
          so_risco: bool = False, limite: Annotated[int, Query(ge=1, le=500)] = 200,
          s: Servico = Depends(servico)) -> dict:
    return s.plano_json(pessoas, ritmo, hora, so_risco, limite)


@rotas.get("/plano/resumo", tags=["plano"], dependencies=[IA])
def resumo(pessoas: Pessoas = 8, ritmo: Ritmo = 15, hora: Hora = time(8, 0), s: Servico = Depends(servico)) -> dict:
    return s.resumo_json(pessoas, ritmo, hora)


@rotas.get("/plano/simulacao", tags=["plano"], dependencies=[Geral])
def simulacao(pessoas: Pessoas = 8, ritmo: Ritmo = 15, hora: Hora = time(8, 0),
              ajuste: Annotated[int, Query(ge=-20, le=20)] = 0,
              ritmo_simulado: Annotated[float | None, Query(ge=0, le=500)] = None,
              s: Servico = Depends(servico)) -> dict:
    return s.simulacao_json(pessoas, ritmo, hora, ajuste, ritmo if ritmo_simulado is None else ritmo_simulado)


@rotas.get("/plano/excel", tags=["plano"], dependencies=[IA])
def plano_excel(pessoas: Pessoas = 8, ritmo: Ritmo = 15, hora: Hora = time(8, 0),
                s: Servico = Depends(servico)) -> Response:
    conteudo, nome = s.plano_xlsx(pessoas, ritmo, hora)
    return Response(conteudo, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@rotas.get("/relatorio/turnos", tags=["relatorio"], dependencies=[Geral])
def turnos(s: Servico = Depends(servico)) -> list[dict]:
    return s.turnos_json()


@rotas.get("/relatorio", tags=["relatorio"], dependencies=[Geral])
def relatorio(data: Dia = None, turno: Turno = None, s: Servico = Depends(servico)) -> dict:
    return s.relatorio_json(data, turno)


@rotas.get("/relatorio/texto", tags=["relatorio"], dependencies=[IA])
def relatorio_texto(data: Dia = None, turno: Turno = None, s: Servico = Depends(servico)) -> dict:
    return s.texto_relatorio_json(data, turno)


@rotas.get("/relatorio/excel", tags=["relatorio"], dependencies=[IA])
def relatorio_excel(data: Dia = None, turno: Turno = None, s: Servico = Depends(servico)) -> Response:
    conteudo, nome = s.relatorio_xlsx(data, turno)
    return Response(conteudo, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{nome}"'})


class Pergunta(BaseModel):
    pergunta: str = Field(min_length=2, max_length=400)
    pessoas: int = Field(8, ge=0, le=500)
    ritmo: float = Field(15, ge=0, le=500)
    hora: time = time(8, 0)
    data: date | None = None
    turno: Literal["manha", "tarde", "noite"] | None = None

    model_config = {"extra": "forbid"}  # campo desconhecido = erro (ninguém injeta "modelo" ou "chave")

    @field_validator("pergunta")
    @classmethod
    def limpar(cls, v: str) -> str:
        # Remove caracteres de controle (exceto quebra de linha); a pergunta vai para a IA como texto puro.
        v = "".join(ch for ch in v if ch == "\n" or ch.isprintable()).strip()
        if len(v) < 2:
            raise ValueError("escreva uma pergunta")
        return v


@rotas.post("/perguntas", tags=["chat"], dependencies=[IA])
def perguntar(corpo: Pergunta, s: Servico = Depends(servico)) -> dict:
    try:
        return s.perguntar_json(corpo.pergunta, corpo.pessoas, corpo.ritmo, corpo.hora, corpo.data, corpo.turno)
    except PermissionError:
        raise HTTPException(status_code=503, detail="O Téo está fora do ar agora. Tente de novo mais tarde.") from None
