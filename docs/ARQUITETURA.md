# Arquitetura

## Visão geral

Três partes independentes, cada uma no serviço gratuito mais adequado:

| Parte | Tecnologia | Hospedagem | Responsabilidade |
|---|---|---|---|
| Frontend | Next.js 16, React 19, TypeScript | Vercel | Telas, e a ponte segura que conversa com a API |
| API | Python 3.13, FastAPI, pandas | Render | Regras de negócio, IA, exportação Excel |
| Banco | PostgreSQL 17 | Neon | Pedidos, transportadoras e produtividade |

```
 Navegador
    │  só fala com o próprio site (CSP connect-src 'self')
    ▼
 Vercel ─ Next.js
    │  páginas estáticas + rota /api/copiloto/* (ponte)
    │  acrescenta o API_TOKEN (segredo do servidor) e um id anônimo do visitante
    ▼  HTTPS
 Render ─ FastAPI
    │  token → limite de uso → validação → serviço → regras
    ├──TLS (sslmode=require), papel só-leitura──▶ Neon ─ Postgres
    └──HTTPS, só totais agregados────────────────▶ IA gratuita (Gemini, Groq, OpenRouter)
```

## Backend em camadas

```
backend/
├── copiloto_cd/        regras de negócio puras (sem HTTP, sem banco) ─ testadas isoladamente
│   ├── regras.py       fila de separação, risco por corte, pessoas necessárias
│   ├── simulador.py    "e se" com mais/menos pessoas ou outro ritmo
│   ├── relatorio.py    produtividade do turno por etapa e por hora
│   ├── decisao.py      a frase "o que fazer agora" do topo de cada tela
│   ├── ia.py           monta os fatos para a IA e o texto padrão
│   ├── perguntas.py    ferramentas do chat (só agregados) e laço de chamadas
│   ├── llm.py          provedores gratuitos, troca de modelo quando um falha, checagem de números
│   └── exportar.py     planilhas Excel
├── repositorio/        de onde vêm os dados
│   ├── postgres.py     Neon: consultas fixas, só leitura, TLS obrigatório, cache curto
│   └── exemplo.py      dados fictícios em memória (desenvolvimento e testes)
├── api/                camada HTTP
│   ├── config.py       configuração por variáveis de ambiente, validada ao subir
│   ├── seguranca.py    token, limite de uso, cabeçalhos de segurança
│   ├── servicos.py     casos de uso: junta repositório e regras, converte para JSON
│   ├── rotas.py        endpoints e validação de entrada
│   └── main.py         monta a aplicação e trata erros sem vazar detalhes
├── scripts/banco.py    migrações e carga de exemplo (roda no computador do administrador)
└── tests/              122 testes (regras, IA, chat, simulador, Excel, API e segurança)
```

Regra de dependência: `api` → `repositorio` → `copiloto_cd`. As regras não conhecem HTTP nem banco; por isso
dá para trocar o Streamlit antigo pelo Next.js sem mexer em uma linha das contas.

## Endpoints

| Método | Caminho | Limite | O que devolve |
|---|---|---|---|
| GET | `/api/saude` | — | `{ok: true}` para o Render saber que a API está no ar |
| GET | `/api/status` | geral | data de referência, origem dos dados, IA ativa |
| GET | `/api/plano` | geral | indicadores, decisão, risco por corte, fila priorizada |
| GET | `/api/plano/resumo` | IA | texto para a liderança |
| GET | `/api/plano/simulacao` | geral | antes × depois com outra equipe ou outro ritmo |
| GET | `/api/plano/excel` | IA | planilha do plano |
| GET | `/api/relatorio/turnos` | geral | turnos disponíveis |
| GET | `/api/relatorio` | geral | indicadores, decisão, etapas, horas |
| GET | `/api/relatorio/texto` | IA | texto do turno para WhatsApp |
| GET | `/api/relatorio/excel` | IA | planilha do turno |
| POST | `/api/perguntas` | IA | resposta do chat |

Limites padrão por visitante: 120 chamadas/min (geral) e 8/min (IA).

## Banco

`database/migrations/001_estrutura.sql` cria `operacao`, `transportadoras`, `pedidos` e `produtividade`, com
restrições (`CHECK`) que recusam dados fora do formato. `002_papel_api.sql` dá ao papel `copiloto_api` só
`SELECT`, com `statement_timeout` de 10 s e transações só de leitura.

`operacao.data_referencia` guarda o "dia da operação". A API calcula tudo em relação a essa data, para a
demonstração continuar coerente nos dias seguintes.

## Por que estas escolhas

- **Next.js no Vercel**: telas rápidas e uma rota de servidor que guarda o token, sem precisar de outro serviço.
- **FastAPI no Render**: reaproveita todo o código Python e os testes da versão anterior; validação automática
  com pydantic.
- **Neon**: Postgres gerenciado, gratuito, com TLS e papéis de acesso.
- **IA gratuita com reserva**: se o modelo principal estiver sobrecarregado, a API tenta o próximo. Se nenhum
  responder, entra o texto padrão. A tela nunca fica vazia.
