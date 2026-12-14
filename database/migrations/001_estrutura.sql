-- Copiloto do CD: estrutura do banco (Postgres / Neon).
--
-- Privacidade por desenho: nenhuma tabela guarda dado pessoal. Não existe nome, CPF, e-mail,
-- telefone nem endereço de cliente. O pedido só tem o que a operação do CD precisa:
-- marca, canal, transportadora, datas, status, quantidade e valor.

-- A data do "dia da operação". A API calcula o plano em relação a ela (e não a "hoje"),
-- para a demonstração continuar coerente nos dias seguintes.
CREATE TABLE IF NOT EXISTS operacao (
    id              smallint    PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    data_referencia date        NOT NULL,
    atualizado_em   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS transportadoras (
    nome          text PRIMARY KEY CHECK (length(nome) BETWEEN 1 AND 80),
    horario_corte time NOT NULL
);

CREATE TABLE IF NOT EXISTS pedidos (
    pedido_id        text          PRIMARY KEY CHECK (pedido_id ~ '^[A-Z]{2,5}-[0-9]{1,12}$'),
    marca            text          NOT NULL CHECK (length(marca) BETWEEN 1 AND 80),
    canal            text          NOT NULL CHECK (canal IN ('ecommerce', 'loja', 'atacado')),
    transportadora   text          NOT NULL REFERENCES transportadoras (nome),
    data_hora_pedido timestamp     NOT NULL,
    prazo_prometido  date          NOT NULL,
    status           text          NOT NULL CHECK (status IN
                         ('aguardando_separacao', 'em_separacao', 'separado', 'conferido', 'expedido')),
    qtd_itens        integer       NOT NULL CHECK (qtd_itens > 0),
    valor_total      numeric(12,2) NOT NULL CHECK (valor_total >= 0)
);
CREATE INDEX IF NOT EXISTS pedidos_status_idx ON pedidos (status);

CREATE TABLE IF NOT EXISTS produtividade (
    data          date     NOT NULL,
    turno         text     NOT NULL CHECK (turno IN ('manha', 'tarde', 'noite')),
    hora          smallint NOT NULL CHECK (hora BETWEEN 0 AND 23),
    etapa         text     NOT NULL CHECK (etapa IN ('separacao', 'conferencia', 'expedicao')),
    volumes       integer  NOT NULL CHECK (volumes >= 0),
    meta_por_hora integer  NOT NULL CHECK (meta_por_hora >= 0),
    pessoas       integer  NOT NULL CHECK (pessoas >= 0),
    PRIMARY KEY (data, turno, hora, etapa)
);

COMMENT ON TABLE pedidos IS 'Pedidos do CD. Sem dados pessoais de clientes (privacidade por desenho).';
