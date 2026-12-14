"""Importa a planilha de pedidos do gestor, em qualquer formato comum, e a organiza no formato do plano.

Formatos: CSV/TXT/TSV (qualquer separador e codificação), Excel (.xlsx, .xlsm, .xls), LibreOffice (.ods)
e JSON. A planilha pode ter títulos acima do cabeçalho, várias abas, nomes de coluna diferentes,
datas em formato brasileiro, valores como "R$ 1.234,56" e uma linha por item em vez de uma por pedido.

Privacidade: só as colunas que o plano usa são aproveitadas. Qualquer outra (nome, CPF, endereço do
cliente...) é descartada logo na leitura e nunca vai para a IA nem para o banco.
"""

from __future__ import annotations

import csv
import io
import json
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime

import pandas as pd

from .dados import STATUS

LIMITE_BYTES = 4 * 1024 * 1024
LIMITE_LINHAS = 50_000
LIMITE_COLUNAS = 200
LIMITE_DESCOMPACTADO = 60 * 1024 * 1024  # contra "zip bomb" em .xlsx/.ods

CAMPOS = ["pedido_id", "transportadora", "status", "prazo_prometido", "data_hora_pedido",
          "marca", "canal", "qtd_itens", "valor_total", "horario_corte"]

NOME_CAMPO = {
    "pedido_id": "Número do pedido", "transportadora": "Transportadora", "status": "Situação",
    "prazo_prometido": "Prazo prometido", "data_hora_pedido": "Data do pedido", "marca": "Marca",
    "canal": "Canal", "qtd_itens": "Quantidade de itens", "valor_total": "Valor",
    "horario_corte": "Horário de corte",
}

# Nomes de coluna conhecidos (já normalizados: minúsculas, sem acento, "_" no lugar de espaços).
SINONIMOS = {
    "pedido_id": ["pedido_id", "pedido", "id_pedido", "numero_pedido", "num_pedido", "n_pedido", "no_pedido",
                  "nr_pedido", "cod_pedido", "codigo_pedido", "order_id", "order", "pedido_numero", "id", "ordem"],
    "transportadora": ["transportadora", "transp", "transportador", "carrier", "frete", "transportadora_nome",
                       "nome_transportadora", "shipping", "courier", "operador_logistico"],
    "status": ["status", "situacao", "status_pedido", "etapa", "fase", "estado", "situacao_pedido"],
    "prazo_prometido": ["prazo_prometido", "prazo", "prazo_entrega", "data_prometida", "previsao_entrega",
                        "data_limite", "sla", "data_prazo", "entrega_prometida", "data_entrega", "deadline"],
    "data_hora_pedido": ["data_hora_pedido", "data_pedido", "data_do_pedido", "data_compra", "criado_em",
                         "data_criacao", "order_date", "data_hora", "dt_pedido", "data"],
    "marca": ["marca", "brand", "grife", "label", "colecao_marca"],
    "canal": ["canal", "channel", "canal_venda", "tipo_venda", "origem", "tipo_pedido"],
    "qtd_itens": ["qtd_itens", "quantidade", "qtd", "itens", "pecas", "qtde", "quantity", "qty", "volumes",
                  "unidades", "qtd_pecas"],
    "valor_total": ["valor_total", "valor", "total", "valor_pedido", "preco", "preco_total", "amount",
                    "valor_mercadoria", "vl_total", "receita"],
    "horario_corte": ["horario_corte", "corte", "hora_corte", "cutoff", "horario_coleta", "coleta", "hora_coleta"],
}

STATUS_PALAVRAS = [  # ordem importa: o primeiro que casar vence
    ("cancel", None), ("devolv", None),
    ("expedi", "expedido"), ("enviado", "expedido"), ("despach", "expedido"), ("entregue", "expedido"),
    ("coletad", "expedido"), ("shipped", "expedido"), ("faturad", "expedido"),
    ("confer", "conferido"), ("embalad", "conferido"), ("packed", "conferido"),
    ("em_separ", "em_separacao"), ("separando", "em_separacao"), ("picking", "em_separacao"),
    ("separad", "separado"), ("picked", "separado"),
    ("aguard", "aguardando_separacao"), ("pendente", "aguardando_separacao"), ("novo", "aguardando_separacao"),
    ("aberto", "aguardando_separacao"), ("liberad", "aguardando_separacao"), ("aprovad", "aguardando_separacao"),
    ("pago", "aguardando_separacao"), ("fila", "aguardando_separacao"), ("pending", "aguardando_separacao"),
]
CANAL_PALAVRAS = [
    ("atacad", "atacado"), ("b2b", "atacado"), ("multimarca", "atacado"), ("revend", "atacado"),
    ("loja", "loja"), ("store", "loja"), ("varejo", "loja"), ("franquia", "loja"), ("fisic", "loja"),
    ("ecom", "ecommerce"), ("e_com", "ecommerce"), ("site", "ecommerce"), ("online", "ecommerce"),
    ("marketplace", "ecommerce"), ("app", "ecommerce"), ("web", "ecommerce"), ("digital", "ecommerce"),
]


