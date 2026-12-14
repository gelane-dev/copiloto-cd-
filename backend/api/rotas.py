"""Rotas HTTP. Toda entrada é validada aqui (tipo, faixa e tamanho) antes de chegar às regras.

Grupos de limite de uso: "geral" (telas), "texto" (resumos, relatórios e Excel), "ia" (chat)
e "planilha" (envio de arquivo).
Cada dependência de acesso devolve o identificador anônimo do visitante, usado para prender a
planilha enviada a quem a enviou.
"""

from __future__ import annotations

from datetime import date, time
from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator

from api.seguranca import exigir_acesso
from api.servicos import Servico
from copiloto_cd import importar

rotas = APIRouter(prefix="/api")

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# Entradas do plano, com as mesmas faixas da interface.
Pessoas = Annotated[int, Query(ge=0, le=500, description="Pessoas na separação")]
Ritmo = Annotated[float, Query(ge=0, le=500, description="Pedidos por pessoa por hora")]
Hora = Annotated[time, Query(description="Hora de referência, HH:MM")]
Dia = Annotated[date | None, Query(description="Dia do turno, AAAA-MM-DD")]
Turno = Annotated[Literal["manha", "tarde", "noite"] | None, Query()]
PADRAO_ID = r"^[A-Za-z0-9_-]{16,64}$"
PlanilhaQ = Annotated[str | None, Query(pattern=PADRAO_ID, description="Id da planilha enviada pelo gestor")]
PlanilhaP = Annotated[str, Path(pattern=PADRAO_ID)]
CampoPlanilha = Literal["pedido_id", "transportadora", "status", "prazo_prometido", "data_hora_pedido",
                        "marca", "canal", "qtd_itens", "valor_total", "horario_corte"]
assert set(CampoPlanilha.__args__) == set(importar.CAMPOS)


def servico(request: Request) -> Servico:
    return request.app.state.servico


Geral = Depends(exigir_acesso("geral"))
IA = Depends(exigir_acesso("ia"))
Texto = Depends(exigir_acesso("texto"))
Envio = Depends(exigir_acesso("planilha"))


@rotas.get("/saude", tags=["sistema"])
def saude() -> dict:
    """Usado pelo Render (e pelo aviso que mantém a API acordada). Não expõe nada da operação."""
    return {"ok": True}


@rotas.get("/status", tags=["sistema"], dependencies=[Geral])
def status(s: Servico = Depends(servico)) -> dict:
    return s.status()


@rotas.get("/plano", tags=["plano"])
def plano(pessoas: Pessoas = 8, ritmo: Ritmo = 15, hora: Hora = time(8, 0),
          so_risco: bool = False, limite: Annotated[int, Query(ge=1, le=500)] = 200,
          planilha: PlanilhaQ = None, cliente: str = Geral, s: Servico = Depends(servico)) -> dict:
    return s.plano_json(pessoas, ritmo, hora, so_risco, limite, planilha, cliente)


@rotas.get("/plano/resumo", tags=["plano"])
def resumo(pessoas: Pessoas = 8, ritmo: Ritmo = 15, hora: Hora = time(8, 0), planilha: PlanilhaQ = None,
           cliente: str = Texto, s: Servico = Depends(servico)) -> dict:
    return s.resumo_json(pessoas, ritmo, hora, planilha, cliente)


@rotas.get("/plano/simulacao", tags=["plano"])
def simulacao(pessoas: Pessoas = 8, ritmo: Ritmo = 15, hora: Hora = time(8, 0),
              ajuste: Annotated[int, Query(ge=-20, le=20)] = 0,
              ritmo_simulado: Annotated[float | None, Query(ge=0, le=500)] = None,
              planilha: PlanilhaQ = None, cliente: str = Geral, s: Servico = Depends(servico)) -> dict:
    return s.simulacao_json(pessoas, ritmo, hora, ajuste, ritmo if ritmo_simulado is None else ritmo_simulado,
                            planilha, cliente)


