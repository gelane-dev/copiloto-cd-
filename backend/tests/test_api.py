"""Contrato e segurança da API (sem rede, sem banco, sem IA real)."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from api.config import Config, ConfiguracaoInvalida
from api.main import criar_app
from api.seguranca import LimitadorJanela, token_valido
from api.servicos import GerenteIA
from repositorio.exemplo import FonteExemplo

TOKEN = "t" * 40
DIA = date(2026, 12, 14)


class SemIA(GerenteIA):
    def provedor(self):
        return None


def cliente(**cfg) -> TestClient:
    base = {"ambiente": "desenvolvimento", "api_token": TOKEN, "limite_perguntas_min": 3, "limite_geral_min": 50}
    app = criar_app(Config(**(base | cfg)), FonteExemplo(DIA), SemIA())
    return TestClient(app)


H = {"x-api-token": TOKEN}


# ---------- acesso

def test_saude_e_publica_e_nao_expoe_dados():
    r = cliente().get("/api/saude")
    assert r.status_code == 200 and r.json() == {"ok": True}


@pytest.mark.parametrize("rota", ["/api/status", "/api/plano", "/api/relatorio", "/api/relatorio/turnos"])
def test_sem_token_e_recusado(rota):
    assert cliente().get(rota).status_code == 401


def test_token_errado_e_recusado():
    assert cliente().get("/api/plano", headers={"x-api-token": "x" * 40}).status_code == 401


def test_comparacao_de_token():
    assert token_valido(TOKEN, TOKEN) and not token_valido(None, TOKEN) and not token_valido("a", TOKEN)
    assert token_valido(None, None)  # desenvolvimento sem token


# ---------- conteúdo

def test_plano_usa_a_data_de_referencia_e_traz_a_decisao():
    j = cliente().get("/api/plano?pessoas=8&ritmo=15&hora=08:00", headers=H).json()
    assert j["data_referencia"] == "2026-12-14"
    assert j["decisao"]["titulo"] == "Faltam 2 pessoas na separação"
    assert j["indicadores"]["pedidos_em_risco"] == 417
    assert j["fila"]["total"] == 1278 and len(j["fila"]["itens"]) == 200


def test_fila_nao_traz_dados_de_cliente():
    item = cliente().get("/api/plano?limite=1", headers=H).json()["fila"]["itens"][0]
    assert set(item) == {"posicao", "pedido_id", "marca", "canal", "transportadora", "horario_corte",
                         "prazo_prometido", "qtd_itens", "valor_total", "status", "em_risco"}


def test_resumo_sem_ia_usa_texto_padrao():
    j = cliente().get("/api/plano/resumo", headers=H).json()
    assert j["origem"] == "template" and "417" in j["texto"]


def test_simulacao_com_mais_gente_reduz_risco():
    j = cliente().get("/api/plano/simulacao?ajuste=2", headers=H).json()
    assert j["risco_depois"] < j["risco_antes"]


def test_relatorio_e_turnos():
    c = cliente()
    turnos = c.get("/api/relatorio/turnos", headers=H).json()
    assert turnos[0]["nome"].startswith("Noite")
    j = c.get(f"/api/relatorio?data={turnos[0]['data']}&turno={turnos[0]['turno']}", headers=H).json()
    assert j["decisao"]["titulo"] == "Conferência ficou em 87% da meta"


def test_excel_do_plano():
    r = cliente().get("/api/plano/excel", headers=H)
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert "attachment" in r.headers["content-disposition"]


# ---------- validação de entrada

@pytest.mark.parametrize("query", ["pessoas=-1", "pessoas=9999", "ritmo=abc", "hora=25:00", "limite=100000"])
def test_entradas_fora_da_faixa(query):
    r = cliente().get(f"/api/plano?{query}", headers=H)
    assert r.status_code == 422 and "Dados inválidos" in r.json()["detail"]


def test_turno_inexistente():
    r = cliente().get("/api/relatorio?data=1999-01-01&turno=noite", headers=H)
    assert r.status_code == 404


def test_pergunta_rejeita_campos_extras_e_texto_gigante():
    c = cliente()
    assert c.post("/api/perguntas", headers=H, json={"pergunta": "oi?", "modelo": "outro"}).status_code == 422
    assert c.post("/api/perguntas", headers=H, json={"pergunta": "x" * 401}).status_code == 422


def test_chat_sem_ia_avisa():
    r = cliente().post("/api/perguntas", headers=H, json={"pergunta": "Quantos pedidos em risco?"})
    assert r.status_code == 503 and "fora do ar" in r.json()["detail"]


# ---------- limite de uso e cabeçalhos

def test_limite_de_perguntas_por_minuto():
    c = cliente()
    codigos = [c.post("/api/perguntas", headers=H, json={"pergunta": "Quantos?"}).status_code for _ in range(5)]
    assert codigos[:3] == [503, 503, 503] and codigos[3:] == [429, 429]


def test_limite_separado_por_cliente():
    lim = LimitadorJanela()
    assert lim.permitir("a", 1)[0] and not lim.permitir("a", 1)[0]
    assert lim.permitir("b", 1)[0]


def test_cabecalhos_de_seguranca():
    h = cliente().get("/api/saude").headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in h["content-security-policy"] and h["cache-control"] == "no-store"


def test_erro_nao_vaza_detalhes():
    class Quebrada:
        def carregar(self):
            raise RuntimeError("senha=segredo host=db.interno")

    c = TestClient(criar_app(Config(api_token=TOKEN), Quebrada(), SemIA()), raise_server_exceptions=False)
    r = c.get("/api/plano", headers=H)
    assert r.status_code == 500 and "segredo" not in r.text and "db.interno" not in r.text


# ---------- configuração de produção

def test_producao_exige_token_forte_banco_e_cors_https():
    with pytest.raises(ConfiguracaoInvalida):
        Config(ambiente="producao", api_token="curto", database_url="postgresql://x").validar()
    with pytest.raises(ConfiguracaoInvalida):
        Config(ambiente="producao", api_token=TOKEN).validar()
    with pytest.raises(ConfiguracaoInvalida):
        Config(ambiente="producao", api_token=TOKEN, database_url="postgresql://x", cors_origins=("*",)).validar()
    Config(ambiente="producao", api_token=TOKEN, database_url="postgresql://x",
           cors_origins=("https://copiloto.vercel.app",)).validar()


def test_producao_esconde_documentacao():
    app = criar_app(Config(ambiente="producao", api_token=TOKEN, database_url="postgresql://x?sslmode=require"),
                    FonteExemplo(DIA), SemIA())
    assert TestClient(app).get("/docs").status_code == 404


def test_banco_sem_tls_e_recusado():
    from repositorio.postgres import ErroBanco, FontePostgres
    with pytest.raises(ErroBanco):
        FontePostgres("postgresql://u:p@h/db?sslmode=disable")
    assert "sslmode=require" in FontePostgres("postgresql://u:p@h/db")._url
