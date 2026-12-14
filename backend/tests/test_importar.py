"""Importação de planilhas do gestor em formatos e jeitos diferentes."""

import io
import json
from datetime import date, datetime

import pandas as pd
import pytest

from copiloto_cd import importar, regras
from copiloto_cd.importar import ErroPlanilha

DIA = date(2026, 12, 14)

CSV_BAGUNCADO = """Relatório de pedidos - CD Sul;;;;;;;
Gerado em 14/12/2026;;;;;;;
;;;;;;;
Nº Pedido;Cliente;CPF;Transportadora;Situação;Prazo de entrega;Valor (R$);Qtd
1001;Maria Silva;123.456.789-00;Ipê Express;Aguardando separação;14/12/2026;"R$ 1.234,56";3
1002;João Souza;987.654.321-00;Rota Aurora;Separado;15/12/2026;"R$ 99,90";1
1003;Ana Lima;111.222.333-44;Transportadora Nova;PENDENTE;13/12/2026;"R$ 10,00";2
1004;Rui Alves;555.666.777-88;Ipê Express;Cancelado;14/12/2026;"R$ 50,00";1
1005;Bia Reis;999.888.777-66;Ipê Express;Expedido;12/12/2026;"R$ 70,00";1
"""


def organizar(conteudo: bytes, nome: str):
    leitura = importar.ler(conteudo, nome)
    mapa = importar.sugerir_mapeamento(leitura.tabela)
    return leitura, mapa, importar.organizar(leitura.tabela, mapa, DIA)


def test_csv_brasileiro_com_titulo_acima_do_cabecalho():
    leitura, mapa, r = organizar(CSV_BAGUNCADO.encode("cp1252"), "pedidos.csv")
    assert mapa["pedido_id"] == "Nº Pedido" and mapa["transportadora"] == "Transportadora"
    assert mapa["status"] == "Situação" and mapa["prazo_prometido"] == "Prazo de entrega"
    assert mapa["valor_total"] == "Valor (R$)" and mapa["qtd_itens"] == "Qtd"
    p = r.pedidos.set_index("pedido_id")
    assert list(p.index) == ["1001", "1002", "1003", "1005"]  # cancelado saiu
    assert p.loc["1001", "valor_total"] == 1234.56 and p.loc["1001", "status"] == "aguardando_separacao"
    assert p.loc["1003", "status"] == "aguardando_separacao" and p.loc["1005", "status"] == "expedido"
    assert p.loc["1002", "prazo_prometido"] == pd.Timestamp("2026-12-15")
    assert r.descartados == 1


def test_dados_pessoais_sao_descartados():
    _, mapa, r = organizar(CSV_BAGUNCADO.encode(), "pedidos.csv")
    assert "Cliente" not in mapa.values() and "CPF" not in mapa.values()
    texto = r.pedidos.to_csv()
    assert "Maria" not in texto and "123.456" not in texto


def test_linha_por_item_vira_um_pedido():
    csv = "pedido,transportadora,status,valor,qtd\nA-1,Lince Log,novo,10,1\nA-1,Lince Log,novo,15,2\nA-2,Lince Log,novo,5,1\n"
    _, _, r = organizar(csv.encode(), "itens.csv")
    p = r.pedidos.set_index("pedido_id")
    assert len(p) == 2 and p.loc["A-1", "valor_total"] == 25 and p.loc["A-1", "qtd_itens"] == 3
    assert any("uma linha por item" in a for a in r.avisos)


def test_excel_com_varias_abas_escolhe_a_de_pedidos():
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame({"Observação": ["planilha do turno"]}).to_excel(w, sheet_name="Capa", index=False)
        pd.DataFrame({"Pedido": ["P1", "P2"], "Transportadora": ["Lince Log", "Rota Aurora"],
                      "Status": ["Em separação", "Conferido"],
                      "Prazo": [datetime(2026, 12, 14), datetime(2026, 12, 16)],
                      "Total": [100.5, 200], "Marca": ["Bruma", "Casa Ocre"],
                      "Corte": ["14:00", "14h"]}).to_excel(w, sheet_name="Pedidos", index=False)
    leitura, mapa, r = organizar(buf.getvalue(), "turno.xlsx")
    assert leitura.aba == "Pedidos" and mapa["horario_corte"] == "Corte"
    assert list(r.pedidos["status"]) == ["em_separacao", "conferido"]
    assert r.cortes_planilha == {"Lince Log": "14:00", "Rota Aurora": "14:00"}


def test_ods_e_json():
    buf = io.BytesIO()
    pd.DataFrame({"pedido": ["X1"], "transportadora": ["Ipê Express"], "situacao": ["aguardando"]}).to_excel(
        buf, engine="odf", index=False)
    _, _, r = organizar(buf.getvalue(), "pedidos.ods")
    assert r.pedidos.loc[0, "pedido_id"] == "X1"
    dados = {"pedidos": [{"order_id": "J1", "carrier": "Rota Aurora", "status": "pending", "amount": "1,234.50"}]}
    _, _, r = organizar(json.dumps(dados).encode(), "api.json")
    assert r.pedidos.loc[0, "transportadora"] == "Rota Aurora" and r.pedidos.loc[0, "valor_total"] == 1234.5


