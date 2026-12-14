"""Acesso a uma IA gratuita para redigir textos, com trava contra números inventados.

Provedores (o primeiro disponível é usado):
1. Google Gemini  — variável GEMINI_API_KEY (camada gratuita do Google AI Studio).
2. Groq           — variável GROQ_API_KEY (camada gratuita do GroqCloud).
3. OpenRouter     — variável OPENROUTER_API_KEY (só modelos com final ":free").
4. Ollama local   — se estiver rodando em OLLAMA_HOST (padrão http://localhost:11434).
Nenhum disponível: quem chama usa o template.
No app, o gestor pode trocar de provedor e de modelo na hora (listar_opcoes).

Todos falam o formato de chat da OpenAI, então uma única chamada HTTP serve para todos.
O modelo é escolhido automaticamente na lista do provedor; COPILOTO_MODELO força um modelo.

A IA nunca calcula: recebe FATOS já formatados e só redige. Todo número do texto
precisa existir nos FATOS; se não existir, pedimos correção uma vez e, se insistir, falha.
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from typing import Callable

import requests

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
GROQ_URL = "https://api.groq.com/openai/v1"
OPENROUTER_URL = "https://openrouter.ai/api/v1"

# OpenRouter: só modelos ":free"; preferência pelos melhores em português.
PREFERENCIA_OPENROUTER = ["deepseek", "llama-3.3-70b", "qwen", "gemma"]

# Groq: preferência por qualidade de texto em português; cai para o que existir.
PREFERENCIA_GROQ = [
    "openai/gpt-oss-120b",
    "llama-3.3-70b-versatile",
    "moonshotai/kimi-k2-instruct",
    "qwen/qwen3-32b",
]
_NAO_TEXTO = ("whisper", "guard", "tts", "embed", "image", "audio", "live", "compound", "vision", "orpheus")


class ErroIA(RuntimeError):
    """A IA não pôde ser usada ou devolveu um texto que não passou nas verificações."""


@dataclass(frozen=True)
class Provedor:
    nome: str
    base_url: str
    api_key: str
    modelo: str
    # Modelos do mesmo provedor para tentar se o escolhido estiver sobrecarregado ou fora do ar.
    reservas: tuple[str, ...] = ()


# ---------- escolha de modelo ----------

def _versao(modelo: str) -> float:
    m = re.search(r"gemini-(\d+(?:\.\d+)?)", modelo)
    return float(m.group(1)) if m else 0.0


def escolher_modelo_gemini(ids: list[str]) -> str | None:
    """Gemini Flash estável mais novo (bom em português, rápido e na camada gratuita)."""
    ids = [i.removeprefix("models/") for i in ids]
    candidatos = [
        i for i in ids
        if "flash" in i and "lite" not in i and not any(x in i for x in _NAO_TEXTO) and "exp" not in i
    ]
    if not candidatos:
        return None
    # Mais nova primeiro; dentro da mesma versão, estável antes de preview.
    return sorted(candidatos, key=lambda i: (-_versao(i), "preview" in i, len(i)))[0]


def escolher_modelo_groq(ids: list[str]) -> str | None:
    for preferido in PREFERENCIA_GROQ:
        if preferido in ids:
            return preferido
    texto = [i for i in ids if not any(x in i.lower() for x in _NAO_TEXTO)]
    return texto[0] if texto else None


def _listar_modelos(base_url: str, api_key: str) -> list[str]:
    r = requests.get(f"{base_url}/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=10)
    r.raise_for_status()
    return [m["id"] for m in r.json().get("data", [])]


def escolher_modelo_openrouter(ids: list[str]) -> str | None:
    gratis = [i for i in ids if i.endswith(":free")]
    for preferido in PREFERENCIA_OPENROUTER:
        achados = sorted(i for i in gratis if preferido in i)
        if achados:
            return achados[-1]
    return gratis[0] if gratis else None


@dataclass(frozen=True)
class OpcaoIA:
    """Um provedor configurado, com os modelos de texto que ele oferece."""
    nome: str
    base_url: str
    api_key: str
    modelos: tuple[str, ...]
    padrao: str

    def provedor(self, modelo: str | None = None) -> Provedor:
        escolhido = modelo or self.padrao
        return Provedor(self.nome, self.base_url, self.api_key, escolhido,
                        modelos_reserva(self.nome, self.modelos, escolhido))


def modelos_reserva(nome: str, modelos: tuple[str, ...], escolhido: str, limite: int = 2) -> tuple[str, ...]:
    """Até `limite` modelos alternativos do mesmo provedor, na ordem em que vale tentar."""
    outros = [m for m in modelos if m != escolhido]
    if nome == "Google Gemini":
        flash = [m for m in outros if "flash" in m and not any(x in m for x in _NAO_TEXTO) and "exp" not in m]
        # Primeiro os "lite" estáveis (rápidos e raramente sobrecarregados), depois os demais flash.
        ordem = sorted(flash, key=lambda m: ("lite" not in m, "preview" in m or "latest" in m, -_versao(m), len(m)))
    elif nome == "Groq":
        ordem = [m for p in PREFERENCIA_GROQ for m in outros if m == p]
    elif nome.startswith("OpenRouter"):
        ordem = [m for p in PREFERENCIA_OPENROUTER for m in outros if p in m]
    else:  # Ollama: modelo local, não há para onde fugir
        ordem = []
    return tuple(dict.fromkeys(ordem))[:limite]


def _so_texto(ids: list[str]) -> list[str]:
    return sorted(i for i in ids if not any(x in i.lower() for x in _NAO_TEXTO))


def _gemini(chave: str) -> OpcaoIA | None:
    ids = [i.removeprefix("models/") for i in _listar_modelos(GEMINI_URL, chave)]
    padrao = escolher_modelo_gemini(ids)
    modelos = [i for i in _so_texto(ids) if i.startswith("gemini")]
    return OpcaoIA("Google Gemini", GEMINI_URL, chave, tuple(modelos), padrao) if padrao else None


def _groq(chave: str) -> OpcaoIA | None:
    ids = _listar_modelos(GROQ_URL, chave)
    padrao = escolher_modelo_groq(ids)
    return OpcaoIA("Groq", GROQ_URL, chave, tuple(_so_texto(ids)), padrao) if padrao else None


def _openrouter(chave: str) -> OpcaoIA | None:
    ids = _listar_modelos(OPENROUTER_URL, chave)
    padrao = escolher_modelo_openrouter(ids)
    gratis = [i for i in _so_texto(ids) if i.endswith(":free")]
    return OpcaoIA("OpenRouter (grátis)", OPENROUTER_URL, chave, tuple(gratis), padrao) if padrao else None


def _ollama() -> OpcaoIA | None:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    try:
        r = requests.get(f"{host}/api/tags", timeout=1)
        r.raise_for_status()
        locais = [m["name"] for m in r.json().get("models", [])]
    except (requests.RequestException, ValueError, KeyError):
        return None  # Ollama não está rodando: não é erro, só não aparece.
    if not locais:
        return None
    padrao = os.environ.get("OLLAMA_MODEL") if os.environ.get("OLLAMA_MODEL") in locais else locais[0]
    return OpcaoIA("Ollama (local)", f"{host}/v1", "ollama", tuple(sorted(locais)), padrao)


VARIAVEIS_CHAVE = {"GEMINI_API_KEY": "Google Gemini", "GROQ_API_KEY": "Groq", "OPENROUTER_API_KEY": "OpenRouter"}


def listar_opcoes(chaves: dict[str, str] | None = None) -> tuple[list[OpcaoIA], list[str]]:
    """Todos os provedores configurados, na ordem de preferência, e avisos dos que falharam.

    `chaves` (ex.: passadas em testes) têm prioridade sobre as
    variáveis de ambiente. Um provedor com problema (chave inválida, fora do ar) não impede os outros.
    """
    chaves = {k: v.strip() for k, v in (chaves or {}).items() if v and v.strip()}
    forcado = os.environ.get("COPILOTO_MODELO")
    fontes = [
        ("Google Gemini", "GEMINI_API_KEY", _gemini),
        ("Groq", "GROQ_API_KEY", _groq),
        ("OpenRouter", "OPENROUTER_API_KEY", _openrouter),
    ]
    opcoes, avisos = [], []
    for nome, var, fabrica in fontes:
        if chave := chaves.get(var) or os.environ.get(var):
            try:
                if opcao := fabrica(chave):
                    opcoes.append(opcao)
            except (requests.RequestException, ValueError, KeyError) as e:
                avisos.append(f"{nome}: não foi possível listar os modelos ({e})")
    if opcao := _ollama():
        opcoes.append(opcao)
    if forcado and opcoes:
        # COPILOTO_MODELO vira o padrão do primeiro provedor.
        o = opcoes[0]
        opcoes[0] = OpcaoIA(o.nome, o.base_url, o.api_key, tuple(dict.fromkeys((forcado, *o.modelos))), forcado)
    return opcoes, avisos


def detectar_provedor() -> Provedor | None:
    """Primeiro provedor disponível, com seu modelo padrão."""
    opcoes, _ = listar_opcoes()
    return opcoes[0].provedor() if opcoes else None


# ---------- chamada ----------

Chamada = Callable[[list[dict]], str]


# Respostas que valem tentar em outro modelo: sobrecarga, limite de uso, modelo indisponível, erro do servidor.
RETENTAVEL = {404, 408, 429, 500, 502, 503, 504}
TIMEOUT_NUVEM = 30   # segundos por tentativa nos provedores na internet
TIMEOUT_LOCAL = 180  # Ollama sem GPU pode demorar
LEMBRAR_POR = 600    # segundos: depois disso volta a tentar o modelo escolhido

# (provedor, modelo escolhido) -> (modelo que respondeu, quando). Vale para todas as chamadas do app,
# para que cada pergunta nova não espere de novo pelo modelo que está sobrecarregado.
_FUNCIONOU: dict[tuple[str, str], tuple[str, float]] = {}


def _lembrado(provedor: Provedor) -> str | None:
    guardado = _FUNCIONOU.get((provedor.base_url, provedor.modelo))
    if guardado and time.monotonic() - guardado[1] < LEMBRAR_POR:
        return guardado[0]
    return None


def _postar(provedor: Provedor, corpo: dict, estado: dict) -> dict:
    """POST em /chat/completions com troca automática de modelo.

    Começa pelo último modelo que funcionou (estado["modelo"]) e, se ele estiver sobrecarregado,
    lento demais ou indisponível, tenta as reservas do provedor. Devolve a mensagem do assistente.
    """
    local = not provedor.base_url.startswith("https://")
    timeout = TIMEOUT_LOCAL if local else TIMEOUT_NUVEM
    primeiro = estado.get("modelo") or _lembrado(provedor) or provedor.modelo
    ordem = list(dict.fromkeys([primeiro, provedor.modelo, *provedor.reservas]))
    problemas = []
    for modelo in ordem:
        try:
            r = requests.post(f"{provedor.base_url}/chat/completions",
                              headers={"Authorization": f"Bearer {provedor.api_key}"},
                              json={**corpo, "model": modelo}, timeout=timeout)
        except requests.Timeout:
            problemas.append(f"{modelo} demorou mais de {timeout} s")
            continue
        except requests.RequestException as e:
            raise ErroIA(f"falha ao falar com {provedor.nome}: {e}") from e
        if r.status_code in RETENTAVEL:
            problemas.append(f"{modelo} respondeu {r.status_code}")
            continue
        if r.status_code >= 400:
            raise ErroIA(f"{provedor.nome} respondeu {r.status_code} (confira a chave de API)")
        try:
            msg = r.json()["choices"][0]["message"]
        except (KeyError, IndexError, ValueError) as e:
            raise ErroIA(f"resposta inesperada de {provedor.nome}") from e
        estado["modelo"] = modelo
        _FUNCIONOU[(provedor.base_url, provedor.modelo)] = (modelo, time.monotonic())
        return msg
    raise ErroIA(f"{provedor.nome} está sobrecarregado agora ({'; '.join(problemas)}). "
                 "Tente de novo em instantes ou escolha outro modelo na barra lateral")


def _sem_pensamento(texto: str) -> str:
    # Modelos de raciocínio locais podem devolver o pensamento entre <think>.
    return re.sub(r"<think>.*?</think>", "", texto or "", flags=re.S).strip()


def chamada_http(provedor: Provedor, max_tokens: int | None = None) -> Chamada:
    """Chamada de texto simples. Depois de usada, `chamar.modelo_usado` diz qual modelo respondeu.
    `max_tokens` corta respostas longas (o chat é curto: menos texto gerado = resposta mais rápida)."""
    estado: dict = {}

    def chamar(mensagens: list[dict]) -> str:
        corpo = {"messages": mensagens, "temperature": 0.2}
        if max_tokens:
            corpo["max_tokens"] = max_tokens
        msg = _postar(provedor, corpo, estado)
        chamar.modelo_usado = estado["modelo"]
        return _sem_pensamento(msg.get("content"))

    chamar.modelo_usado = provedor.modelo
    return chamar


def chamada_http_ferramentas(provedor: Provedor) -> Callable[[list[dict], list[dict] | None], dict]:
    """Como chamada_http, mas com function calling: devolve a mensagem do assistente inteira
    ({"content": ..., "tool_calls": [...]}). `ferramentas=None` pede resposta sem ferramentas."""
    estado: dict = {}

    def chamar(mensagens: list[dict], ferramentas: list[dict] | None) -> dict:
        corpo = {"messages": mensagens, "temperature": 0.1}
        if ferramentas:
            corpo |= {"tools": ferramentas, "tool_choice": "auto"}
        msg = _postar(provedor, corpo, estado)
        chamar.modelo_usado = estado["modelo"]
        return {"content": _sem_pensamento(msg.get("content")), "tool_calls": msg.get("tool_calls") or []}

    chamar.modelo_usado = provedor.modelo
    return chamar


# ---------- trava contra números inventados ----------

_NUMERO = re.compile(r"\d+(?:[.,:]\d+)*")


def numeros(texto: str) -> set[str]:
    return set(_NUMERO.findall(texto))


def numeros_inventados(texto: str, fatos: list[str]) -> set[str]:
    """Números do texto que não aparecem em nenhum fato."""
    return numeros(texto) - numeros("\n".join(fatos))


def redigir(system: str, fatos: list[str], chamar: Chamada, tentativas: int = 2) -> str:
    mensagens = [
        {"role": "system", "content": system},
        {"role": "user", "content": "FATOS:\n" + "\n".join(f"- {f}" for f in fatos)},
    ]
    for _ in range(tentativas):
        texto = chamar(mensagens)
        if not texto:
            raise ErroIA("a IA devolveu uma resposta vazia")
        inventados = numeros_inventados(texto, fatos)
        if not inventados:
            return texto
        mensagens += [
            {"role": "assistant", "content": texto},
            {"role": "user", "content": (
                "Seu texto tem números que não estão nos FATOS: "
                f"{', '.join(sorted(inventados))}. Reescreva usando apenas números copiados dos FATOS."
            )},
        ]
    raise ErroIA(f"a IA citou números que não estão nos dados: {', '.join(sorted(inventados))}")


def redigir_ou_template(
    system: str,
    fatos: list[str],
    template: Callable[[], str],
    provedor: Provedor | None,
    chamar: Chamada | None = None,
) -> tuple[str, str, str | None]:
    """Retorna (texto, origem, aviso). origem = nome do provedor/modelo ou 'template'."""
    if provedor is None and chamar is None:
        return template(), "template", None
    try:
        chamada = chamar or chamada_http(provedor)
        texto = redigir(system, fatos, chamada)
        modelo = getattr(chamada, "modelo_usado", provedor.modelo if provedor else "")
        origem = f"{provedor.nome} · {modelo}" if provedor else "ia"
        return texto, origem, None
    except ErroIA as e:
        return template(), "template", f"Texto da IA indisponível ({e}). Mostrando o texto padrão."
