import sys
import os
import time
from datetime import datetime
import MetaTrader5 as mt5
import pandas as pd
import json

# Nome do robô (padrão, pode vir por ENV)
NOME_ROBO = os.environ.get("NOME_ROBO", "robodaytrade")

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

from robot_trader.coletar_e_salvar_candles import coletar_candles_mt5
from robot_trader.ia.treinar_modelo_ia import treinar_e_avaliar_modelos
from robot_trader.ia.lightgbm_model import prever_sinal
from robot_trader.mt5_interface import inicializar_mt5, enviar_ordem_compra, enviar_ordem_venda
from web_interface.backend.database.db import conectar
from robot_trader.ia.feature_engineering import calcular_features_dinamicas, aplicar_filtros_dinamicos


def garantir_robo_no_db(nome):
    conn = conectar()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO robos (nome, descricao, ativo)
            VALUES (%s, %s, TRUE)
            ON CONFLICT (nome) DO NOTHING
        """, (nome, f"Robô com nome customizado '{nome}'"))
        conn.commit()
    finally:
        conn.close()


def obter_ativo_configurado():
    conn = conectar()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT simbolo, valor_ponto, limite_lucro, limite_perda, parametros_ia_id
            FROM ativos_configurados
            LIMIT 1
        """)
        resultado = cur.fetchone()
    finally:
        conn.close()
    if resultado:
        return {
            "simbolo": resultado[0],
            "valor_ponto": resultado[1],
            "limite_lucro": resultado[2],
            "limite_perda": resultado[3],
            "parametros_ia_id": resultado[4]
        }
    return None


def obter_parametros_ia_do_ativo(conn, simbolo):
    cur = conn.cursor()
    cur.execute("""
        SELECT p.params
        FROM ativos_configurados a
        JOIN parametros_ia p ON a.parametros_ia_id = p.id
        WHERE a.simbolo = %s
        UNION ALL
        SELECT params FROM parametros_ia WHERE is_default = TRUE
        LIMIT 1
    """, (simbolo,))
    row = cur.fetchone()
    if not row:
        raise Exception(f"Nenhum pacote de parâmetros IA encontrado para o ativo {simbolo}")
    params = row[0]
    if isinstance(params, str):
        try:
            params = json.loads(params)
        except Exception:
            raise Exception(f"Erro ao carregar os params do JSON: {params}")
    return params


def inicializar_mt5_com_fallback():
    # tenta primeiro a função específica, depois fallback no mt5 puro
    try:
        success = inicializar_mt5()
    except Exception:
        success = False

    if not success:
        try:
            success = mt5.initialize()
        except Exception:
            success = False

    return success


def salvar_ordem(ativo, tipo, preco):
    preco = float(preco)
    conn = conectar()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO ordens (ativo, tipo, preco, nome_robo) VALUES (%s, %s, %s, %s)",
            (ativo, tipo, preco, NOME_ROBO)
        )
        conn.commit()
        print(f"💾 Ordem registrada: {tipo.upper()} {ativo} a R$ {preco:.2f} [ROBO: {NOME_ROBO}]")
    finally:
        conn.close()


def salvar_resultado(ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, valor_ponto):
    preco_entrada = float(preco_entrada)
    preco_saida = float(preco_saida)
    lucro = (preco_saida - preco_entrada) * valor_ponto
    conn = conectar()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO resultados (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, lucro, nome_robo)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, round(lucro, 2), NOME_ROBO))
        conn.commit()
        print(f"📈 Resultado salvo: {tipo_entrada} → {tipo_saida} | Lucro: R$ {lucro:.2f} [ROBO: {NOME_ROBO}]")
    finally:
        conn.close()


def salvar_saldo():
    print("\n💰 Coletando saldo do MetaTrader 5...")
    if not inicializar_mt5_com_fallback():
        print(f"❌ Erro ao iniciar MT5 [ROBO: {NOME_ROBO}]")
        return
    info = mt5.account_info()
    mt5.shutdown()
    if info is None:
        print("⚠️ Erro ao obter info da conta.")
        return
    conn = conectar()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO saldo (valor) VALUES (%s)", (info.balance,))
        conn.commit()
        print(f"💾 Saldo salvo: R$ {info.balance:.2f} [ROBO: {NOME_ROBO}]")
    finally:
        conn.close()


def salvar_posicao(ativo, tipo, preco):
    conn = conectar()
    cur = conn.cursor()
    try:
        if tipo is None or preco is None:
            cur.execute("DELETE FROM posicao_aberta WHERE ativo = %s", (ativo,))
        else:
            preco = float(preco)
            cur.execute("""
                INSERT INTO posicao_aberta (ativo, tipo, preco)
                VALUES (%s, %s, %s)
                ON CONFLICT (ativo) DO UPDATE SET tipo = EXCLUDED.tipo, preco = EXCLUDED.preco
            """, (ativo, tipo, preco))
        conn.commit()
    finally:
        conn.close()


def obter_posicao(ativo):
    conn = conectar()
    cur = conn.cursor()
    try:
        cur.execute("SELECT tipo, preco FROM posicao_aberta WHERE ativo = %s", (ativo,))
        resultado = cur.fetchone()
    finally:
        conn.close()
    if resultado:
        return {"tipo": resultado[0], "preco": resultado[1]}
    return None


def obter_volume_aberto(ativo, tipo):
    if not inicializar_mt5_com_fallback():
        return 0.0
    posicoes = mt5.positions_get(symbol=ativo)
    total = 0.0
    if posicoes is not None:
        for p in posicoes:
            if tipo == "compra" and p.type == mt5.POSITION_TYPE_BUY:
                total += p.volume
            elif tipo == "venda" and p.type == mt5.POSITION_TYPE_SELL:
                total += p.volume
    mt5.shutdown()
    return round(total, 2)