class ErroPlanilha(ValueError):
    """Problema na planilha, com mensagem pronta para o gestor."""


@dataclass
class Leitura:
    tabela: pd.DataFrame            # a aba escolhida, com cabeçalho já encontrado
    aba: str | None = None


@dataclass
class Resultado:
    pedidos: pd.DataFrame
    mapeamento: dict[str, str | None]
    cortes_planilha: dict[str, str]
    avisos: list[str] = field(default_factory=list)
    descartados: int = 0


# ---------------------------------------------------------------- utilidades

def normalizar(texto: object) -> str:
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def texto_seguro(valor: object, limite: int = 60) -> str:
    """Texto limpo para tela e Excel: sem caracteres de controle e sem começar com = + - @
    (evita que uma célula vire fórmula ao abrir o Excel exportado)."""
    t = "".join(ch for ch in str(valor) if ch.isprintable()).strip()
    t = t.lstrip("=+-@\t\r ")
    return t[:limite]


# ---------------------------------------------------------------- leitura do arquivo

def _checar_zip(conteudo: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            if sum(i.file_size for i in z.infolist()) > LIMITE_DESCOMPACTADO:
                raise ErroPlanilha("A planilha é grande demais depois de descompactada.")
    except zipfile.BadZipFile as e:
        raise ErroPlanilha("O arquivo parece corrompido. Salve de novo e tente outra vez.") from e


def _decodificar(conteudo: bytes) -> str:
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return conteudo.decode(cod)
        except UnicodeDecodeError:
            continue
    raise ErroPlanilha("Não consegui ler o texto do arquivo.")


def _separador(linhas: list[str]) -> str:
    """O separador que aparece mais vezes, do mesmo jeito, nas linhas (títulos sem separador não atrapalham)."""
    melhor, nota = ",", -1
    for sep in (";", ",", "\t", "|"):
        contagens = [ln.count(sep) for ln in linhas if ln.strip()]
        com = [c for c in contagens if c > 0]
        if not com:
            continue
        moda = max(set(com), key=com.count)
        pontos = com.count(moda) * moda
        if pontos > nota:
            melhor, nota = sep, pontos
    return melhor


def _ler_texto(texto: str) -> pd.DataFrame:
    linhas = texto.splitlines()
    sep = _separador(linhas[:200])
    leitor = csv.reader(linhas, delimiter=sep)
    registros = [r for _, r in zip(range(LIMITE_LINHAS + 50), leitor) if any(c.strip() for c in r)]
    if not registros:
        return pd.DataFrame()
    largura = min(max(len(r) for r in registros), LIMITE_COLUNAS)
    return pd.DataFrame([(r + [None] * largura)[:largura] for r in registros], dtype=object)


def _abas(conteudo: bytes, nome: str) -> dict[str, pd.DataFrame]:
    """Lê todas as abas sem cabeçalho (header=None): o cabeçalho é encontrado depois."""
    ext = nome.lower().rsplit(".", 1)[-1] if "." in nome else ""
    cabeca = conteudo[:8]
    try:
        if cabeca.startswith(b"PK"):
            _checar_zip(conteudo)
            with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
                eh_ods = "content.xml" in z.namelist() and "xl/workbook.xml" not in z.namelist()
            motor = "odf" if eh_ods else "openpyxl"
            return pd.read_excel(io.BytesIO(conteudo), sheet_name=None, header=None, engine=motor, dtype=object)
        if cabeca.startswith(b"\xd0\xcf\x11\xe0"):
            return pd.read_excel(io.BytesIO(conteudo), sheet_name=None, header=None, engine="xlrd", dtype=object)
        texto = _decodificar(conteudo)
        inicio = texto.lstrip()[:1]
        if ext == "json" or inicio in "[{":
            dados = json.loads(texto)
            if isinstance(dados, dict):  # {"pedidos": [...]} ou {"data": [...]}
                listas = [v for v in dados.values() if isinstance(v, list)]
                dados = listas[0] if listas else [dados]
            df = pd.json_normalize(dados)
            return {"json": pd.concat([pd.DataFrame([df.columns], columns=df.columns), df], ignore_index=True)}
        return {"texto": _ler_texto(texto)}
    except ErroPlanilha:
        raise
    except Exception as e:  # noqa: BLE001 - qualquer falha do leitor vira mensagem simples
        raise ErroPlanilha("Não consegui abrir esse arquivo. Envie em CSV, Excel (.xlsx/.xls), .ods ou JSON.") from e


def _pontuar_cabecalho(valores: list) -> int:
    nomes = {normalizar(v) for v in valores if isinstance(v, str) and v.strip()}
    return sum(1 for sins in SINONIMOS.values() if nomes & set(sins))


def _achar_cabecalho(bruto: pd.DataFrame) -> tuple[int, int]:
    """(linha do cabeçalho, pontuação): procura nas 20 primeiras linhas a que mais parece cabeçalho."""
    melhor = (0, -1)
    for i in range(min(20, len(bruto))):
        p = _pontuar_cabecalho(bruto.iloc[i].tolist())
        if p > melhor[1]:
            melhor = (i, p)
    return melhor


def ler(conteudo: bytes, nome: str) -> Leitura:
    if not conteudo:
        raise ErroPlanilha("O arquivo está vazio.")
    if len(conteudo) > LIMITE_BYTES:
        raise ErroPlanilha("O arquivo passa de 4 MB. Envie só as colunas e os pedidos do dia.")
    melhor: tuple[int, str, pd.DataFrame] | None = None
    for aba, bruto in _abas(conteudo, nome).items():
        bruto = bruto.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
        if bruto.empty:
            continue
        linha, pontos = _achar_cabecalho(bruto)
        if melhor is None or pontos > melhor[0]:
            nomes = [str(v).strip() if pd.notna(v) and str(v).strip() else f"coluna_{j + 1}"
                     for j, v in enumerate(bruto.iloc[linha].tolist())]
            # nomes repetidos ganham sufixo, para nenhuma coluna sumir
            vistos: dict[str, int] = {}
            unicos = []
            for n in nomes:
                vistos[n] = vistos.get(n, 0) + 1
                unicos.append(n if vistos[n] == 1 else f"{n} ({vistos[n]})")
            tabela = bruto.iloc[linha + 1:].reset_index(drop=True)
            tabela.columns = unicos
            melhor = (pontos, aba, tabela)
    if melhor is None or melhor[2].empty:
        raise ErroPlanilha("Não encontrei nenhuma linha de pedido na planilha.")
    _, aba, tabela = melhor
    if len(tabela) > LIMITE_LINHAS:
        raise ErroPlanilha(f"A planilha tem mais de {LIMITE_LINHAS:,} linhas.".replace(",", "."))
    if tabela.shape[1] > LIMITE_COLUNAS:
        tabela = tabela.iloc[:, :LIMITE_COLUNAS]
    return Leitura(tabela, aba if aba not in ("texto", "json") else None)


# ---------------------------------------------------------------- mapeamento de colunas

def _converte_status(valor: object) -> str | None | bool:
    """Situação padronizada; None = pedido cancelado (sai do plano); False = não reconhecida."""
    t = normalizar(valor)
    if not t or t == "nan":
        return False
    if t in STATUS:
        return t
    for palavra, status in STATUS_PALAVRAS:
        if palavra in t:
            return status
    return False


def _parecido(sinonimo: str, coluna: str) -> bool:
    """"numero_pedido" casa com "numero_do_pedido"; "pedido" não casa com "valor_pedido"
    (a primeira palavra precisa ser a mesma e todas as palavras do sinônimo precisam aparecer)."""
    a, b = sinonimo.split("_"), coluna.split("_")
    return len(sinonimo) >= 4 and a[0] == b[0] and set(a) <= set(b)


def sugerir_mapeamento(tabela: pd.DataFrame) -> dict[str, str | None]:
    colunas = list(tabela.columns)
    norm = {c: normalizar(c) for c in colunas}
    usado: set[str] = set()
    mapa: dict[str, str | None] = {}
    # 1) nome exato; 2) nome parecido (mesmas palavras, começando igual)
    for modo in ("exato", "contem"):
        for campo, sins in SINONIMOS.items():
            if mapa.get(campo):
                continue
            for s in sins:
                achou = next((c for c in colunas if c not in usado and (
                    norm[c] == s if modo == "exato" else _parecido(s, norm[c]))), None)
                if achou:
                    mapa[campo] = achou
                    usado.add(achou)
                    break
    # 3) situação pelo conteúdo: coluna cujos valores parecem status de pedido
    if not mapa.get("status"):
        for c in colunas:
            if c in usado:
                continue
            amostra = tabela[c].dropna().astype(str).head(200)
            if len(amostra) and (amostra.map(_converte_status) != False).mean() >= 0.7:  # noqa: E712
                mapa["status"] = c
                usado.add(c)
                break
    return {campo: mapa.get(campo) for campo in CAMPOS}


# ---------------------------------------------------------------- conversões

def _numero(serie: pd.Series) -> pd.Series:
    def conv(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return float("nan")
        if isinstance(v, (int, float)):
            return float(v)
        t = re.sub(r"[^0-9,.\-]", "", str(v))
        if not t:
            return float("nan")
        if "," in t and "." in t:  # 1.234,56 (BR) ou 1,234.56 (US): o último separador é o decimal
            t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
        elif "," in t:
            t = t.replace(".", "").replace(",", ".")
        elif t.count(".") > 1:
            t = t.replace(".", "")
        try:
            return float(t)
        except ValueError:
            return float("nan")
    return serie.map(conv).astype(float)


def _datas(serie: pd.Series) -> pd.Series:
    def conv(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return pd.NaT
        if isinstance(v, (datetime, date, pd.Timestamp)):
            return pd.Timestamp(v)
        if isinstance(v, (int, float)) and 20000 < float(v) < 80000:  # data serial do Excel
            return pd.Timestamp("1899-12-30") + pd.Timedelta(days=float(v))
        t = str(v).strip()
        if not t:
            return pd.NaT
        iso = re.match(r"^\d{4}-\d{2}-\d{2}", t)
        return pd.to_datetime(t, dayfirst=not iso, errors="coerce")
    return pd.to_datetime(serie.map(conv), errors="coerce")


def _hora(v: object) -> str | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, (datetime, pd.Timestamp)):
        return f"{v.hour:02d}:{v.minute:02d}"
    if hasattr(v, "hour") and hasattr(v, "minute"):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, float) and 0 <= v < 1:  # fração do dia (Excel)
        m = round(v * 24 * 60)
        return f"{m // 60:02d}:{m % 60:02d}"
    m = re.search(r"(\d{1,2})\s*(?:[:hH]\s*(\d{2}))?", str(v))
    if not m or int(m.group(1)) > 23:
        return None
    return f"{int(m.group(1)):02d}:{int(m.group(2) or 0):02d}"


def hora_valida(t: str) -> bool:
    return bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t or ""))


