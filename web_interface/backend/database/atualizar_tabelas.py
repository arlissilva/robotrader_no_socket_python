import time
from psycopg2 import OperationalError
from db import conectar

def criar_tabelas():
    # Tenta conectar aguardando o banco subir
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

    # --- Tabelas base ---
    cur.execute("""
    CREATE TABLE IF NOT EXISTS saldo (
        id SERIAL PRIMARY KEY,
        valor DOUBLE PRECISION,
        atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS ordens (
        id SERIAL PRIMARY KEY,
        ativo VARCHAR(20),
        tipo VARCHAR(10),
        preco DOUBLE PRECISION,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS ativos_configurados (
        id SERIAL PRIMARY KEY,
        simbolo VARCHAR(20) UNIQUE,
        valor_ponto DOUBLE PRECISION DEFAULT 1.0,
        limite_lucro DOUBLE PRECISION DEFAULT 30.0,
        limite_perda DOUBLE PRECISION DEFAULT -200.0
    );

    CREATE TABLE IF NOT EXISTS candles (
        id SERIAL PRIMARY KEY,
        ativo VARCHAR(20),
        time TIMESTAMP,
        open DOUBLE PRECISION,
        high DOUBLE PRECISION,
        low DOUBLE PRECISION,
        close DOUBLE PRECISION,
        tick_volume DOUBLE PRECISION,
        UNIQUE(ativo, time)
    );

    CREATE TABLE IF NOT EXISTS resultados (
        id SERIAL PRIMARY KEY,
        ativo VARCHAR(20),
        tipo_entrada VARCHAR(10),
        preco_entrada DOUBLE PRECISION,
        tipo_saida VARCHAR(10),
        preco_saida DOUBLE PRECISION,
        lucro DOUBLE PRECISION,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS posicao_aberta (
        id SERIAL PRIMARY KEY,
        ativo VARCHAR(20) UNIQUE,
        tipo VARCHAR(10),
        preco DOUBLE PRECISION,
        aberto_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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

    # --- Adiciona campo de múltiplos robôs ---
    cur.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name='ordens' AND column_name='nome_robo'
        ) THEN
            ALTER TABLE ordens ADD COLUMN nome_robo TEXT DEFAULT 'robodaytrade';
        END IF;
    END$$;
    """)
    cur.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name='resultados' AND column_name='nome_robo'
        ) THEN
            ALTER TABLE resultados ADD COLUMN nome_robo TEXT DEFAULT 'robodaytrade';
        END IF;
    END$$;
    """)

    # --- Parametros IA: garantir auto-increment e estrutura moderna ---
    cur.execute("""
    DO $$
    BEGIN
        IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name='parametros_ia' AND column_name='id'
        ) THEN
            BEGIN
                ALTER TABLE parametros_ia ALTER COLUMN id DROP DEFAULT;
            EXCEPTION WHEN others THEN NULL;
            END;
            IF NOT EXISTS (
                SELECT 1 FROM pg_class WHERE relname = 'parametros_ia_id_seq'
            ) THEN
                CREATE SEQUENCE parametros_ia_id_seq;
                ALTER TABLE parametros_ia ALTER COLUMN id SET DEFAULT nextval('parametros_ia_id_seq');
                PERFORM setval('parametros_ia_id_seq', COALESCE((SELECT MAX(id) FROM parametros_ia), 0) + 1, false);
            ELSE
                ALTER TABLE parametros_ia ALTER COLUMN id SET DEFAULT nextval('parametros_ia_id_seq');
            END IF;
        END IF;
    END$$;
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS parametros_ia (
        id SERIAL PRIMARY KEY,
        nome TEXT,
        descricao TEXT,
        params JSONB,
        is_default BOOLEAN NOT NULL DEFAULT FALSE,
        ativo BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        rsi_6 INTEGER DEFAULT 6,
        rsi_14 INTEGER DEFAULT 14,
        rsi_21 INTEGER DEFAULT 21,
        limiar DOUBLE PRECISION DEFAULT 0.7
    );
    """)

    # Popular antigos com estrutura padrão
    cur.execute("""
    UPDATE parametros_ia
    SET params = jsonb_build_object(
        'features', jsonb_build_object(
            'triple_rsi', jsonb_build_object(
                'enabled', true,
                'periods', jsonb_build_array(
                    COALESCE(rsi_6, 6),
                    COALESCE(rsi_14, 14),
                    COALESCE(rsi_21, 21)
                )
            ),
            'returns', jsonb_build_object('enabled', true, 'window', 1),
            'vol',     jsonb_build_object('enabled', false, 'window', 20, 'method', 'std'),
            'macd',    jsonb_build_object('enabled', false, 'fast', 12, 'slow', 26, 'signal', 9),
            'sma',     jsonb_build_object('enabled', false, 'windows', jsonb_build_array(9, 21, 50)),
            'ema',     jsonb_build_object('enabled', false, 'windows', jsonb_build_array(20))
        ),
        'filters', jsonb_build_object(
            'tendencia', true,
            'horario',   jsonb_build_object('enabled', false, 'start', '09:05', 'end', '17:55', 'timezone', 'America/Sao_Paulo'),
            'volume',    jsonb_build_object('enabled', false, 'min', 100),
            'pavio',     jsonb_build_object('enabled', false, 'max_pct', 0.6)
        ),
        'inference', jsonb_build_object(
            'threshold', COALESCE(limiar, 0.7),
            'close_signal', jsonb_build_object('enabled', true)
        )
    )
    WHERE params IS NULL;
    """)

    cur.execute("""
    UPDATE parametros_ia
    SET nome = COALESCE(nome, 'default_' || id::text);
    """)
    cur.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_indexes
            WHERE schemaname = 'public' AND indexname = 'uq_parametros_ia_nome'
        ) THEN
            CREATE UNIQUE INDEX uq_parametros_ia_nome ON parametros_ia (nome);
        END IF;
    END$$;
    """)

    cur.execute("""
    UPDATE parametros_ia
    SET is_default = TRUE
    WHERE id = (
        SELECT id FROM parametros_ia ORDER BY id ASC LIMIT 1
    )
    AND NOT EXISTS (SELECT 1 FROM parametros_ia WHERE is_default = TRUE);
    """)

    cur.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_indexes
            WHERE schemaname='public' AND indexname='idx_parametros_ia_params_gin'
        ) THEN
            CREATE INDEX idx_parametros_ia_params_gin ON parametros_ia USING GIN (params);
        END IF;
    END$$;
    """)

    cur.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name='ativos_configurados' AND column_name='parametros_ia_id'
        ) THEN
            ALTER TABLE ativos_configurados
            ADD COLUMN parametros_ia_id INTEGER REFERENCES parametros_ia(id) ON DELETE SET NULL;
        END IF;
    END$$;
    """)

    cur.execute("""
    UPDATE ativos_configurados a
    SET parametros_ia_id = p.id
    FROM parametros_ia p
    WHERE p.is_default = TRUE
      AND (a.parametros_ia_id IS NULL);
    """)

    cur.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_indexes
            WHERE schemaname='public' AND indexname='idx_candles_ativo_time'
        ) THEN
            CREATE INDEX idx_candles_ativo_time ON candles (ativo, time);
        END IF;
    END$$;
    """)

    # --- Nova tabela: robôs ---
    cur.execute("""
    CREATE TABLE IF NOT EXISTS robos (
        id SERIAL PRIMARY KEY,
        nome TEXT UNIQUE NOT NULL,
        descricao TEXT,
        ativo BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """)

    # função genérica para updated_at
    cur.execute("""
    CREATE OR REPLACE FUNCTION set_updated_at()
    RETURNS TRIGGER AS $$
    BEGIN
       NEW.updated_at = NOW();
       RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;
    """)

    # trigger para robos
    cur.execute("""
    DO $$
    BEGIN
      IF NOT EXISTS (
        SELECT 1 FROM pg_trigger WHERE tgname = 'trg_robos_set_updated_at'
      ) THEN
        CREATE TRIGGER trg_robos_set_updated_at
          BEFORE UPDATE ON robos
          FOR EACH ROW
          EXECUTE FUNCTION set_updated_at();
      END IF;
    END$$;
    """)

    # índice único reforçado (já há UNIQUE, mas não faz mal)
    cur.execute("""
    DO $$
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_indexes
            WHERE indexname='uq_robos_nome'
        ) THEN
            CREATE UNIQUE INDEX uq_robos_nome ON robos (nome);
        END IF;
    END$$;
    """)

    # insere robô padrão se não existir
    cur.execute("""
    INSERT INTO robos (nome, descricao, ativo)
    SELECT 'robodaytrade', 'Robô padrão de daytrade', TRUE
    WHERE NOT EXISTS (SELECT 1 FROM robos);
    """)

    conn.commit()
    conn.close()
    print("✅ Tabelas criadas/atualizadas com sucesso.")

if __name__ == "__main__":
    criar_tabelas()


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

#     # --- Tabelas base ---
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

#     # --- Adiciona campo de múltiplos robôs ---
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF NOT EXISTS (
#             SELECT 1 FROM information_schema.columns
#             WHERE table_name='ordens' AND column_name='nome_robo'
#         ) THEN
#             ALTER TABLE ordens ADD COLUMN nome_robo TEXT DEFAULT 'robodaytrade';
#         END IF;
#     END$$;
#     """)
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF NOT EXISTS (
#             SELECT 1 FROM information_schema.columns
#             WHERE table_name='resultados' AND column_name='nome_robo'
#         ) THEN
#             ALTER TABLE resultados ADD COLUMN nome_robo TEXT DEFAULT 'robodaytrade';
#         END IF;
#     END$$;
#     """)

#     # --- Parametros IA: garantir auto-increment e estrutura moderna ---
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF EXISTS (
#             SELECT 1 FROM information_schema.columns
#             WHERE table_name='parametros_ia' AND column_name='id'
#         ) THEN
#             BEGIN
#                 ALTER TABLE parametros_ia ALTER COLUMN id DROP DEFAULT;
#             EXCEPTION WHEN others THEN NULL;
#             END;
#             IF NOT EXISTS (
#                 SELECT 1 FROM pg_class WHERE relname = 'parametros_ia_id_seq'
#             ) THEN
#                 CREATE SEQUENCE parametros_ia_id_seq;
#                 ALTER TABLE parametros_ia ALTER COLUMN id SET DEFAULT nextval('parametros_ia_id_seq');
#                 PERFORM setval('parametros_ia_id_seq', COALESCE((SELECT MAX(id) FROM parametros_ia), 0) + 1, false);
#             ELSE
#                 ALTER TABLE parametros_ia ALTER COLUMN id SET DEFAULT nextval('parametros_ia_id_seq');
#             END IF;
#         END IF;
#     END$$;
#     """)

#     cur.execute("""
#     CREATE TABLE IF NOT EXISTS parametros_ia (
#         id SERIAL PRIMARY KEY,
#         nome TEXT,
#         descricao TEXT,
#         params JSONB,
#         is_default BOOLEAN NOT NULL DEFAULT FALSE,
#         ativo BOOLEAN NOT NULL DEFAULT TRUE,
#         created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
#         updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
#         rsi_6 INTEGER DEFAULT 6,
#         rsi_14 INTEGER DEFAULT 14,
#         rsi_21 INTEGER DEFAULT 21,
#         limiar DOUBLE PRECISION DEFAULT 0.7
#     );
#     """)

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

#     cur.execute("""
#     UPDATE parametros_ia
#     SET nome = COALESCE(nome, 'default_' || id::text);
#     """)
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

#     cur.execute("""
#     UPDATE parametros_ia
#     SET is_default = TRUE
#     WHERE id = (
#         SELECT id FROM parametros_ia ORDER BY id ASC LIMIT 1
#     )
#     AND NOT EXISTS (SELECT 1 FROM parametros_ia WHERE is_default = TRUE);
#     """)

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

#     cur.execute("""
#     UPDATE ativos_configurados a
#     SET parametros_ia_id = p.id
#     FROM parametros_ia p
#     WHERE p.is_default = TRUE
#       AND (a.parametros_ia_id IS NULL);
#     """)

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

#     # --- Nova tabela: robôs ---
#     cur.execute("""
#     CREATE TABLE IF NOT EXISTS robos (
#         id SERIAL PRIMARY KEY,
#         nome TEXT UNIQUE NOT NULL,
#         descricao TEXT,
#         ativo BOOLEAN NOT NULL DEFAULT TRUE,
#         created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
#         updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
#     );
#     """)

#     # Garante índice único (já feito por UNIQUE, mas reforça se quiser)
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF NOT EXISTS (
#             SELECT 1 FROM pg_indexes
#             WHERE indexname='uq_robos_nome'
#         ) THEN
#             CREATE UNIQUE INDEX uq_robos_nome ON robos (nome);
#         END IF;
#     END$$;
#     """)

#     # Insere um robô padrão se não houver nenhum
#     cur.execute("""
#     INSERT INTO robos (nome, descricao, ativo)
#     SELECT 'robodaytrade', 'Robô padrão de daytrade', TRUE
#     WHERE NOT EXISTS (SELECT 1 FROM robos);
#     """)

#     conn.commit()
#     conn.close()
#     print("✅ Tabelas criadas/atualizadas com sucesso.")

# if __name__ == "__main__":
#     criar_tabelas()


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

#     # --- Tabelas base ---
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

#     # --- Adiciona campo de múltiplos robôs ---
#     # Para ORDENS
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF NOT EXISTS (
#             SELECT 1 FROM information_schema.columns
#             WHERE table_name='ordens' AND column_name='nome_robo'
#         ) THEN
#             ALTER TABLE ordens ADD COLUMN nome_robo TEXT DEFAULT 'default';
#         END IF;
#     END$$;
#     """)
#     # Para RESULTADOS
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF NOT EXISTS (
#             SELECT 1 FROM information_schema.columns
#             WHERE table_name='resultados' AND column_name='nome_robo'
#         ) THEN
#             ALTER TABLE resultados ADD COLUMN nome_robo TEXT DEFAULT 'default';
#         END IF;
#     END$$;
#     """)

#     # --- Parametros IA: garantir auto-increment e estrutura moderna ---
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF EXISTS (
#             SELECT 1 FROM information_schema.columns
#             WHERE table_name='parametros_ia' AND column_name='id'
#         ) THEN
#             BEGIN
#                 ALTER TABLE parametros_ia ALTER COLUMN id DROP DEFAULT;
#             EXCEPTION WHEN others THEN NULL;
#             END;
#             IF NOT EXISTS (
#                 SELECT 1 FROM pg_class WHERE relname = 'parametros_ia_id_seq'
#             ) THEN
#                 CREATE SEQUENCE parametros_ia_id_seq;
#                 ALTER TABLE parametros_ia ALTER COLUMN id SET DEFAULT nextval('parametros_ia_id_seq');
#                 PERFORM setval('parametros_ia_id_seq', COALESCE((SELECT MAX(id) FROM parametros_ia), 0) + 1, false);
#             ELSE
#                 ALTER TABLE parametros_ia ALTER COLUMN id SET DEFAULT nextval('parametros_ia_id_seq');
#             END IF;
#         END IF;
#     END$$;
#     """)

#     cur.execute("""
#     CREATE TABLE IF NOT EXISTS parametros_ia (
#         id SERIAL PRIMARY KEY,
#         nome TEXT,
#         descricao TEXT,
#         params JSONB,
#         is_default BOOLEAN NOT NULL DEFAULT FALSE,
#         ativo BOOLEAN NOT NULL DEFAULT TRUE,
#         created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
#         updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
#         rsi_6 INTEGER DEFAULT 6,
#         rsi_14 INTEGER DEFAULT 14,
#         rsi_21 INTEGER DEFAULT 21,
#         limiar DOUBLE PRECISION DEFAULT 0.7
#     );
#     """)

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

#     cur.execute("""
#     UPDATE parametros_ia
#     SET nome = COALESCE(nome, 'default_' || id::text);
#     """)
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

#     cur.execute("""
#     UPDATE parametros_ia
#     SET is_default = TRUE
#     WHERE id = (
#         SELECT id FROM parametros_ia ORDER BY id ASC LIMIT 1
#     )
#     AND NOT EXISTS (SELECT 1 FROM parametros_ia WHERE is_default = TRUE);
#     """)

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

#     cur.execute("""
#     UPDATE ativos_configurados a
#     SET parametros_ia_id = p.id
#     FROM parametros_ia p
#     WHERE p.is_default = TRUE
#       AND (a.parametros_ia_id IS NULL);
#     """)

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

#     # --- Tabelas base ---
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

#     # --- Parametros IA: garantir auto-increment e estrutura moderna ---
#     # Garante campo id SERIAL, mesmo para bases antigas
#     cur.execute("""
#     DO $$
#     BEGIN
#         IF EXISTS (
#             SELECT 1 FROM information_schema.columns
#             WHERE table_name='parametros_ia' AND column_name='id'
#         ) THEN
#             -- Remove o default antigo (caso exista)
#             BEGIN
#                 ALTER TABLE parametros_ia ALTER COLUMN id DROP DEFAULT;
#             EXCEPTION WHEN others THEN NULL;
#             END;
#             -- Cria sequência se necessário e seta default
#             IF NOT EXISTS (
#                 SELECT 1 FROM pg_class WHERE relname = 'parametros_ia_id_seq'
#             ) THEN
#                 CREATE SEQUENCE parametros_ia_id_seq;
#                 ALTER TABLE parametros_ia ALTER COLUMN id SET DEFAULT nextval('parametros_ia_id_seq');
#                 PERFORM setval('parametros_ia_id_seq', COALESCE((SELECT MAX(id) FROM parametros_ia), 0) + 1, false);
#             ELSE
#                 ALTER TABLE parametros_ia ALTER COLUMN id SET DEFAULT nextval('parametros_ia_id_seq');
#             END IF;
#         END IF;
#     END$$;
#     """)

#     # Cria tabela já moderna, caso não exista
#     cur.execute("""
#     CREATE TABLE IF NOT EXISTS parametros_ia (
#         id SERIAL PRIMARY KEY,
#         nome TEXT,
#         descricao TEXT,
#         params JSONB,
#         is_default BOOLEAN NOT NULL DEFAULT FALSE,
#         ativo BOOLEAN NOT NULL DEFAULT TRUE,
#         created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
#         updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
#         rsi_6 INTEGER DEFAULT 6,
#         rsi_14 INTEGER DEFAULT 14,
#         rsi_21 INTEGER DEFAULT 21,
#         limiar DOUBLE PRECISION DEFAULT 0.7
#     );
#     """)

#     # Popular params JSON nos antigos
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

#     # Garante nomes únicos
#     cur.execute("""
#     UPDATE parametros_ia
#     SET nome = COALESCE(nome, 'default_' || id::text);
#     """)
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

#     # Garante pelo menos um pacote default
#     cur.execute("""
#     UPDATE parametros_ia
#     SET is_default = TRUE
#     WHERE id = (
#         SELECT id FROM parametros_ia ORDER BY id ASC LIMIT 1
#     )
#     AND NOT EXISTS (SELECT 1 FROM parametros_ia WHERE is_default = TRUE);
#     """)

#     # Índice GIN em params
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

#     # Relacionar ativos_configurados a parametros_ia (pacote por ativo)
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

#     # Índices auxiliares/otimizações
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

