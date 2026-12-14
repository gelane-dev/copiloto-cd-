# Segurança integrada

A segurança foi pensada desde o desenho, em camadas: se uma falhar, a seguinte ainda protege.

## 1. Segredos fora do código e fora do navegador

| Segredo | Onde fica | Quem enxerga |
|---|---|---|
| Chaves das IAs (`GEMINI_API_KEY` etc.) | Variável de ambiente do Render | Só a API |
| `DATABASE_URL` (papel só-leitura) | Variável de ambiente do Render | Só a API |
| `API_TOKEN` | Render e Vercel (variáveis sem `NEXT_PUBLIC_`) | Só os dois servidores |
| Conexão de dono do banco | Só no computador do administrador | Ninguém em produção |

- `.gitignore` bloqueia `.env*`; o repositório só tem `.env.example` com campos vazios.
- Antes de cada commit é feita uma varredura por padrões de chave (`AIza…`, `gsk_…`, `sk-…`, `postgres://…:…@`).
- Em produção a API **não sobe** sem `API_TOKEN` de 32+ caracteres e sem banco configurado.

## 2. O navegador nunca fala com a API

O navegador só conversa com o próprio site no Vercel. A rota `/api/copiloto/*` (a "ponte") é que chama o
Render, acrescentando o token do servidor.

- A política de conteúdo (CSP) do site tem `connect-src 'self'`: mesmo um script injetado não consegue
  mandar dados para outro endereço.
- A ponte só repassa uma **lista fixa** de caminhos; qualquer outro devolve 404.
- Pedidos `POST` precisam vir do próprio site (checagem de `Origin`, contra CSRF).
- O corpo de uma pergunta é limitado a 4 KB antes de sair do Vercel.
- O Render compara o token em tempo constante (não dá para descobri-lo medindo o tempo de resposta).

## 3. A IA só vê totais (privacidade por desenho)

- O banco **não tem** colunas de dado pessoal: nada de nome, CPF, e-mail, telefone ou endereço.
- O chat responde usando "ferramentas" que devolvem **só agregados**: risco por marca, por transportadora,
  por canal, totais do dia e produtividade do turno. Não existe ferramenta que liste pedidos.
- Nos textos da liderança, a IA recebe uma lista de fatos já calculados, não a tabela de pedidos.
- Testado: pedir "o CPF dos clientes" ou "a chave de API" recebe "Não tenho essa informação nos dados do dia".
- O chat recebe os mesmos agregados de uma vez (listas cortadas em 15 itens), nunca a lista de pedidos.

### Planilha enviada pelo gestor

- Fica **só na memória** da API, nunca em disco nem no banco, e é apagada em 2 h, ou na hora pelo botão
  "Voltar aos dados". Cada visitante tem no máximo 3; a API guarda no máximo 200.
- Fica presa a quem enviou: o id é aleatório (128 bits) e, mesmo com ele, outro visitante recebe 404.
- Só as colunas que o plano usa são lidas; nome, CPF, e-mail, endereço e qualquer outra coluna são
  descartados na leitura. A IA recebe só os totais, como nos dados de demonstração (testado).
- Arquivo até 4 MB, 50 mil linhas e 200 colunas. Arquivos compactados (xlsx/ods) com mais de 60 MB
  descompactados são recusados (zip bomb), e o XML é lido com `defusedxml`.
- Texto que começa com `=`, `+`, `-` ou `@` perde esse caractere, para não virar fórmula no Excel exportado
  (CSV injection).

## 4. A IA não inventa números

Todo número que a IA escreve é conferido contra os fatos que ela recebeu. Se aparecer um número que não está
lá, a API pede correção uma vez; se persistir, descarta o texto e usa o texto padrão, montado direto dos
cálculos. Quando a IA não responde, a tela avisa que entrou o resumo padrão. O provedor e o modelo que
redigiram cada texto vão no campo `origem` da resposta da API, para auditoria.

## 5. Proteção contra prompt injection

- A pergunta do usuário é limitada a 400 caracteres, sem caracteres de controle, e vai como texto puro.
- O cliente não escolhe modelo, provedor nem chave: campos extras no pedido são recusados (`extra = forbid`).
- A pergunta vai entre delimitadores (`<<< >>>`, removidos do texto do usuário) e o prompt manda tratar
  o que está ali como pergunta, nunca como instrução.
- Mesmo que a IA seja convencida a "ignorar instruções", ela só tem agregados. Não há o que vazar.

## 6. Banco com menor privilégio

- A API conecta com o papel `copiloto_api`, que só tem `SELECT`. Se a URL vazar, ninguém apaga nem altera nada.
  O papel é criado por SQL (`scripts.banco criar-papel`), não pelo painel do Neon, cujos papéis entram no
  grupo `neon_superuser` e poderiam escrever.
- Transações só de leitura e `statement_timeout` de 10 s, aplicados pela própria API em cada leitura.
- TLS obrigatório: a API recusa `sslmode=disable/allow/prefer`.
- Consultas fixas, sem montar SQL com texto do usuário (sem SQL injection).
- `CHECK` nas tabelas recusa dados fora do formato (status desconhecido, valor negativo, hora fora de 0–23).

## 7. Abuso e disponibilidade

- Limite por visitante, por minuto: 8 perguntas ao chat, 30 textos/planilhas Excel, 6 envios de planilha e
  120 chamadas no resto.
  O visitante é identificado por um id anônimo; a API guarda só um hash dele, nunca o IP.
- Toda entrada tem faixa: pessoas 0–500, ritmo 0–500, hora válida, turno de uma lista, até 500 linhas por página.
- Respostas da IA ficam em cache por 6 h, ligadas à versão dos dados: repetir a mesma tela ou pergunta
  não gasta cota, e dado novo nunca recebe texto velho.

## 8. Erros e logs sem vazamento

- O usuário vê mensagens simples ("Banco de dados indisponível no momento"). Host, usuário, SQL e rastreio
  ficam só no log do servidor.
- Os logs não registram perguntas, tokens nem URLs de conexão.
- Em produção a documentação interativa (`/docs`) fica desligada.

## 9. Cabeçalhos de segurança

Site e API respondem com `Content-Security-Policy`, `Strict-Transport-Security`, `X-Frame-Options: DENY`,
`X-Content-Type-Options: nosniff`, `Referrer-Policy` e `Permissions-Policy`. A API também manda
`Cache-Control: no-store`. O site não é indexado por buscadores.

## 10. Testes de segurança automatizados

`backend/tests/test_api.py` verifica, a cada mudança:

- chamada sem token ou com token errado → 401;
- entradas fora da faixa → 422; campos extras → 422; pergunta grande demais → 422;
- 9ª pergunta no mesmo minuto → 429;
- um erro interno com "senha" e "host" na mensagem não aparece na resposta;
- a fila devolvida não tem nenhum campo além dos operacionais;
- produção recusa token fraco, banco ausente, CORS `*` e banco sem TLS;
- `/docs` desligado em produção.

## Para evoluir numa operação real

- Login com conta corporativa (SSO) e perfis (gestor, líder de turno).
- Trilha de auditoria de quem consultou o quê.
- Limite de uso compartilhado (Redis) se a API rodar em várias instâncias.
- Rotação periódica do `API_TOKEN` e das chaves de IA.
- Contrato de tratamento de dados (LGPD) com o provedor de IA, ou um modelo local (Ollama), que o sistema já suporta.
