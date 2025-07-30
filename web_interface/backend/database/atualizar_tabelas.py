# import time
# from psycopg2 import OperationalError
# from db import conectar

# def criar_tabelas():
#     # Tenta conectar aguardando o banco subir
#     for tentativa in range(10):
#         try:
#             conn = conectar()
#             print(f"✅ Conectado ao banco de dados na tentativa {tentativa + 1}")
#             break
#         except OperationalError:
#             print(f"⏳ Tentativa {tentativa + 1}/10: aguardando banco de dados...")
#             time.sleep(2)
#     else:
#         print("❌ Banco de dados indisponível após várias tentativas. Abortando.")
#         return

#     cur = conn.cursor()

#     # --- Tabelas base (mantidas) ---
#     cur.execute("""
#     CREATE TABLE IF NOT EXISTS saldo (
#         id SERIAL PRIMARY KEY,
#         valor DOUBLE PRECISION,
#         atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#     );

#     CREATE TABLE IF NOT EXISTS ordens (
#         id SERIAL PRIMARY KEY,
#         ativo VARCHAR(20),
#         tipo VARCHAR(10),
#         preco DOUBLE PRECISION,
#         timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#     );

#     CREATE TABLE IF NOT EXISTS ativos_configurados (
#         id SERIAL PRIMARY KEY,
#         simbolo VARCHAR(20) UNIQUE,
#         valor_ponto DOUBLE PRECISION DEFAULT 1.0,
#         limite_lucro DOUBLE PRECISION DEFAULT 30.0,
#         limite_perda DOUBLE PRECISION DEFAULT -200.0
#     );

#     CREATE TABLE IF NOT EXISTS candles (
#         id SERIAL PRIMARY KEY,
#         ativo VARCHAR(20),
#         time TIMESTAMP,
#         open DOUBLE PRECISION,
#         high DOUBLE PRECISION,
#         low DOUBLE PRECISION,
#         close DOUBLE PRECISION,
#         tick_volume DOUBLE PRECISION,
#         UNIQUE(ativo, time)
#     );

#     CREATE TABLE IF NOT EXISTS resultados (
#         id SERIAL PRIMARY KEY,
#         ativo VARCHAR(20),
#         tipo_entrada VARCHAR(10),
#         preco_entrada DOUBLE PRECISION,
#         tipo_saida VARCHAR(10),
#         preco_saida DOUBLE PRECISION,
#         lucro DOUBLE PRECISION,
#         timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#     );

#     CREATE TABLE IF NOT EXISTS posicao_aberta (
#         id SERIAL PRIMARY KEY,
#         ativo VARCHAR(20) UNIQUE,
#         tipo VARCHAR(10),
#         preco DOUBLE PRECISION,
#         aberto_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#     );

#     -- Tabela existente de parâmetros da IA (mantendo compatibilidade)
#     CREATE TABLE IF NOT EXISTS parametros_ia (
#         id INTEGER PRIMARY KEY DEFAULT 1,
#         rsi_6 INTEGER DEFAULT 6,
#         rsi_14 INTEGER DEFAULT 14,
#         rsi_21 INTEGER DEFAULT 21,
#         limiar DOUBLE PRECISION DEFAULT 0.7
#     );

#     CREATE TABLE IF NOT EXISTS analises_ia (
#         id SERIAL PRIMARY KEY,
#         timestamp TIMESTAMP,
#         ativo TEXT,
#         close DOUBLE PRECISION,
#         rsi_6 DOUBLE PRECISION,
#         rsi_14 DOUBLE PRECISION,
#         rsi_21 DOUBLE PRECISION,
#         mm_curta DOUBLE PRECISION,
#         mm_longa DOUBLE PRECISION,
#         volume DOUBLE PRECISION,
#         sinal TEXT
#     );
#     """)

