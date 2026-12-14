from datetime import date, datetime

import pandas as pd
import pytest

from copiloto_cd import ia, llm, regras, relatorio


class ChamadaFalsa:
    """Imita a IA devolvendo respostas fixas, em ordem, e guarda as mensagens recebidas."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.recebidas = []

    def __call__(self, mensagens):
        self.recebidas.append([dict(m) for m in mensagens])
        return self.respostas.pop(0)


FATOS = ["Pedidos em risco: 120", "Valor em risco: R$ 1.234,56", "Próximo corte: 11:00", "Meta: 97,5%"]


def test_detecta_numero_inventado():
    assert llm.numeros_inventados("Há 120 pedidos (R$ 1.234,56) até 11:00, 97,5% da meta.", FATOS) == set()
    assert llm.numeros_inventados("Há 130 pedidos.", FATOS) == {"130"}
    assert llm.numeros_inventados("Meta de 97,6%.", FATOS) == {"97,6"}


def test_texto_valido_passa_e_ia_recebe_os_fatos():
    chamar = ChamadaFalsa("Há 120 pedidos em risco até 11:00.")
    assert llm.redigir("sys", FATOS, chamar) == "Há 120 pedidos em risco até 11:00."
    assert "120" in chamar.recebidas[0][1]["content"]


def test_numero_inventado_pede_correcao_e_aceita_a_segunda():
    chamar = ChamadaFalsa("Há 500 pedidos.", "Há 120 pedidos.")
    assert llm.redigir("sys", FATOS, chamar) == "Há 120 pedidos."
    assert "500" in chamar.recebidas[1][-1]["content"]


def test_numero_inventado_duas_vezes_falha():
    with pytest.raises(llm.ErroIA, match="501"):
        llm.redigir("sys", FATOS, ChamadaFalsa("Há 500.", "Há 501."))


def test_resposta_vazia_falha():
    with pytest.raises(llm.ErroIA):
        llm.redigir("sys", FATOS, ChamadaFalsa(""))


def test_sem_ia_usa_template_e_ia_ruim_cai_no_template():
    texto, origem, aviso = llm.redigir_ou_template("sys", FATOS, lambda: "TEMPLATE", provedor=None)
    assert (texto, origem, aviso) == ("TEMPLATE", "template", None)
    texto, origem, aviso = llm.redigir_ou_template("sys", FATOS, lambda: "TEMPLATE", None,
                                                   chamar=ChamadaFalsa("999", "999"))
    assert texto == "TEMPLATE" and origem == "template" and "999" in aviso


def test_escolhe_gemini_flash_estavel_mais_novo():
    ids = ["models/gemini-2.5-flash", "models/gemini-3.0-flash", "models/gemini-3.0-flash-lite",
           "models/gemini-3.0-flash-preview-0901", "models/gemini-3.0-pro", "models/text-embedding-004",
           "models/gemini-3.0-flash-image"]
    assert llm.escolher_modelo_gemini(ids) == "gemini-3.0-flash"


def test_escolhe_groq_pela_preferencia_ou_o_que_houver():
    assert llm.escolher_modelo_groq(["whisper-large-v3", "llama-3.3-70b-versatile"]) == "llama-3.3-70b-versatile"
    assert llm.escolher_modelo_groq(["whisper-large-v3", "novo-modelo-x"]) == "novo-modelo-x"


def test_sem_variaveis_e_sem_ollama_nao_ha_provedor(monkeypatch):
    for v in ("GEMINI_API_KEY", "GROQ_API_KEY", "COPILOTO_MODELO", "OLLAMA_MODEL"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:9")  # porta fechada
    assert llm.detectar_provedor() is None


# ---------- templates: só números calculados ----------

def _plano():
    transp = pd.DataFrame({"transportadora": ["Cedo"], "horario_corte": ["10:00"]})
    p = pd.DataFrame([{
        "pedido_id": f"p{i}", "marca": "X", "canal": "ecommerce", "transportadora": "Cedo",
        "data_hora_pedido": "2026-12-11", "prazo_prometido": pd.Timestamp("2026-12-14"),
        "status": "aguardando_separacao", "qtd_itens": 1, "valor_total": 100.0} for i in range(15)])
    return regras.calcular_plano(p, transp, 2, 3, datetime(2026, 12, 12, 8))


def test_template_do_plano_usa_so_numeros_dos_fatos():
    plano = _plano()
    texto, origem, _ = ia.gerar_resumo(plano.indicadores, plano.por_corte, provedor=None)
    assert origem == "template"
    assert "3 pedidos estão em risco" in texto
    assert llm.numeros_inventados(texto, ia.montar_fatos(plano.indicadores, plano.por_corte)) == set()


def test_template_do_relatorio_usa_so_numeros_dos_fatos():
    df = pd.DataFrame([
        {"data": "2026-12-12", "turno": "manha", "hora": h, "etapa": e, "volumes": v, "meta_por_hora": 100,
         "pessoas": 5}
        for h, e, v in [(6, "separacao", 90), (6, "conferencia", 100), (7, "separacao", 50), (7, "conferencia", 95)]
    ])
    rel = relatorio.calcular_relatorio(df, date(2026, 12, 12), "manha")
    texto, origem, _ = ia.gerar_relatorio(rel.indicadores, rel.por_etapa, provedor=None)
    assert origem == "template"
    assert texto.startswith("*Relatório do Turno – Manhã 12/12/2026*")
    assert "O que atrasou: Separação" in texto
    assert "Ponto de atenção para o próximo turno:" in texto
    assert llm.numeros_inventados(texto, ia.montar_fatos_relatorio(rel.indicadores, rel.por_etapa)) == set()


# ---------- várias IAs ----------

def _sem_ias(monkeypatch):
    for v in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "COPILOTO_MODELO", "OLLAMA_MODEL"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("OLLAMA_HOST", "http://127.0.0.1:9")


def test_lista_todas_as_ias_configuradas_na_ordem(monkeypatch):
    _sem_ias(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("OPENROUTER_API_KEY", "o")
    modelos = {
        llm.GEMINI_URL: ["models/gemini-3.0-flash", "models/gemini-3.0-pro", "models/text-embedding-004"],
        llm.OPENROUTER_URL: ["deepseek/deepseek-chat:free", "openai/gpt-5", "meta-llama/llama-3.3-70b:free"],
    }
    monkeypatch.setattr(llm, "_listar_modelos", lambda url, chave: modelos[url])
    opcoes, avisos = llm.listar_opcoes()
    assert [o.nome for o in opcoes] == ["Google Gemini", "OpenRouter (grátis)"]
    assert opcoes[0].modelos == ("gemini-3.0-flash", "gemini-3.0-pro") and opcoes[0].padrao == "gemini-3.0-flash"
    assert opcoes[1].modelos == ("deepseek/deepseek-chat:free", "meta-llama/llama-3.3-70b:free")
    assert opcoes[1].provedor("meta-llama/llama-3.3-70b:free").modelo == "meta-llama/llama-3.3-70b:free"
    assert avisos == []


def test_ia_com_problema_nao_derruba_as_outras(monkeypatch):
    _sem_ias(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "ruim")
    monkeypatch.setenv("GROQ_API_KEY", "boa")

    def listar(url, chave):
        if url == llm.GEMINI_URL:
            raise llm.requests.HTTPError("401")
        return ["llama-3.3-70b-versatile"]

    monkeypatch.setattr(llm, "_listar_modelos", listar)
    opcoes, avisos = llm.listar_opcoes()
    assert [o.nome for o in opcoes] == ["Groq"]
    assert len(avisos) == 1 and "Google Gemini" in avisos[0]


def test_chave_digitada_tem_prioridade_sobre_o_ambiente(monkeypatch):
    _sem_ias(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "do-ambiente")
    usadas = []

    def listar(url, chave):
        usadas.append(chave)
        return ["llama-3.3-70b-versatile"]

    monkeypatch.setattr(llm, "_listar_modelos", listar)
    opcoes, _ = llm.listar_opcoes({"GROQ_API_KEY": "  digitada  ", "GEMINI_API_KEY": ""})
    assert [o.nome for o in opcoes] == ["Groq"]
    assert usadas == ["digitada"] and opcoes[0].api_key == "digitada"


# ---------- troca automática de modelo (sobrecarga, lentidão, indisponível) ----------

class _Resp:
    def __init__(self, status, texto="ok"):
        self.status_code = status
        self._texto = texto

    def json(self):
        return {"choices": [{"message": {"content": self._texto}}]}


@pytest.fixture(autouse=True)
def _esquecer_modelos():
    llm._FUNCIONOU.clear()
    yield
    llm._FUNCIONOU.clear()


def _provedor_com_reservas():
    return llm.Provedor("Google Gemini", "https://x", "k", "principal", ("reserva-1", "reserva-2"))


def test_modelo_sobrecarregado_passa_para_a_reserva(monkeypatch):
    usados = []

    def post(url, headers, json, timeout):
        usados.append(json["model"])
        return _Resp(503) if json["model"] == "principal" else _Resp(200, "texto da reserva")

    monkeypatch.setattr(llm.requests, "post", post)
    chamar = llm.chamada_http(_provedor_com_reservas())
    assert chamar([{"role": "user", "content": "oi"}]) == "texto da reserva"
    assert usados == ["principal", "reserva-1"]
    assert chamar.modelo_usado == "reserva-1"
    # a próxima chamada já começa pelo modelo que funcionou
    chamar([{"role": "user", "content": "de novo"}])
    assert usados[-1] == "reserva-1" and len(usados) == 3


def test_modelo_lento_passa_para_a_reserva(monkeypatch):
    def post(url, headers, json, timeout):
        if json["model"] == "principal":
            raise llm.requests.Timeout()
        return _Resp(200)

    monkeypatch.setattr(llm.requests, "post", post)
    assert llm.chamada_http(_provedor_com_reservas())([{"role": "user", "content": "oi"}]) == "ok"


def test_todos_sobrecarregados_vira_erro_claro(monkeypatch):
    monkeypatch.setattr(llm.requests, "post", lambda url, headers, json, timeout: _Resp(503))
    with pytest.raises(llm.ErroIA, match="sobrecarregado"):
        llm.chamada_http(_provedor_com_reservas())([{"role": "user", "content": "oi"}])


def test_chave_errada_nao_tenta_outros_modelos(monkeypatch):
    usados = []

    def post(url, headers, json, timeout):
        usados.append(json["model"])
        return _Resp(401)

    monkeypatch.setattr(llm.requests, "post", post)
    with pytest.raises(llm.ErroIA, match="chave"):
        llm.chamada_http(_provedor_com_reservas())([{"role": "user", "content": "oi"}])
    assert usados == ["principal"]


def test_origem_mostra_o_modelo_que_respondeu(monkeypatch):
    monkeypatch.setattr(llm.requests, "post",
                        lambda url, headers, json, timeout: _Resp(503) if json["model"] == "principal"
                        else _Resp(200, "Texto sem números."))
    texto, origem, aviso = llm.redigir_ou_template("s", ["fato"], lambda: "template", _provedor_com_reservas())
    assert origem == "Google Gemini · reserva-1" and aviso is None


def test_reservas_do_gemini_preferem_lite():
    modelos = ("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3-flash-preview", "gemini-3.6-flash",
               "gemini-2.5-pro", "gemini-3.5-transcribe")
    assert llm.modelos_reserva("Google Gemini", modelos, "gemini-3.8-flash") == ("gemini-3.5-flash-lite",
                                                                                 "gemini-3.6-flash")


def test_nova_chamada_ja_comeca_pelo_modelo_que_funcionou(monkeypatch):
    usados = []

    def post(url, headers, json, timeout):
        usados.append(json["model"])
        return _Resp(503) if json["model"] == "principal" else _Resp(200)

    monkeypatch.setattr(llm.requests, "post", post)
    llm.chamada_http(_provedor_com_reservas())([{"role": "user", "content": "1"}])
    llm.chamada_http(_provedor_com_reservas())([{"role": "user", "content": "2"}])  # chamada nova
    assert usados == ["principal", "reserva-1", "reserva-1"]