@rotas.get("/plano/excel", tags=["plano"])
def plano_excel(pessoas: Pessoas = 8, ritmo: Ritmo = 15, hora: Hora = time(8, 0), planilha: PlanilhaQ = None,
                cliente: str = Texto, s: Servico = Depends(servico)) -> Response:
    conteudo, nome = s.plano_xlsx(pessoas, ritmo, hora, planilha, cliente)
    return Response(conteudo, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@rotas.get("/relatorio/turnos", tags=["relatorio"], dependencies=[Geral])
def turnos(s: Servico = Depends(servico)) -> list[dict]:
    return s.turnos_json()


@rotas.get("/relatorio", tags=["relatorio"], dependencies=[Geral])
def relatorio(data: Dia = None, turno: Turno = None, s: Servico = Depends(servico)) -> dict:
    return s.relatorio_json(data, turno)


@rotas.get("/relatorio/texto", tags=["relatorio"], dependencies=[Texto])
def relatorio_texto(data: Dia = None, turno: Turno = None, s: Servico = Depends(servico)) -> dict:
    return s.texto_relatorio_json(data, turno)


@rotas.get("/relatorio/excel", tags=["relatorio"], dependencies=[Texto])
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
    planilha: str | None = Field(None, pattern=PADRAO_ID)

    model_config = {"extra": "forbid"}  # campo desconhecido = erro (ninguém injeta "modelo" ou "chave")

    @field_validator("pergunta")
    @classmethod
    def limpar(cls, v: str) -> str:
        # Remove caracteres de controle (exceto quebra de linha); a pergunta vai para a IA como texto puro.
        v = "".join(ch for ch in v if ch == "\n" or ch.isprintable()).strip()
        if len(v) < 2:
            raise ValueError("escreva uma pergunta")
        return v


@rotas.post("/perguntas", tags=["chat"])
def perguntar(corpo: Pergunta, cliente: str = IA, s: Servico = Depends(servico)) -> dict:
    try:
        return s.perguntar_json(corpo.pergunta, corpo.pessoas, corpo.ritmo, corpo.hora, corpo.data, corpo.turno,
                                corpo.planilha, cliente)
    except PermissionError:
        raise HTTPException(status_code=503, detail="O Téo está fora do ar agora. Tente de novo mais tarde.") from None


# ---------------------------------------------------------------- planilha do gestor

@rotas.post("/planilhas", tags=["planilha"], status_code=201)
async def enviar_planilha(request: Request, cliente: str = Envio, s: Servico = Depends(servico)) -> dict:
    """Recebe o arquivo como corpo bruto (sem multipart) e o nome no cabeçalho X-Arquivo-Nome."""
    tamanho = request.headers.get("content-length")
    if tamanho and tamanho.isdigit() and int(tamanho) > importar.LIMITE_BYTES:
        raise HTTPException(status_code=413, detail="O arquivo passa de 4 MB.")
    partes, total = [], 0
    async for parte in request.stream():
        total += len(parte)
        if total > importar.LIMITE_BYTES:
            raise HTTPException(status_code=413, detail="O arquivo passa de 4 MB.")
        partes.append(parte)
    nome = unquote(request.headers.get("x-arquivo-nome", "planilha"))[:200]  # o site envia o nome codificado
    try:
        return await run_in_threadpool(s.enviar_planilha, cliente, b"".join(partes), nome)
    except importar.ErroPlanilha as e:
        raise HTTPException(status_code=422, detail=str(e)) from None


class Ajustes(BaseModel):
    mapeamento: dict[CampoPlanilha, Annotated[str, Field(max_length=200)] | None] | None = None
    cortes: dict[Annotated[str, Field(max_length=60)], Annotated[str, Field(max_length=5)]] | None = Field(
        None, max_length=200)

    model_config = {"extra": "forbid"}


@rotas.get("/planilhas/{id_}", tags=["planilha"])
def ver_planilha(id_: PlanilhaP, cliente: str = Geral, s: Servico = Depends(servico)) -> dict:
    return s.ver_planilha(id_, cliente)


@rotas.post("/planilhas/{id_}/ajustes", tags=["planilha"])
def ajustar_planilha(id_: PlanilhaP, corpo: Ajustes, cliente: str = Geral, s: Servico = Depends(servico)) -> dict:
    try:
        return s.ajustar_planilha(id_, cliente, corpo.mapeamento, corpo.cortes)
    except importar.ErroPlanilha as e:
        raise HTTPException(status_code=422, detail=str(e)) from None


@rotas.delete("/planilhas/{id_}", tags=["planilha"], status_code=204)
def remover_planilha(id_: PlanilhaP, cliente: str = Geral, s: Servico = Depends(servico)) -> Response:
    s.remover_planilha(id_, cliente)
    return Response(status_code=204)
