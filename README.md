# Copiloto do CD

Apoio ao gestor de um centro de distribuição de moda, em três telas:

- **Plano do dia** (começo do turno): quantos pedidos estão pendentes, quais vão perder o corte da
  transportadora com a equipe de hoje, quantas pessoas faltam e em que ordem separar. Inclui um simulador
  ("e se eu puser mais 2 pessoas?") e um resumo pronto para a liderança.
- **Relatório do turno** (fim do turno): volumes e % da meta por etapa, pior hora e etapa mais lenta, com
  um texto curto pronto para colar no WhatsApp ou no e-mail.
- **Fale com o Téo**: um chat em português ("qual marca concentra o maior valor em risco?") com o Téo, o
  agente de IA do CD (personalidade em `backend/copiloto_cd/persona.py`), que consulta só totais calculados
  pelo sistema.

O gestor pode **enviar a própria planilha de pedidos** (Excel, CSV, ODS ou JSON, do jeito que sai do ERP).
O sistema acha as colunas, converte datas, valores e situações, junta linhas por item, pede só o horário de
corte que faltar e gera o mesmo plano. A planilha fica só na memória, por 2 h, e só quem enviou acessa.

**Todas as contas são feitas pelo sistema, em Python. A IA só redige o texto.** Todo número que a IA escreve
precisa existir nos dados que ela recebeu; se não existir, o texto é descartado e entra um texto padrão.

| Plano do dia | Relatório do turno | Chat |
|---|---|---|
| ![Plano do dia](docs/prints/plano-do-dia.png) | ![Relatório do turno](docs/prints/relatorio-do-turno.png) | ![Chat](docs/prints/pergunte-ao-copiloto.png) |

## Arquitetura

```
Navegador ──HTTPS──> Frontend Next.js (Vercel) ──HTTPS + token──> API FastAPI (Render) ──TLS──> Postgres (Neon)
                     tela + ponte segura                          regras e IA                  dados da operação
                                                                       │
                                                                       └──HTTPS──> IA gratuita (Gemini / Groq / OpenRouter)
                                                                                   só totais agregados
```

| Pasta | O que tem | Onde roda |
|---|---|---|
| [`frontend/`](frontend) | Next.js 16 + React 19 + TypeScript. Telas e a ponte `/api/copiloto/*`. | Vercel |
| [`backend/`](backend) | FastAPI. `copiloto_cd/` (regras de negócio puras), `api/` (HTTP e segurança), `repositorio/` (acesso a dados), testes. | Render |
| [`database/`](database) | Migrações SQL (`migrations/`) e CSVs de exemplo fictícios (`exemplos/`). | Neon |
| [`docs/`](docs) | [Arquitetura](docs/ARQUITETURA.md), [Segurança](docs/SEGURANCA.md), [Deploy](docs/DEPLOY.md), produto e design. | — |

Camadas do backend, de dentro para fora: **regras** (`copiloto_cd`, sem rede nem banco) → **repositório**
(Postgres ou exemplo em memória) → **serviços** (`api/servicos.py`) → **rotas** (`api/rotas.py`, validação) →
**segurança** (`api/seguranca.py`, token, limite de uso, cabeçalhos). Detalhes em
[docs/ARQUITETURA.md](docs/ARQUITETURA.md).

## Segurança, em resumo

- O navegador **nunca** fala com a API nem vê chaves: fala só com o próprio site, que repassa com um token
  guardado no servidor.
- As chaves de IA e do banco ficam só em variáveis de ambiente do Render. Nada de segredo no Git.
- A IA recebe **só totais agregados**. Nenhum pedido individual, nenhum dado de cliente. O banco nem tem
  colunas de dado pessoal.
- A API usa um usuário de banco **só de leitura**, com TLS obrigatório.
- Limite de perguntas por minuto, validação de toda entrada, erros sem detalhes internos.

Tudo explicado em [docs/SEGURANCA.md](docs/SEGURANCA.md).

## Rodar no computador

Precisa de Python 3.11+ e Node 20+.

```bash
# 1. API (porta 8000). Sem DATABASE_URL, usa dados fictícios em memória.
cd backend
pip install -r requirements-dev.txt
python -m pytest                       # testes
uvicorn api.main:app --reload          # http://localhost:8000/docs

# 2. Frontend (porta 3000), em outro terminal
cd frontend
cp .env.example .env.local             # API_URL=http://localhost:8000 e o mesmo API_TOKEN da API
npm install
npm run dev                            # http://localhost:3000
```

Para o chat e os textos da IA, defina pelo menos uma chave gratuita antes de subir a API
(`GEMINI_API_KEY`, `GROQ_API_KEY` ou `OPENROUTER_API_KEY`) ou rode o Ollama local. Sem IA, os textos saem
do modelo padrão e o chat avisa que está sem IA.

## Publicar

Passo a passo em [docs/DEPLOY.md](docs/DEPLOY.md): Neon (banco), Render (API, via `render.yaml`) e
Vercel (frontend, pasta `frontend/`).

## Dados

Todos os dados são **fictícios**, gerados por `backend/copiloto_cd/dados.py`: marcas e transportadoras
inventadas, sem nenhuma pessoa real. Para recarregar o banco:
`python -m scripts.banco carregar-exemplo --data 2026-12-14` (dentro de `backend/`).
