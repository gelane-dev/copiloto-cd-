-- Papel da API: só leitura (princípio do menor privilégio).
--
-- A senha NÃO fica neste arquivo. Crie o papel `copiloto_api` antes, pelo painel do Neon
-- (Roles > New role), que gera a senha; ela vai só para a variável DATABASE_URL do Render.
-- Se a API vazar a URL, quem a tiver só consegue LER dados fictícios, nunca apagar ou alterar.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'copiloto_api') THEN
        RAISE EXCEPTION 'Crie antes o papel copiloto_api no painel do Neon (Roles > New role).';
    END IF;
END $$;

-- Ninguém além do dono cria objetos no schema público.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- A API só lê.
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM copiloto_api;
GRANT USAGE ON SCHEMA public TO copiloto_api;
GRANT SELECT ON operacao, transportadoras, pedidos, produtividade TO copiloto_api;

-- Consultas da API nunca podem travar o banco por muito tempo, e só leem.
-- No Neon, o dono do banco não pode alterar papéis criados pelo painel; nesse caso fica o aviso,
-- e a garantia vem da própria API (transação só leitura e SET LOCAL statement_timeout em cada leitura)
-- e dos GRANTs acima, que já impedem qualquer escrita.
DO $$
BEGIN
    ALTER ROLE copiloto_api SET statement_timeout = '10s';
    ALTER ROLE copiloto_api SET default_transaction_read_only = on;
EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE 'Sem permissão para ALTER ROLE copiloto_api: limites aplicados pela API.';
END $$;