def salvar_analise_ia(dados, ativo, sinal):
    row = dados.iloc[-1]
    mm_curta = float(dados["close"].rolling(window=5).mean().iloc[-1])
    mm_longa = float(dados["close"].rolling(window=21).mean().iloc[-1])

    conn = conectar()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO analises_ia (timestamp, ativo, close, rsi_6, rsi_14, rsi_21,
                                     mm_curta, mm_longa, volume, sinal)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            row["time"].to_pydatetime() if hasattr(row["time"], "to_pydatetime") else row["time"],
            str(ativo),
            float(row["close"]),
            float(row.get("rsi_6", 0)),
            float(row.get("rsi_14", 0)),
            float(row.get("rsi_21", 0)),
            mm_curta,
            mm_longa,
            int(row["volume"]),
            str(sinal)
        ))
        conn.commit()
        print(f"🧠 IA: Sinal {sinal.upper()} registrado na tabela analises_ia. [ROBO: {NOME_ROBO}]")
    finally:
        conn.close()


def executar_robo():
    while True:
        ativo_cfg = obter_ativo_configurado()
        if not ativo_cfg:
            print("⛔ Nenhum ativo configurado no banco.")
            break

        ativo = ativo_cfg["simbolo"]
        valor_ponto = ativo_cfg["valor_ponto"]
        limite_lucro = ativo_cfg["limite_lucro"]
        limite_perda = ativo_cfg["limite_perda"]

        # obter pacote
        conn = conectar()
        try:
            pacote_params = obter_parametros_ia_do_ativo(conn, ativo)
            print(f"Pacote carregado para a IA: {pacote_params} [ROBO: {NOME_ROBO}]")
            features_cfg = pacote_params.get('features', {})
            filters_cfg = pacote_params.get('filters', {})
            inference_cfg = pacote_params.get('inference', {})
        except Exception as e:
            print("❌ Erro ao buscar parâmetros IA:", str(e))
            time.sleep(60)
            continue
        finally:
            conn.close()

        # inicializa MT5
        if not inicializar_mt5_com_fallback():
            print(f"🔄 Falha ao inicializar MT5, tentando novamente em 5s... [ROBO: {NOME_ROBO}]")
            time.sleep(5)
            continue
        #print(f"✅ MT5 inicializado com sucesso. [ROBO: {NOME_ROBO}]")

        print(f"\n⏰ {datetime.now().strftime('%H:%M:%S')} - Analisando ativo {ativo}... [ROBO: {NOME_ROBO}]")

        dados = coletar_candles_mt5(ativo, ultimos=50)
        if dados is None or dados.empty:
            print("❌ Não foi possível obter candle recente.")
            mt5.shutdown()
            time.sleep(60)
            continue

        dados.rename(columns={"tick_volume": "volume"}, inplace=True)
        dados = calcular_features_dinamicas(dados, pacote_params)

        # filtros
        dados_filtrado, motivo = aplicar_filtros_dinamicos(dados, filters_cfg)
        if motivo is not None:
            print(motivo)
            mt5.shutdown()
            time.sleep(60)
            continue

        row = dados_filtrado.iloc[-1]
        tick = {
            k: row[k]
            for k in row.index
            if k.startswith('rsi_') or k.startswith('macd') or k.startswith('sma_') or
               k.startswith('ema_') or k.startswith('ret_') or k.startswith('vol_')
        }

        print("📄 Tick usado pela IA:", tick)

        posicao = obter_posicao(ativo)
        decisao = prever_sinal(
            tick,
            posicao_atual="compra" if posicao else None,
            limiar=inference_cfg.get("threshold", 0.7),
            verboso=True
        )
        print("📊 Sinal da IA:", decisao.upper())

        salvar_analise_ia(dados, ativo, decisao)

        preco = row["close"]

        if posicao is None:
            if decisao == "compra":
                if enviar_ordem_compra():
                    salvar_ordem(ativo, "compra", preco)
                    salvar_posicao(ativo, "compra", preco)
        else:
            preco_entrada = posicao["preco"]
            volume = obter_volume_aberto(ativo, "compra")
            lucro_por_ponto = preco - preco_entrada
            lucro_total = lucro_por_ponto * valor_ponto * volume
            print(f"📈 Lucro atual: R$ {lucro_total:.2f}")

            if lucro_total >= limite_lucro or lucro_total <= limite_perda:
                if volume > 0:
                    if enviar_ordem_venda(volume=volume):
                        salvar_ordem(ativo, "venda", preco)
                        salvar_resultado(ativo, "compra", preco_entrada, "venda", preco, valor_ponto)
                        salvar_posicao(ativo, None, None)
                else:
                    print("⚠️ Nenhuma posição de compra aberta para encerrar.")
            else:
                print("⏸️ Mantendo posição aguardando lucro ou limite de perda.")

        salvar_saldo()
        mt5.shutdown()
        time.sleep(60)


if __name__ == "__main__":
    garantir_robo_no_db(NOME_ROBO)
    print(f"🚀 Iniciando robô de trade IA com loop contínuo... [ROBO: {NOME_ROBO}]\n")
    ativo_cfg = obter_ativo_configurado()
    if ativo_cfg:
        coletar_candles_mt5(ativo_cfg["simbolo"])
        treinar_e_avaliar_modelos()
        executar_robo()
    else:
        print("⚠️ Nenhum ativo configurado. Robô encerrado.")


