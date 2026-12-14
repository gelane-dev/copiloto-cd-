# Deploy: Neon + Render + Vercel

Ordem: banco → API → frontend. Tudo no plano gratuito. **Segredos são colados direto nos painéis**, nunca
no chat, no código ou no Git.

## 0. Gerar o token compartilhado

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Guarde o resultado num gerenciador de senhas. Ele vai em dois lugares: Render (`API_TOKEN`) e Vercel (`API_TOKEN`).

## 1. Banco no Neon

1. Em console.neon.tech, crie o projeto `copiloto-cd` na região **AWS US East 2 (Ohio)**.
2. Em **Connect**, copie a conexão do **dono** (`neondb_owner`). No seu computador (PowerShell):

   ```powershell
   cd backend
   $env:DATABASE_URL_ADMIN = "<conexão do dono>"
   $env:COPILOTO_API_SENHA = python -c "import secrets; print(secrets.token_urlsafe(36))"
   python -m scripts.banco criar-papel
   python -m scripts.banco migrar
   python -m scripts.banco carregar-exemplo --data 2026-12-14
   ```

   **Não crie o papel `copiloto_api` pelo painel do Neon:** papéis criados lá entram no grupo
   `neon_superuser`, que pode escrever em todas as tabelas. Criado por `criar-papel`, ele só recebe o
   `SELECT` da migração 002.

3. Monte a URL da API com o papel só-leitura (a do **Connect**, trocando usuário e senha):
   `postgresql://copiloto_api:<COPILOTO_API_SENHA>@<host>/neondb?sslmode=require`

## 2. API no Render

1. Em dashboard.render.com: **New → Blueprint**, escolha o repositório. O Render lê o `render.yaml`.
2. Preencha os segredos pedidos: `API_TOKEN`, `DATABASE_URL` (URL só-leitura do passo 1.3) e
   `GEMINI_API_KEY` (e/ou `GROQ_API_KEY`).
3. Depois do deploy, teste: `https://<seu-servico>.onrender.com/api/saude` → `{"ok":true}`.

O plano gratuito "dorme" após 15 minutos sem uso; a primeira chamada leva até ~50 s. Para evitar isso:

- No GitHub: **Settings → Secrets and variables → Actions → Variables → New variable**,
  `API_URL = https://<seu-servico>.onrender.com`. O workflow `manter-api-acordada.yml` passa a chamar
  `/api/saude` a cada 10 min (é variável, não segredo: essa rota é pública e não expõe nada).
  O GitHub desliga agendamentos depois de 60 dias sem commit; nesse caso reative em **Actions**.
- Alternativa: uma tarefa no cron-job.org chamando a mesma URL a cada 10 min.

Ao subir, a API deixa prontos os textos da tela inicial e as respostas das perguntas sugeridas
(`AQUECER=1`, já no `render.yaml`).

## 3. Frontend no Vercel

```bash
cd frontend
npx vercel link                  # escolha criar o projeto copiloto-cd
npx vercel env add API_URL production      # https://<seu-servico>.onrender.com
npx vercel env add API_TOKEN production    # o mesmo token do passo 0 (sensitive)
npx vercel --prod
```

Ou, pelo painel: **Add New → Project**, importe o repositório, **Root Directory = `frontend`**, e crie as
variáveis `API_URL` e `API_TOKEN` (marque **Sensitive**).

## 4. Conferir

- O site abre e mostra "Dados: Banco da operação".
- `https://<site>/api/copiloto/admin` → 404 (ponte só aceita a lista fixa).
- `https://<api>/api/plano` sem token → 401.
- `https://<api>/docs` → 404 (produção).

## Trocar o token (rotação)

Gere um novo, atualize primeiro no Render e logo em seguida no Vercel (e faça um redeploy no Vercel).