#     # --- Migração/Evolução de parametros_ia para "pacotes de features" ---
#     # 1) Remover default fixo do id (para permitir múltiplos registros/pacotes)
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF EXISTS (
#             SELECT 1
#             FROM information_schema.columns
#             WHERE table_name='parametros_ia' AND column_name='id'
#         ) THEN
#             -- Tenta remover DEFAULT se for 1
#             BEGIN
#                 ALTER TABLE parametros_ia ALTER COLUMN id DROP DEFAULT;
#             EXCEPTION WHEN others THEN
#                 -- ignora caso já não tenha default
#                 NULL;
#             END;
#         END IF;
#     END$$;
#     """)

#     # 2) Adicionar colunas novas, se não existirem
#     cur.execute("""
#     ALTER TABLE parametros_ia
#         ADD COLUMN IF NOT EXISTS nome TEXT,
#         ADD COLUMN IF NOT EXISTS descricao TEXT,
#         ADD COLUMN IF NOT EXISTS params JSONB,
#         ADD COLUMN IF NOT EXISTS is_default BOOLEAN NOT NULL DEFAULT FALSE,
#         ADD COLUMN IF NOT EXISTS ativo BOOLEAN NOT NULL DEFAULT TRUE,
#         ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
#         ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();
#     """)

#     # 3) Popular params JSON a partir dos campos antigos se estiver NULL
#     #    (MVP: cria estrutura com triple_rsi + threshold; filtros default simples)
#     cur.execute("""
#     UPDATE parametros_ia
#     SET params = jsonb_build_object(
#         'features', jsonb_build_object(
#             'triple_rsi', jsonb_build_object(
#                 'enabled', true,
#                 'periods', jsonb_build_array(
#                     COALESCE(rsi_6, 6),
#                     COALESCE(rsi_14, 14),
#                     COALESCE(rsi_21, 21)
#                 )
#             ),
#             'returns', jsonb_build_object('enabled', true, 'window', 1),
#             'vol',     jsonb_build_object('enabled', false, 'window', 20, 'method', 'std'),
#             'macd',    jsonb_build_object('enabled', false, 'fast', 12, 'slow', 26, 'signal', 9),
#             'sma',     jsonb_build_object('enabled', false, 'windows', jsonb_build_array(9, 21, 50)),
#             'ema',     jsonb_build_object('enabled', false, 'windows', jsonb_build_array(20))
#         ),
#         'filters', jsonb_build_object(
#             'tendencia', true,
#             'horario',   jsonb_build_object('enabled', false, 'start', '09:05', 'end', '17:55', 'timezone', 'America/Sao_Paulo'),
#             'volume',    jsonb_build_object('enabled', false, 'min', 100),
#             'pavio',     jsonb_build_object('enabled', false, 'max_pct', 0.6)
#         ),
#         'inference', jsonb_build_object(
#             'threshold', COALESCE(limiar, 0.7),
#             'close_signal', jsonb_build_object('enabled', true)
#         )
#     )
#     WHERE params IS NULL;
#     """)

#     # 4) Garantir que todos tenham 'nome' único
#     cur.execute("""
#     UPDATE parametros_ia
#     SET nome = COALESCE(nome, 'default_' || id::text);
#     """)
#     # Índice único do nome (evita duplicidades no CRUD)
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF NOT EXISTS (
#             SELECT 1 FROM pg_indexes
#             WHERE schemaname = 'public' AND indexname = 'uq_parametros_ia_nome'
#         ) THEN
#             CREATE UNIQUE INDEX uq_parametros_ia_nome ON parametros_ia (nome);
#         END IF;
#     END$$;
#     """)

#     # 5) Garantir que exista pelo menos um pacote default
#     cur.execute("""
#     UPDATE parametros_ia
#     SET is_default = TRUE
#     WHERE id = (
#         SELECT id FROM parametros_ia ORDER BY id ASC LIMIT 1
#     )
#     AND NOT EXISTS (SELECT 1 FROM parametros_ia WHERE is_default = TRUE);
#     """)

#     # 6) Índice GIN em params (buscas futuras mais rápidas)
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF NOT EXISTS (
#             SELECT 1 FROM pg_indexes
#             WHERE schemaname='public' AND indexname='idx_parametros_ia_params_gin'
#         ) THEN
#             CREATE INDEX idx_parametros_ia_params_gin ON parametros_ia USING GIN (params);
#         END IF;
#     END$$;
#     """)

#     # --- Relacionar ativos_configurados a parametros_ia (pacote por ativo) ---
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF NOT EXISTS (
#             SELECT 1 FROM information_schema.columns
#             WHERE table_name='ativos_configurados' AND column_name='parametros_ia_id'
#         ) THEN
#             ALTER TABLE ativos_configurados
#             ADD COLUMN parametros_ia_id INTEGER REFERENCES parametros_ia(id) ON DELETE SET NULL;
#         END IF;
#     END$$;
#     """)

#     # Definir o pacote default para ativos sem pacote definido
#     cur.execute("""
#     UPDATE ativos_configurados a
#     SET parametros_ia_id = p.id
#     FROM parametros_ia p
#     WHERE p.is_default = TRUE
#       AND (a.parametros_ia_id IS NULL);
#     """)

#     # --- Índices auxiliares/otimizações ---
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF NOT EXISTS (
#             SELECT 1 FROM pg_indexes
#             WHERE schemaname='public' AND indexname='idx_candles_ativo_time'
#         ) THEN
#             CREATE INDEX idx_candles_ativo_time ON candles (ativo, time);
#         END IF;
#     END$$;
#     """)

#     conn.commit()
#     conn.close()
#     print("✅ Tabelas criadas/atualizadas com sucesso.")

# if __name__ == "__main__":
#     criar_tabelas()


import time
from psycopg2 import OperationalError
from db import conectar

def criar_tabelas():
    for tentativa in range(10):
        try:
            conn = conectar()
            print(f"✅ Conectado ao banco de dados na tentativa {tentativa + 1}")
            break
        except OperationalError:
            print(f"⏳ Tentativa {tentativa + 1}/10: aguardando banco de dados...")
            time.sleep(2)
    else:
        print("❌ Banco de dados indisponível após várias tentativas. Abortando.")
        return

    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS saldo (
        id SERIAL PRIMARY KEY,
        valor FLOAT,
        atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS ordens (
        id SERIAL PRIMARY KEY,
        ativo VARCHAR(20),
        tipo VARCHAR(10),
        preco FLOAT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS ativos_configurados (
        id SERIAL PRIMARY KEY,
        simbolo VARCHAR(20) UNIQUE,
        valor_ponto FLOAT DEFAULT 1.0,
        limite_lucro FLOAT DEFAULT 30.0,
        limite_perda FLOAT DEFAULT -200.0
    );

    CREATE TABLE IF NOT EXISTS candles (
        id SERIAL PRIMARY KEY,
        ativo VARCHAR(20),
        time TIMESTAMP,
        open FLOAT,
        high FLOAT,
        low FLOAT,
        close FLOAT,
        tick_volume FLOAT,
        UNIQUE(ativo, time)
    );

    CREATE TABLE IF NOT EXISTS resultados (
        id SERIAL PRIMARY KEY,
        ativo VARCHAR(20),
        tipo_entrada VARCHAR(10),
        preco_entrada FLOAT,
        tipo_saida VARCHAR(10),
        preco_saida FLOAT,
        lucro FLOAT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS posicao_aberta (
        id SERIAL PRIMARY KEY,
        ativo VARCHAR(20) UNIQUE,
        tipo VARCHAR(10),
        preco FLOAT,
        aberto_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS parametros_ia (
        id INTEGER PRIMARY KEY DEFAULT 1,
        rsi_6 INTEGER DEFAULT 6,
        rsi_14 INTEGER DEFAULT 14,
        rsi_21 INTEGER DEFAULT 21,
        limiar FLOAT DEFAULT 0.7
    );

    CREATE TABLE IF NOT EXISTS analises_ia (
        id SERIAL PRIMARY KEY,
        timestamp TIMESTAMP,
        ativo TEXT,
        close DOUBLE PRECISION,
        rsi_6 DOUBLE PRECISION,
        rsi_14 DOUBLE PRECISION,
        rsi_21 DOUBLE PRECISION,
        mm_curta DOUBLE PRECISION,
        mm_longa DOUBLE PRECISION,
        volume DOUBLE PRECISION,
        sinal TEXT
    );
    """)

    conn.commit()
    conn.close()
    print("✅ Tabelas criadas com sucesso.")

if __name__ == "__main__":
    criar_tabelas()