# import sys
# import os
# import time
# from datetime import datetime, time as time_obj
# import MetaTrader5 as mt5
# import pandas as pd
# import json

# # Defina o nome do robô aqui (pode ser passado como argumento/ENV depois)
# NOME_ROBO = os.environ.get("NOME_ROBO", "robodaytrade")

# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

# from robot_trader.coletar_e_salvar_candles import coletar_candles_mt5
# from robot_trader.ia.treinar_modelo_ia import treinar_e_avaliar_modelos
# from robot_trader.ia.lightgbm_model import prever_sinal
# from robot_trader.mt5_interface import inicializar_mt5, enviar_ordem_compra, enviar_ordem_venda
# from web_interface.backend.database.db import conectar
# from robot_trader.ia.feature_engineering import calcular_features_dinamicas, aplicar_filtros_dinamicos


# def garantir_robo_no_db(nome):
#     conn = conectar()
#     cur = conn.cursor()
#     try:
#         cur.execute("""
#             INSERT INTO robos (nome, descricao, ativo)
#             VALUES (%s, %s, TRUE)
#             ON CONFLICT (nome) DO NOTHING
#         """, (nome, f"Robô com nome customizado '{nome}'"))
#         conn.commit()
#     finally:
#         conn.close()


# def obter_ativo_configurado():
#     conn = conectar()
#     cur = conn.cursor()
#     try:
#         cur.execute("""
#             SELECT simbolo, valor_ponto, limite_lucro, limite_perda, parametros_ia_id
#             FROM ativos_configurados
#             LIMIT 1
#         """)
#         resultado = cur.fetchone()
#     finally:
#         conn.close()
#     if resultado:
#         return {
#             "simbolo": resultado[0],
#             "valor_ponto": resultado[1],
#             "limite_lucro": resultado[2],
#             "limite_perda": resultado[3],
#             "parametros_ia_id": resultado[4]
#         }
#     return None


# def obter_parametros_ia_do_ativo(conn, simbolo):
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT p.params
#         FROM ativos_configurados a
#         JOIN parametros_ia p ON a.parametros_ia_id = p.id
#         WHERE a.simbolo = %s
#         UNION ALL
#         SELECT params FROM parametros_ia WHERE is_default = TRUE
#         LIMIT 1
#     """, (simbolo,))
#     row = cur.fetchone()
#     if not row:
#         raise Exception(f"Nenhum pacote de parâmetros IA encontrado para o ativo {simbolo}")
#     params = row[0]
#     if isinstance(params, str):
#         try:
#             params = json.loads(params)
#         except Exception:
#             raise Exception(f"Erro ao carregar os params do JSON: {params}")
#     return params


# def salvar_ordem(ativo, tipo, preco):
#     preco = float(preco)
#     conn = conectar()
#     cur = conn.cursor()
#     try:
#         cur.execute(
#             "INSERT INTO ordens (ativo, tipo, preco, nome_robo) VALUES (%s, %s, %s, %s)",
#             (ativo, tipo, preco, NOME_ROBO)
#         )
#         conn.commit()
#         print(f"💾 Ordem registrada: {tipo.upper()} {ativo} a R$ {preco:.2f} [ROBO: {NOME_ROBO}]")
#     finally:
#         conn.close()


# def salvar_resultado(ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, valor_ponto):
#     preco_entrada = float(preco_entrada)
#     preco_saida = float(preco_saida)
#     lucro = (preco_saida - preco_entrada) * valor_ponto
#     conn = conectar()
#     cur = conn.cursor()
#     try:
#         cur.execute("""
#             INSERT INTO resultados (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, lucro, nome_robo)
#             VALUES (%s, %s, %s, %s, %s, %s, %s)
#         """, (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, round(lucro, 2), NOME_ROBO))
#         conn.commit()
#         print(f"📈 Resultado salvo: {tipo_entrada} → {tipo_saida} | Lucro: R$ {lucro:.2f} [ROBO: {NOME_ROBO}]")
#     finally:
#         conn.close()


# def salvar_saldo():
#     print("\n💰 Coletando saldo do MetaTrader 5...")
#     initialized = False
#     if "inicializar_mt5" in globals():
#         try:
#             initialized = inicializar_mt5()
#         except Exception:
#             initialized = mt5.initialize()
#     else:
#         initialized = mt5.initialize()

#     if not initialized:
#         print("❌ Erro ao iniciar MT5:", mt5.last_error())
#         return
#     info = mt5.account_info()
#     mt5.shutdown()
#     if info is None:
#         print("⚠️ Erro ao obter info da conta.")
#         return
#     conn = conectar()
#     cur = conn.cursor()
#     try:
#         cur.execute("INSERT INTO saldo (valor) VALUES (%s)", (info.balance,))
#         conn.commit()
#         print(f"💾 Saldo salvo: R$ {info.balance:.2f}")
#     finally:
#         conn.close()


# def salvar_posicao(ativo, tipo, preco):
#     conn = conectar()
#     cur = conn.cursor()
#     try:
#         if tipo is None or preco is None:
#             cur.execute("DELETE FROM posicao_aberta WHERE ativo = %s", (ativo,))
#         else:
#             preco = float(preco)
#             cur.execute("""
#                 INSERT INTO posicao_aberta (ativo, tipo, preco)
#                 VALUES (%s, %s, %s)
#                 ON CONFLICT (ativo) DO UPDATE SET tipo = EXCLUDED.tipo, preco = EXCLUDED.preco
#             """, (ativo, tipo, preco))
#         conn.commit()
#     finally:
#         conn.close()