# ---------------------------------------------------------------- organização final

def organizar(tabela: pd.DataFrame, mapa: dict[str, str | None], data_ref: date) -> Resultado:
    """Transforma a tabela do gestor no formato de pedidos do plano."""
    avisos: list[str] = []
    n = len(tabela)

    def col(campo: str) -> pd.Series | None:
        c = mapa.get(campo)
        return tabela[c] if c and c in tabela.columns else None

    def texto(campo: str, padrao: str) -> pd.Series:
        s = col(campo)
        if s is None:
            return pd.Series([padrao] * n)
        s = s.map(lambda v: padrao if v is None or (isinstance(v, float) and pd.isna(v)) or not str(v).strip()
                  else texto_seguro(v))
        return s.replace("", padrao)

    df = pd.DataFrame({
        "pedido_id": texto("pedido_id", ""),
        "transportadora": texto("transportadora", "Sem transportadora"),
        "marca": texto("marca", "Não informada"),
    })
    sem_id = df["pedido_id"] == ""
    df.loc[sem_id, "pedido_id"] = [f"LINHA-{i + 1}" for i in df.index[sem_id]]
    df["pedido_id"] = df["pedido_id"].str.slice(0, 40)

    # canal
    s = col("canal")
    if s is None:
        df["canal"] = "ecommerce"
    else:
        def canal(v):
            t = normalizar(v)
            return next((c for p, c in CANAL_PALAVRAS if p in t), "ecommerce" if not t or t == "nan" else "outros")
        df["canal"] = s.map(canal)

    # situação
    s = col("status")
    if s is None:
        df["status"] = "aguardando_separacao"
        avisos.append("Sem coluna de situação: considerei todos os pedidos aguardando separação.")
    else:
        conv = s.map(_converte_status)
        nao_reconhecidos = int((conv == False).sum())  # noqa: E712
        if nao_reconhecidos:
            avisos.append(f"{nao_reconhecidos} pedido(s) com situação não reconhecida foram tratados como "
                          "aguardando separação.")
        df["status"] = conv.map(lambda v: "aguardando_separacao" if v is False else v)

    # datas
    meia_noite = pd.Timestamp(data_ref)
    s = col("data_hora_pedido")
    df["data_hora_pedido"] = meia_noite if s is None else _datas(s).fillna(meia_noite)
    s = col("prazo_prometido")
    if s is None:
        df["prazo_prometido"] = meia_noite
        avisos.append("Sem coluna de prazo: considerei todos os pedidos com prazo para hoje.")
    else:
        prazo = _datas(s)
        faltando = int(prazo.isna().sum())
        if faltando:
            avisos.append(f"{faltando} pedido(s) sem prazo legível ficaram com prazo para hoje.")
        df["prazo_prometido"] = prazo.fillna(meia_noite).dt.normalize()

    # números
    s = col("qtd_itens")
    df["qtd_itens"] = 1 if s is None else _numero(s).fillna(1).clip(lower=1).round().astype(int)
    s = col("valor_total")
    df["valor_total"] = 0.0 if s is None else _numero(s).fillna(0).clip(lower=0).round(2)
    if s is None:
        avisos.append("Sem coluna de valor: o valor em risco vai aparecer como R$ 0.")

    # horário de corte vindo da própria planilha
    cortes: dict[str, str] = {}
    s = col("horario_corte")
    if s is not None:
        horas = s.map(_hora)
        for transp, h in zip(df["transportadora"], horas):
            if h and transp not in cortes:
                cortes[transp] = h

    # cancelados saem; uma linha por item vira um pedido
    cancelados = df["status"].isna()
    descartados = int(cancelados.sum())
    df = df[~cancelados]
    if df["pedido_id"].duplicated().any():
        antes = len(df)
        df = (df.groupby("pedido_id", as_index=False, sort=False)
              .agg(transportadora=("transportadora", "first"), marca=("marca", "first"), canal=("canal", "first"),
                   status=("status", "first"), data_hora_pedido=("data_hora_pedido", "min"),
                   prazo_prometido=("prazo_prometido", "min"), qtd_itens=("qtd_itens", "sum"),
                   valor_total=("valor_total", "sum")))
        avisos.append(f"A planilha tinha uma linha por item: juntei {antes} linhas em {len(df)} pedidos.")
    if descartados:
        avisos.append(f"{descartados} pedido(s) cancelado(s) ou devolvido(s) ficaram fora do plano.")
    if df.empty:
        raise ErroPlanilha("Depois de organizar, não sobrou nenhum pedido para o plano.")

    df = df[["pedido_id", "marca", "canal", "transportadora", "data_hora_pedido", "prazo_prometido",
             "status", "qtd_itens", "valor_total"]].reset_index(drop=True)
    return Resultado(df, dict(mapa), cortes, avisos, descartados)


def casar_cortes(transportadoras: list[str], conhecidos: dict[str, str], da_planilha: dict[str, str],
                 informados: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Horário de corte de cada transportadora: informado na tela > planilha > cadastro (por nome parecido).
    Devolve (cortes, transportadoras ainda sem horário)."""
    por_nome = {normalizar(k): v for k, v in conhecidos.items()}
    cortes, faltando = {}, []
    for t in transportadoras:
        h = informados.get(t) or da_planilha.get(t) or por_nome.get(normalizar(t))
        if h and hora_valida(h):
            cortes[t] = h
        else:
            faltando.append(t)
    return cortes, faltando