def test_datas_seriais_do_excel_e_iso():
    s = importar._datas(pd.Series([46370, "2026-12-14", "14/12/2026 10:30", None]))
    assert s[0] == pd.Timestamp("2026-12-14") and s[1] == pd.Timestamp("2026-12-14")
    assert s[2] == pd.Timestamp("2026-12-14 10:30") and pd.isna(s[3])


@pytest.mark.parametrize("valor,esperado", [("R$ 1.234,56", 1234.56), ("1,234.56", 1234.56), ("99,9", 99.9),
                                            (42, 42.0), ("1.000.000", 1000000.0), ("abc", None)])
def test_valores_em_formatos_diferentes(valor, esperado):
    r = importar._numero(pd.Series([valor]))[0]
    assert (pd.isna(r) if esperado is None else r == esperado)


def test_sem_colunas_opcionais_usa_padroes_e_avisa():
    _, _, r = organizar("pedido;transportadora\n1;Lince Log\n2;Lince Log\n".encode(), "simples.txt")
    assert set(r.pedidos["status"]) == {"aguardando_separacao"}
    assert (r.pedidos["prazo_prometido"] == pd.Timestamp(DIA)).all()
    assert len(r.avisos) == 3  # situação, prazo e valor


def test_celula_que_viraria_formula_e_neutralizada():
    _, _, r = organizar('pedido,transportadora,marca\n=1+1,Lince Log,"=HYPERLINK(""x"")"\n'.encode(), "x.csv")
    assert not r.pedidos.loc[0, "pedido_id"].startswith("=") and not r.pedidos.loc[0, "marca"].startswith("=")


def test_nome_parecido_nao_confunde_valor_com_pedido():
    t = pd.DataFrame(columns=["Valor do pedido", "Transportadora"])
    mapa = importar.sugerir_mapeamento(t)
    assert mapa["pedido_id"] is None and mapa["valor_total"] is None or mapa["valor_total"] == "Valor do pedido"
    assert importar.sugerir_mapeamento(pd.DataFrame(columns=["Número do pedido"]))["pedido_id"] == "Número do pedido"


def test_situacao_reconhecida_pelo_conteudo():
    t = pd.DataFrame({"pedido": ["1", "2", "3"], "col_x": ["Expedido", "Separado", "Pendente"]})
    assert importar.sugerir_mapeamento(t)["status"] == "col_x"


def test_cortes_tela_planilha_e_cadastro():
    cortes, faltando = importar.casar_cortes(
        ["Ipê Express", "IPE EXPRESS", "Nova", "Rota"], {"Ipê Express": "11:00"}, {"Rota": "16:00"}, {"Nova": "17:30"})
    assert cortes == {"Ipê Express": "11:00", "IPE EXPRESS": "11:00", "Nova": "17:30", "Rota": "16:00"}
    assert faltando == []
    _, faltando = importar.casar_cortes(["X"], {}, {}, {"X": "25:00"})
    assert faltando == ["X"]


def test_plano_sai_da_planilha_organizada():
    _, _, r = organizar(CSV_BAGUNCADO.encode(), "pedidos.csv")
    cortes, faltando = importar.casar_cortes(sorted(r.pedidos["transportadora"].unique()),
                                             {"Ipê Express": "11:00", "Rota Aurora": "14:00"}, {},
                                             {"Transportadora Nova": "18:00"})
    assert not faltando
    transp = pd.DataFrame({"transportadora": list(cortes), "horario_corte": list(cortes.values())})
    plano = regras.calcular_plano(r.pedidos, transp, 2, 10, datetime(2026, 12, 14, 8))
    assert plano.indicadores["pendentes_na_fila_separacao"] == 2  # 1001 e 1003 (1002 já separado)


@pytest.mark.parametrize("conteudo,msg", [(b"", "vazio"), (b"\x00\x01\x02" * 10, "Não"),
                                          (b"x" * (importar.LIMITE_BYTES + 1), "4 MB")])
def test_arquivos_invalidos(conteudo, msg):
    with pytest.raises(ErroPlanilha, match=msg):
        importar.ler(conteudo, "x.csv")


def test_zip_falso_e_recusado():
    with pytest.raises(ErroPlanilha):
        importar.ler(b"PK\x03\x04lixo", "x.xlsx")


def test_csv_com_titulo_sem_separador_e_virgulas():
    csv = ("Pedidos em aberto - exportado do ERP\n\n"
           "Nº do Pedido;Nome do Cliente;Transp.;Situação;Valor Total (R$)\n"
           "ERP-1;Ana;Lince Log;Pendente;R$ 1.200,50\n"
           "ERP-2;Bia;Rota Aurora;Separado;R$ 99,90\n")
    _, mapa, r = organizar(csv.encode(), "erp.csv")
    assert mapa["pedido_id"] == "Nº do Pedido" and mapa["transportadora"] == "Transp."
    assert list(r.pedidos["valor_total"]) == [1200.5, 99.9]


def test_csv_com_virgula_e_aspas():
    csv = 'pedido,transportadora,valor\n1,"Lince Log, filial Sul","1.234,00"\n'
    _, _, r = organizar(csv.encode(), "x.csv")
    assert r.pedidos.loc[0, "transportadora"] == "Lince Log, filial Sul" and r.pedidos.loc[0, "valor_total"] == 1234.0