# def obter_posicao(ativo):
#     conn = conectar()
#     cur = conn.cursor()
#     try:
#         cur.execute("SELECT tipo, preco FROM posicao_aberta WHERE ativo = %s", (ativo,))
#         resultado = cur.fetchone()
#     finally:
#         conn.close()
#     if resultado:
#         return {"tipo": resultado[0], "preco": resultado[1]}
#     return None


# def obter_volume_aberto(ativo, tipo):
#     # Inicializa MT5 se necessário
#     initialized = False
#     if "inicializar_mt5" in globals():
#         try:
#             initialized = inicializar_mt5()
#         except Exception:
#             initialized = mt5.initialize()
#     else:
#         initialized = mt5.initialize()

#     if not initialized:
#         return 0.0
#     posicoes = mt5.positions_get(symbol=ativo)
#     total = 0.0
#     for p in posicoes:
#         if tipo == "compra" and p.type == mt5.POSITION_TYPE_BUY:
#             total += p.volume
#         elif tipo == "venda" and p.type == mt5.POSITION_TYPE_SELL:
#             total += p.volume
#     mt5.shutdown()
#     return round(total, 2)


# def salvar_analise_ia(dados, ativo, sinal):
#     row = dados.iloc[-1]
#     mm_curta = float(dados["close"].rolling(window=5).mean().iloc[-1])
#     mm_longa = float(dados["close"].rolling(window=21).mean().iloc[-1])

#     conn = conectar()
#     cur = conn.cursor()
#     try:
#         cur.execute("""
#             INSERT INTO analises_ia (timestamp, ativo, close, rsi_6, rsi_14, rsi_21,
#                                      mm_curta, mm_longa, volume, sinal)
#             VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
#         """, (
#             row["time"].to_pydatetime() if hasattr(row["time"], "to_pydatetime") else row["time"],
#             str(ativo),
#             float(row["close"]),
#             float(row.get("rsi_6", 0)),
#             float(row.get("rsi_14", 0)),
#             float(row.get("rsi_21", 0)),
#             mm_curta,
#             mm_longa,
#             int(row["volume"]),
#             str(sinal)
#         ))
#         conn.commit()
#         print(f"🧠 IA: Sinal {sinal.upper()} registrado na tabela analises_ia. [ROBO: {NOME_ROBO}]")
#     finally:
#         conn.close()


# def executar_robo():
#     while True:
#         ativo_cfg = obter_ativo_configurado()
#         if not ativo_cfg:
#             print("⛔ Nenhum ativo configurado no banco.")
#             break

#         ativo = ativo_cfg["simbolo"]
#         valor_ponto = ativo_cfg["valor_ponto"]
#         limite_lucro = ativo_cfg["limite_lucro"]
#         limite_perda = ativo_cfg["limite_perda"]

#         conn = conectar()
#         try:
#             pacote_params = obter_parametros_ia_do_ativo(conn, ativo)
#             print(f"Pacote carregado para a IA: {pacote_params} [ROBO: {NOME_ROBO}]")
#             features_cfg = pacote_params.get('features', {})
#             filters_cfg = pacote_params.get('filters', {})
#             inference_cfg = pacote_params.get('inference', {})
#         except Exception as e:
#             print("❌ Erro ao buscar parâmetros IA:", str(e))
#             conn.close()
#             time.sleep(60)
#             continue
#         finally:
#             conn.close()

#         # Inicializa MT5
#         initialized = False
#         if "inicializar_mt5" in globals():
#             try:
#                 initialized = inicializar_mt5()
#             except Exception:
#                 initialized = mt5.initialize()
#         else:
#             initialized = mt5.initialize()

#         if not initialized:
#             print(f"🔄 Re-inicializando conexão com MT5... [ROBO: {NOME_ROBO}]")
#             time.sleep(5)
#             continue

#         print(f"\n⏰ {datetime.now().strftime('%H:%M:%S')} - Analisando ativo {ativo}... [ROBO: {NOME_ROBO}]")

#         dados = coletar_candles_mt5(ativo, ultimos=50)
#         if dados is None or dados.empty:
#             print("❌ Não foi possível obter candle recente.")
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         dados.rename(columns={"tick_volume": "volume"}, inplace=True)
#         dados = calcular_features_dinamicas(dados, pacote_params)

#         # Filtros dinâmicos (horário, volume, pavio, tendência, etc)
#         dados_filtrado, motivo = aplicar_filtros_dinamicos(dados, filters_cfg)
#         if motivo is not None:
#             print(motivo)
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         # Última linha (candle mais recente)
#         row = dados_filtrado.iloc[-1]
#         # Use apenas as features realmente geradas
#         tick = {
#             k: row[k]
#             for k in row.index
#             if k.startswith('rsi_') or k.startswith('macd') or k.startswith('sma_') or
#                k.startswith('ema_') or k.startswith('ret_') or k.startswith('vol_')
#         }

#         print("📄 Tick usado pela IA:", tick)

#         posicao = obter_posicao(ativo)
#         decisao = prever_sinal(
#             tick,
#             posicao_atual="compra" if posicao else None,
#             limiar=inference_cfg.get("threshold", 0.7),
#             verboso=True
#         )
#         print("📊 Sinal da IA:", decisao.upper())

#         salvar_analise_ia(dados, ativo, decisao)

#         preco = row["close"]

