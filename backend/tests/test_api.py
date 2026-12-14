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


# ---------- planilha do gestor

CSV = ("Nº Pedido;Cliente;Transportadora;Situação;Prazo;Valor\n"
       "1;Maria;Ipê Express;Pendente;14/12/2026;R$ 100,00\n"
       "2;João;Nova Log;Pendente;14/12/2026;R$ 50,00\n").encode()


def enviar(c, conteudo=CSV, nome="pedidos.csv", headers=H):
    return c.post("/api/planilhas", content=conteudo, headers={**headers, "x-arquivo-nome": nome})


def test_planilha_fluxo_completo():
    c = cliente()
    r = enviar(c)
    assert r.status_code == 201
    j = r.json()
    assert j["pedidos"] == 2 and j["faltam_cortes"] == ["Nova Log"] and not j["pronta"]
    assert "Cliente" in j["colunas"] and all(f["coluna"] != "Cliente" for f in j["campos"])
    # sem corte, o plano avisa o que falta
    r = c.get(f"/api/plano?planilha={j['id']}", headers=H)
    assert r.status_code == 400 and "horário de corte" in r.json()["detail"]
    j = c.post(f"/api/planilhas/{j['id']}/ajustes", headers=H, json={"cortes": {"Nova Log": "17:00"}}).json()
    assert j["pronta"]
    plano = c.get(f"/api/plano?planilha={j['id']}&pessoas=1&ritmo=1", headers=H).json()
    assert plano["origem"] == "planilha" and plano["fila"]["total"] == 2
    assert {i["pedido_id"] for i in plano["fila"]["itens"]} == {"1", "2"}
    assert "Maria" not in str(plano)
    assert c.delete(f"/api/planilhas/{j['id']}", headers=H).status_code == 204
    assert c.get(f"/api/plano?planilha={j['id']}", headers=H).status_code == 404


def test_planilha_e_so_de_quem_enviou():
    c = cliente()
    id_ = enviar(c, headers={**H, "x-cliente-id": "visitante-a"}).json()["id"]
    outro = {**H, "x-cliente-id": "visitante-b"}
    assert c.get(f"/api/planilhas/{id_}", headers=outro).status_code == 404
    assert c.get(f"/api/plano?planilha={id_}", headers=outro).status_code == 404
    assert c.get(f"/api/planilhas/{id_}", headers={**H, "x-cliente-id": "visitante-a"}).status_code == 200


def test_planilha_ajuste_de_coluna_valida_entrada():
    c = cliente()
    id_ = enviar(c).json()["id"]
    url = f"/api/planilhas/{id_}/ajustes"
    assert c.post(url, headers=H, json={"mapeamento": {"marca": "Cliente"}}).status_code == 200
    assert c.post(url, headers=H, json={"mapeamento": {"marca": "Não existe"}}).status_code == 400
    assert c.post(url, headers=H, json={"mapeamento": {"senha": "Cliente"}}).status_code == 422
    assert c.post(url, headers=H, json={"cortes": {"Nova Log": "99:99"}}).status_code == 400
    assert c.post(url, headers=H, json={"mapeamento": {"marca": "Transportadora"}}).status_code == 400


def test_planilha_invalida_e_grande_demais():
    c = cliente()
    r = enviar(c, conteudo=b"\x00\x01lixo binario")
    assert r.status_code == 422
    r = enviar(c, conteudo=b"a" * (4 * 1024 * 1024 + 10))
    assert r.status_code == 413


def test_planilha_id_com_formato_invalido():
    assert cliente().get("/api/plano?planilha=../../etc", headers=H).status_code == 422


# ---------- chat rápido, cache e aquecimento

class IAFalsa(GerenteIA):
    def provedor(self):
        from copiloto_cd.llm import Provedor
        return Provedor("Falsa", "http://x", "k", "modelo-falso")


def test_chat_usa_uma_chamada_e_cache(monkeypatch):
    chamadas = []

    def fabrica(prov, max_tokens=None):
        def chamar(mensagens):
            chamadas.append(mensagens)
            return "Tem 417 pedidos em risco."
        return chamar

    monkeypatch.setattr("copiloto_cd.llm.chamada_http", fabrica)
    app = criar_app(Config(api_token=TOKEN), FonteExemplo(DIA), IAFalsa())
    c = TestClient(app)
    corpo = {"pergunta": "Quantos pedidos em risco?"}
    r1 = c.post("/api/perguntas", headers=H, json=corpo).json()
    r2 = c.post("/api/perguntas", headers=H, json={"pergunta": "quantos   PEDIDOS em risco?"}).json()
    assert r1["texto"] == r2["texto"] == "Tem 417 pedidos em risco." and len(chamadas) == 1


def test_aquecer_prepara_textos_e_perguntas(monkeypatch):
    n = []
    monkeypatch.setattr("copiloto_cd.llm.chamada_http", lambda prov, max_tokens=None: (lambda m: n.append(1) or "ok"))
    app = criar_app(Config(api_token=TOKEN), FonteExemplo(DIA), IAFalsa())
    s = app.state.servico
    assert s.aquecer() == 5
    antes = len(n)
    assert s.aquecer() == 5 and len(n) == antes  # segunda vez: tudo do cache