#         if posicao is None:
#             if decisao == "compra":
#                 if enviar_ordem_compra():
#                     salvar_ordem(ativo, "compra", preco)
#                     salvar_posicao(ativo, "compra", preco)
#         else:
#             preco_entrada = posicao["preco"]
#             volume = obter_volume_aberto(ativo, "compra")
#             lucro_por_ponto = preco - preco_entrada
#             lucro_total = lucro_por_ponto * valor_ponto * volume
#             print(f"📈 Lucro atual: R$ {lucro_total:.2f}")

#             if lucro_total >= limite_lucro or lucro_total <= limite_perda:
#                 if volume > 0:
#                     if enviar_ordem_venda(volume=volume):
#                         salvar_ordem(ativo, "venda", preco)
#                         salvar_resultado(ativo, "compra", preco_entrada, "venda", preco, valor_ponto)
#                         salvar_posicao(ativo, None, None)
#                 else:
#                     print("⚠️ Nenhuma posição de compra aberta para encerrar.")
#             else:
#                 print("⏸️ Mantendo posição aguardando lucro ou limite de perda.")

#         salvar_saldo()
#         mt5.shutdown()
#         time.sleep(60)


# if __name__ == "__main__":
#     garantir_robo_no_db(NOME_ROBO)
#     print(f"🚀 Iniciando robô de trade IA com loop contínuo... [ROBO: {NOME_ROBO}]\n")
#     ativo_cfg = obter_ativo_configurado()
#     if ativo_cfg:
#         coletar_candles_mt5(ativo_cfg["simbolo"])
#         treinar_e_avaliar_modelos()
#         executar_robo()
#     else:
#         print("⚠️ Nenhum ativo configurado. Robô encerrado.")



# import sys
# import os
# import time
# from datetime import datetime, time as time_obj
# import MetaTrader5 as mt5
# import pandas as pd
# import json

# # Defina o nome do robô aqui (pode ser passado como argumento/ENV depois)
# NOME_ROBO = os.environ.get("NOME_ROBO", "default")

# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

# from robot_trader.coletar_e_salvar_candles import coletar_candles_mt5
# from robot_trader.ia.treinar_modelo_ia import treinar_e_avaliar_modelos
# from robot_trader.ia.lightgbm_model import prever_sinal
# from robot_trader.mt5_interface import inicializar_mt5, enviar_ordem_compra, enviar_ordem_venda
# from web_interface.backend.database.db import conectar
# from robot_trader.ia.feature_engineering import calcular_features_dinamicas, aplicar_filtros_dinamicos

# def obter_ativo_configurado():
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT simbolo, valor_ponto, limite_lucro, limite_perda, parametros_ia_id
#         FROM ativos_configurados
#         LIMIT 1
#     """)
#     resultado = cur.fetchone()
#     conn.close()
#     if resultado:
#         return {
#             "simbolo": resultado[0],
#             "valor_ponto": resultado[1],
#             "limite_lucro": resultado[2],
#             "limite_perda": resultado[3],
#             "parametros_ia_id": resultado[4]
#         }
#     return None

# def obter_parametros_ia_do_ativo(conn, simbolo):
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT p.params
#         FROM ativos_configurados a
#         JOIN parametros_ia p ON a.parametros_ia_id = p.id
#         WHERE a.simbolo = %s
#         UNION ALL
#         SELECT params FROM parametros_ia WHERE is_default = TRUE
#         LIMIT 1
#     """, (simbolo,))
#     row = cur.fetchone()
#     if not row:
#         raise Exception(f"Nenhum pacote de parâmetros IA encontrado para o ativo {simbolo}")
#     params = row[0]
#     if isinstance(params, str):
#         try:
#             params = json.loads(params)
#         except Exception:
#             raise Exception(f"Erro ao carregar os params do JSON: {params}")
#     return params

# def salvar_ordem(ativo, tipo, preco):
#     preco = float(preco)
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute(
#         "INSERT INTO ordens (ativo, tipo, preco, nome_robo) VALUES (%s, %s, %s, %s)",
#         (ativo, tipo, preco, NOME_ROBO)
#     )
#     conn.commit()
#     conn.close()
#     print(f"💾 Ordem registrada: {tipo.upper()} {ativo} a R$ {preco:.2f} [ROBO: {NOME_ROBO}]")

# def salvar_resultado(ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, valor_ponto):
#     preco_entrada = float(preco_entrada)
#     preco_saida = float(preco_saida)
#     lucro = (preco_saida - preco_entrada) * valor_ponto
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         INSERT INTO resultados (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, lucro, nome_robo)
#         VALUES (%s, %s, %s, %s, %s, %s, %s)
#     """, (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, round(lucro, 2), NOME_ROBO))
#     conn.commit()
#     conn.close()
#     print(f"📈 Resultado salvo: {tipo_entrada} → {tipo_saida} | Lucro: R$ {lucro:.2f} [ROBO: {NOME_ROBO}]")

# def salvar_saldo():
#     print("\n💰 Coletando saldo do MetaTrader 5...")
#     if not mt5.initialize():
#         print("❌ Erro ao iniciar MT5:", mt5.last_error())
#         return
#     info = mt5.account_info()
#     mt5.shutdown()
#     if info is None:
#         print("⚠️ Erro ao obter info da conta.")
#         return
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("INSERT INTO saldo (valor) VALUES (%s)", (info.balance,))
#     conn.commit()
#     conn.close()
#     print(f"💾 Saldo salvo: R$ {info.balance:.2f}")

# def salvar_posicao(ativo, tipo, preco):
#     conn = conectar()
#     cur = conn.cursor()
#     if tipo is None or preco is None:
#         cur.execute("DELETE FROM posicao_aberta WHERE ativo = %s", (ativo,))
#     else:
#         preco = float(preco)
#         cur.execute("""
#             INSERT INTO posicao_aberta (ativo, tipo, preco)
#             VALUES (%s, %s, %s)
#             ON CONFLICT (ativo) DO UPDATE SET tipo = EXCLUDED.tipo, preco = EXCLUDED.preco
#         """, (ativo, tipo, preco))
#     conn.commit()
#     conn.close()

# def obter_posicao(ativo):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT tipo, preco FROM posicao_aberta WHERE ativo = %s", (ativo,))
#     resultado = cur.fetchone()
#     conn.close()
#     if resultado:
#         return {"tipo": resultado[0], "preco": resultado[1]}
#     return None

# def obter_volume_aberto(ativo, tipo):
#     if not mt5.initialize():
#         return 0.0
#     posicoes = mt5.positions_get(symbol=ativo)
#     total = 0.0
#     for p in posicoes:
#         if tipo == "compra" and p.type == mt5.POSITION_TYPE_BUY:
#             total += p.volume
#         elif tipo == "venda" and p.type == mt5.POSITION_TYPE_SELL:
#             total += p.volume
#     mt5.shutdown()
#     return round(total, 2)

# def salvar_analise_ia(dados, ativo, sinal):
#     row = dados.iloc[-1]
#     mm_curta = float(dados["close"].rolling(window=5).mean().iloc[-1])
#     mm_longa = float(dados["close"].rolling(window=21).mean().iloc[-1])

#     conn = conectar()
#     cur = conn.cursor()

#     cur.execute("""
#         INSERT INTO analises_ia (timestamp, ativo, close, rsi_6, rsi_14, rsi_21,
#                                  mm_curta, mm_longa, volume, sinal)
#         VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
#     """, (
#         row["time"].to_pydatetime() if hasattr(row["time"], "to_pydatetime") else row["time"],
#         str(ativo),
#         float(row["close"]),
#         float(row.get("rsi_6", 0)),
#         float(row.get("rsi_14", 0)),
#         float(row.get("rsi_21", 0)),
#         mm_curta,
#         mm_longa,
#         int(row["volume"]),
#         str(sinal)
#     ))

#     conn.commit()
#     conn.close()
#     print(f"🧠 IA: Sinal {sinal.upper()} registrado na tabela analises_ia.")

# def executar_robo():
#     while True:
#         ativo_cfg = obter_ativo_configurado()
#         if not ativo_cfg:
#             print("⛔ Nenhum ativo configurado no banco.")
#             break

#         ativo = ativo_cfg["simbolo"]
#         valor_ponto = ativo_cfg["valor_ponto"]
#         limite_lucro = ativo_cfg["limite_lucro"]
#         limite_perda = ativo_cfg["limite_perda"]

#         conn = conectar()
#         try:
#             pacote_params = obter_parametros_ia_do_ativo(conn, ativo)
#             print("Pacote carregado para a IA: ", pacote_params)
#             features_cfg = pacote_params.get('features', {})
#             filters_cfg  = pacote_params.get('filters', {})
#             inference_cfg = pacote_params.get('inference', {})
#         except Exception as e:
#             print("❌ Erro ao buscar parâmetros IA:", str(e))
#             conn.close()
#             time.sleep(60)
#             continue
#         conn.close()

#         if not mt5.initialize():
#             print("🔄 Re-inicializando conexão com MT5...")
#             time.sleep(5)
#             continue

#         print(f"\n⏰ {datetime.now().strftime('%H:%M:%S')} - Analisando ativo {ativo}... [ROBO: {NOME_ROBO}]")

#         dados = coletar_candles_mt5(ativo, ultimos=50)
#         if dados is None or dados.empty:
#             print("❌ Não foi possível obter candle recente.")
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         dados.rename(columns={"tick_volume": "volume"}, inplace=True)
#         dados = calcular_features_dinamicas(dados, pacote_params)

#         # Filtros dinâmicos (horário, volume, pavio, tendência, etc)
#         dados_filtrado, motivo = aplicar_filtros_dinamicos(dados, filters_cfg)
#         if motivo is not None:
#             print(motivo)
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         # Última linha (candle mais recente)
#         row = dados_filtrado.iloc[-1]
#         # Use apenas as features realmente geradas
#         tick = {k: row[k] for k in row.index if k.startswith('rsi_') or k.startswith('macd') or k.startswith('sma_') or k.startswith('ema_') or k.startswith('ret_') or k.startswith('vol_')}

#         print("📄 Tick usado pela IA:", tick)

#         posicao = obter_posicao(ativo)
#         decisao = prever_sinal(
#             tick,
#             posicao_atual="compra" if posicao else None,
#             limiar=inference_cfg.get("threshold", 0.7),
#             verboso=True
#         )
#         print("📊 Sinal da IA:", decisao.upper())

#         salvar_analise_ia(dados, ativo, decisao)

#         preco = row["close"]

#         if posicao is None:
#             if decisao == "compra":
#                 if enviar_ordem_compra():
#                     salvar_ordem(ativo, "compra", preco)
#                     salvar_posicao(ativo, "compra", preco)
#         else:
#             preco_entrada = posicao["preco"]
#             volume = obter_volume_aberto(ativo, "compra")
#             lucro_por_ponto = preco - preco_entrada
#             lucro_total = lucro_por_ponto * valor_ponto * volume
#             print(f"📈 Lucro atual: R$ {lucro_total:.2f}")

#             if lucro_total >= limite_lucro or lucro_total <= limite_perda:
#                 if volume > 0:
#                     if enviar_ordem_venda(volume=volume):
#                         salvar_ordem(ativo, "venda", preco)
#                         salvar_resultado(ativo, "compra", preco_entrada, "venda", preco, valor_ponto)
#                         salvar_posicao(ativo, None, None)
#                 else:
#                     print("⚠️ Nenhuma posição de compra aberta para encerrar.")
#             else:
#                 print("⏸️ Mantendo posição aguardando lucro ou limite de perda.")

#         salvar_saldo()
#         mt5.shutdown()
#         time.sleep(60)

# if __name__ == "__main__":
#     print(f"🚀 Iniciando robô de trade IA com loop contínuo... [ROBO: {NOME_ROBO}]\n")
#     ativo_cfg = obter_ativo_configurado()
#     if ativo_cfg:
#         coletar_candles_mt5(ativo_cfg["simbolo"])
#         treinar_e_avaliar_modelos()
#         executar_robo()
#     else:
#         print("⚠️ Nenhum ativo configurado. Robô encerrado.")


# import sys
# import os
# import time
# from datetime import datetime, time as time_obj
# import MetaTrader5 as mt5
# import pandas as pd
# import json

# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

# from robot_trader.coletar_e_salvar_candles import coletar_candles_mt5
# from robot_trader.ia.treinar_modelo_ia import treinar_e_avaliar_modelos
# from robot_trader.ia.lightgbm_model import prever_sinal
# from robot_trader.mt5_interface import inicializar_mt5, enviar_ordem_compra, enviar_ordem_venda
# from web_interface.backend.database.db import conectar
# from robot_trader.ia.feature_engineering import calcular_features_dinamicas, aplicar_filtros_dinamicos

# def obter_ativo_configurado():
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT simbolo, valor_ponto, limite_lucro, limite_perda, parametros_ia_id
#         FROM ativos_configurados
#         LIMIT 1
#     """)
#     resultado = cur.fetchone()
#     conn.close()
#     if resultado:
#         return {
#             "simbolo": resultado[0],
#             "valor_ponto": resultado[1],
#             "limite_lucro": resultado[2],
#             "limite_perda": resultado[3],
#             "parametros_ia_id": resultado[4]
#         }
#     return None

# def obter_parametros_ia_do_ativo(conn, simbolo):
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT p.params
#         FROM ativos_configurados a
#         JOIN parametros_ia p ON a.parametros_ia_id = p.id
#         WHERE a.simbolo = %s
#         UNION ALL
#         SELECT params FROM parametros_ia WHERE is_default = TRUE
#         LIMIT 1
#     """, (simbolo,))
#     row = cur.fetchone()
#     if not row:
#         raise Exception(f"Nenhum pacote de parâmetros IA encontrado para o ativo {simbolo}")
#     params = row[0]
#     if isinstance(params, str):
#         try:
#             params = json.loads(params)
#         except Exception:
#             raise Exception(f"Erro ao carregar os params do JSON: {params}")
#     return params

# def salvar_ordem(ativo, tipo, preco):
#     preco = float(preco)
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("INSERT INTO ordens (ativo, tipo, preco) VALUES (%s, %s, %s)", (ativo, tipo, preco))
#     conn.commit()
#     conn.close()
#     print(f"💾 Ordem registrada: {tipo.upper()} {ativo} a R$ {preco:.2f}")

# def salvar_resultado(ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, valor_ponto):
#     preco_entrada = float(preco_entrada)
#     preco_saida = float(preco_saida)
#     lucro = (preco_saida - preco_entrada) * valor_ponto
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         INSERT INTO resultados (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, lucro)
#         VALUES (%s, %s, %s, %s, %s, %s)
#     """, (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, round(lucro, 2)))
#     conn.commit()
#     conn.close()
#     print(f"📈 Resultado salvo: {tipo_entrada} → {tipo_saida} | Lucro: R$ {lucro:.2f}")

# def salvar_saldo():
#     print("\n💰 Coletando saldo do MetaTrader 5...")
#     if not mt5.initialize():
#         print("❌ Erro ao iniciar MT5:", mt5.last_error())
#         return
#     info = mt5.account_info()
#     mt5.shutdown()
#     if info is None:
#         print("⚠️ Erro ao obter info da conta.")
#         return
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("INSERT INTO saldo (valor) VALUES (%s)", (info.balance,))
#     conn.commit()
#     conn.close()
#     print(f"💾 Saldo salvo: R$ {info.balance:.2f}")

# def salvar_posicao(ativo, tipo, preco):
#     conn = conectar()
#     cur = conn.cursor()
#     if tipo is None or preco is None:
#         cur.execute("DELETE FROM posicao_aberta WHERE ativo = %s", (ativo,))
#     else:
#         preco = float(preco)
#         cur.execute("""
#             INSERT INTO posicao_aberta (ativo, tipo, preco)
#             VALUES (%s, %s, %s)
#             ON CONFLICT (ativo) DO UPDATE SET tipo = EXCLUDED.tipo, preco = EXCLUDED.preco
#         """, (ativo, tipo, preco))
#     conn.commit()
#     conn.close()

# def obter_posicao(ativo):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT tipo, preco FROM posicao_aberta WHERE ativo = %s", (ativo,))
#     resultado = cur.fetchone()
#     conn.close()
#     if resultado:
#         return {"tipo": resultado[0], "preco": resultado[1]}
#     return None

# def obter_volume_aberto(ativo, tipo):
#     if not mt5.initialize():
#         return 0.0
#     posicoes = mt5.positions_get(symbol=ativo)
#     total = 0.0
#     for p in posicoes:
#         if tipo == "compra" and p.type == mt5.POSITION_TYPE_BUY:
#             total += p.volume
#         elif tipo == "venda" and p.type == mt5.POSITION_TYPE_SELL:
#             total += p.volume
#     mt5.shutdown()
#     return round(total, 2)

# def salvar_analise_ia(dados, ativo, sinal):
#     row = dados.iloc[-1]
#     mm_curta = float(dados["close"].rolling(window=5).mean().iloc[-1])
#     mm_longa = float(dados["close"].rolling(window=21).mean().iloc[-1])

#     conn = conectar()
#     cur = conn.cursor()

#     cur.execute("""
#         INSERT INTO analises_ia (timestamp, ativo, close, rsi_6, rsi_14, rsi_21,
#                                  mm_curta, mm_longa, volume, sinal)
#         VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
#     """, (
#         row["time"].to_pydatetime() if hasattr(row["time"], "to_pydatetime") else row["time"],
#         str(ativo),
#         float(row["close"]),
#         float(row.get("rsi_6", 0)),
#         float(row.get("rsi_14", 0)),
#         float(row.get("rsi_21", 0)),
#         mm_curta,
#         mm_longa,
#         int(row["volume"]),
#         str(sinal)
#     ))

#     conn.commit()
#     conn.close()
#     print(f"🧠 IA: Sinal {sinal.upper()} registrado na tabela analises_ia.")

# def executar_robo():
#     while True:
#         ativo_cfg = obter_ativo_configurado()
#         if not ativo_cfg:
#             print("⛔ Nenhum ativo configurado no banco.")
#             break

#         ativo = ativo_cfg["simbolo"]
#         valor_ponto = ativo_cfg["valor_ponto"]
#         limite_lucro = ativo_cfg["limite_lucro"]
#         limite_perda = ativo_cfg["limite_perda"]

#         conn = conectar()
#         try:
#             pacote_params = obter_parametros_ia_do_ativo(conn, ativo)
#             print("Pacote carregado para a IA: ", pacote_params)
#             features_cfg = pacote_params.get('features', {})
#             filters_cfg  = pacote_params.get('filters', {})
#             inference_cfg = pacote_params.get('inference', {})
#         except Exception as e:
#             print("❌ Erro ao buscar parâmetros IA:", str(e))
#             conn.close()
#             time.sleep(60)
#             continue
#         conn.close()

#         if not mt5.initialize():
#             print("🔄 Re-inicializando conexão com MT5...")
#             time.sleep(5)
#             continue

#         print(f"\n⏰ {datetime.now().strftime('%H:%M:%S')} - Analisando ativo {ativo}...")

#         dados = coletar_candles_mt5(ativo, ultimos=50)
#         if dados is None or dados.empty:
#             print("❌ Não foi possível obter candle recente.")
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         dados.rename(columns={"tick_volume": "volume"}, inplace=True)
#         dados = calcular_features_dinamicas(dados, pacote_params)

#         # Filtros dinâmicos (horário, volume, pavio, tendência, etc)
#         dados_filtrado, motivo = aplicar_filtros_dinamicos(dados, filters_cfg)
#         if motivo is not None:
#             print(motivo)
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         # Última linha (candle mais recente)
#         row = dados_filtrado.iloc[-1]
#         # Use apenas as features realmente geradas
#         tick = {k: row[k] for k in row.index if k.startswith('rsi_') or k.startswith('macd') or k.startswith('sma_') or k.startswith('ema_') or k.startswith('ret_') or k.startswith('vol_')}

#         print("📄 Tick usado pela IA:", tick)

#         posicao = obter_posicao(ativo)
#         decisao = prever_sinal(
#             tick,
#             posicao_atual="compra" if posicao else None,
#             limiar=inference_cfg.get("threshold", 0.7),
#             verboso=True
#         )
#         print("📊 Sinal da IA:", decisao.upper())

#         salvar_analise_ia(dados, ativo, decisao)

#         preco = row["close"]

#         if posicao is None:
#             if decisao == "compra":
#                 if enviar_ordem_compra():
#                     salvar_ordem(ativo, "compra", preco)
#                     salvar_posicao(ativo, "compra", preco)
#         else:
#             preco_entrada = posicao["preco"]
#             volume = obter_volume_aberto(ativo, "compra")
#             lucro_por_ponto = preco - preco_entrada
#             lucro_total = lucro_por_ponto * valor_ponto * volume
#             print(f"📈 Lucro atual: R$ {lucro_total:.2f}")

#             if lucro_total >= limite_lucro or lucro_total <= limite_perda:
#                 if volume > 0:
#                     if enviar_ordem_venda(volume=volume):
#                         salvar_ordem(ativo, "venda", preco)
#                         salvar_resultado(ativo, "compra", preco_entrada, "venda", preco, valor_ponto)
#                         salvar_posicao(ativo, None, None)
#                 else:
#                     print("⚠️ Nenhuma posição de compra aberta para encerrar.")
#             else:
#                 print("⏸️ Mantendo posição aguardando lucro ou limite de perda.")

#         salvar_saldo()
#         mt5.shutdown()
#         time.sleep(60)

# if __name__ == "__main__":
#     print("🚀 Iniciando robô de trade IA com loop contínuo...\n")
#     ativo_cfg = obter_ativo_configurado()
#     if ativo_cfg:
#         coletar_candles_mt5(ativo_cfg["simbolo"])
#         treinar_e_avaliar_modelos()
#         executar_robo()
#     else:
#         print("⚠️ Nenhum ativo configurado. Robô encerrado.")

