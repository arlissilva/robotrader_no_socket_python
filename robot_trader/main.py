import sys
import os
import time
from datetime import datetime, time as time_obj
import MetaTrader5 as mt5
import pandas as pd

# Caminho até o backend
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))


from robot_trader.coletar_e_salvar_candles import coletar_candles_mt5
#from robot_trader.coletar_candles_mt5 import coletar_candles_mt5
from robot_trader.ia.treinar_modelo_ia import treinar_e_avaliar_modelos, calcular_features
from robot_trader.ia.lightgbm_model import prever_sinal
from robot_trader.mt5_interface import inicializar_mt5, enviar_ordem_compra, enviar_ordem_venda
from web_interface.backend.database.db import conectar

def obter_ativo_configurado():
    conn = conectar()
    cur = conn.cursor()
    cur.execute("""
        SELECT simbolo, valor_ponto, limite_lucro, limite_perda
        FROM ativos_configurados
        LIMIT 1
    """)
    resultado = cur.fetchone()
    conn.close()
    if resultado:
        return {
            "simbolo": resultado[0],
            "valor_ponto": resultado[1],
            "limite_lucro": resultado[2],
            "limite_perda": resultado[3],
        }
    return None

def obter_parametros_ia():
    conn = conectar()
    cur = conn.cursor()
    cur.execute("SELECT rsi_6, rsi_14, rsi_21, limiar FROM parametros_ia LIMIT 1")
    resultado = cur.fetchone()
    conn.close()
    if resultado:
        return {
            "rsi_6": resultado[0],
            "rsi_14": resultado[1],
            "rsi_21": resultado[2],
            "limiar": float(resultado[3])
        }
    return {
        "rsi_6": 6,
        "rsi_14": 14,
        "rsi_21": 21,
        "limiar": 0.7
    }

def salvar_ordem(ativo, tipo, preco):
    preco = float(preco)
    conn = conectar()
    cur = conn.cursor()
    cur.execute("INSERT INTO ordens (ativo, tipo, preco) VALUES (%s, %s, %s)", (ativo, tipo, preco))
    conn.commit()
    conn.close()
    print(f"💾 Ordem registrada: {tipo.upper()} {ativo} a R$ {preco:.2f}")

def salvar_resultado(ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, valor_ponto):
    preco_entrada = float(preco_entrada)
    preco_saida = float(preco_saida)
    lucro = (preco_saida - preco_entrada) * valor_ponto
    conn = conectar()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO resultados (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, lucro)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (ativo, tipo_entrada, preco_entrada, tipo_saida, preco_saida, round(lucro, 2)))
    conn.commit()
    conn.close()
    print(f"📈 Resultado salvo: {tipo_entrada} → {tipo_saida} | Lucro: R$ {lucro:.2f}")

def salvar_saldo():
    print("\n💰 Coletando saldo do MetaTrader 5...")
    if not mt5.initialize():
        print("❌ Erro ao iniciar MT5:", mt5.last_error())
        return
    info = mt5.account_info()
    mt5.shutdown()
    if info is None:
        print("⚠️ Erro ao obter info da conta.")
        return
    conn = conectar()
    cur = conn.cursor()
    cur.execute("INSERT INTO saldo (valor) VALUES (%s)", (info.balance,))
    conn.commit()
    conn.close()
    print(f"💾 Saldo salvo: R$ {info.balance:.2f}")

def salvar_posicao(ativo, tipo, preco):
    conn = conectar()
    cur = conn.cursor()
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
    conn.close()

def obter_posicao(ativo):
    conn = conectar()
    cur = conn.cursor()
    cur.execute("SELECT tipo, preco FROM posicao_aberta WHERE ativo = %s", (ativo,))
    resultado = cur.fetchone()
    conn.close()
    if resultado:
        return {"tipo": resultado[0], "preco": resultado[1]}
    return None

def obter_volume_aberto(ativo, tipo):
    if not mt5.initialize():
        return 0.0
    posicoes = mt5.positions_get(symbol=ativo)
    total = 0.0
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

    cur.execute("""
        INSERT INTO analises_ia (timestamp, ativo, close, rsi_6, rsi_14, rsi_21,
                                 mm_curta, mm_longa, volume, sinal)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        row["time"].to_pydatetime() if hasattr(row["time"], "to_pydatetime") else row["time"],
        str(ativo),
        float(row["close"]),
        float(row["rsi_6"]),
        float(row["rsi_14"]),
        float(row["rsi_21"]),
        mm_curta,
        mm_longa,
        int(row["volume"]),
        str(sinal)
    ))

    conn.commit()
    conn.close()
    print(f"🧠 IA: Sinal {sinal.upper()} registrado na tabela analises_ia.")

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

        parametros = obter_parametros_ia()
        rsi_6 = parametros["rsi_6"]
        rsi_14 = parametros["rsi_14"]
        rsi_21 = parametros["rsi_21"]
        limiar = parametros["limiar"]

        if not mt5.initialize():
            print("🔄 Re-inicializando conexão com MT5...")
            time.sleep(5)
            continue

        print(f"\n⏰ {datetime.now().strftime('%H:%M:%S')} - Analisando ativo {ativo}...")

        dados = coletar_candles_mt5(ativo, ultimos=30)
        if dados is None or dados.empty:
            print("❌ Não foi possível obter candle recente.")
            mt5.shutdown()
            time.sleep(60)
            continue

        dados.rename(columns={"tick_volume": "volume"}, inplace=True)
        dados = calcular_features(dados)

        # Filtros
        agora = datetime.now().time()
        if agora < time_obj(10, 15) or agora > time_obj(16, 45):
            print("🕒 Fora do horário permitido. Ignorando candle.")
            mt5.shutdown()
            time.sleep(60)
            continue

        if dados.iloc[-1]["volume"] < 50:
            print("📉 Volume insuficiente. Ignorando candle.")
            mt5.shutdown()
            time.sleep(60)
            continue

        corpo = abs(dados.iloc[-1]["close"] - dados.iloc[-1]["open"])
        pavio_total = dados.iloc[-1]["high"] - dados.iloc[-1]["low"]

        if pavio_total == 0 or corpo / pavio_total < 0.2:
            pavio_sup = dados.iloc[-1]["high"] - max(dados.iloc[-1]["open"], dados.iloc[-1]["close"])
            pavio_inf = min(dados.iloc[-1]["open"], dados.iloc[-1]["close"]) - dados.iloc[-1]["low"]
            if pavio_sup > pavio_inf:
                tipo_pavio = f"superior ({pavio_sup:.2f})"
            elif pavio_inf > pavio_sup:
                tipo_pavio = f"inferior ({pavio_inf:.2f})"
            else:
                tipo_pavio = "equilibrado"
            print(f"🕯️ Pavio dominante: {tipo_pavio}. Ignorando candle.")
            mt5.shutdown()
            time.sleep(60)
            continue

        mm_curta = dados["close"].rolling(window=5).mean().iloc[-1]
        mm_longa = dados["close"].rolling(window=21).mean().iloc[-1]
        preco = dados.iloc[-1]["close"]

        if not (preco > mm_curta > mm_longa):
            print("📉 Sem tendência de alta. Ignorando entrada.")
            mt5.shutdown()
            time.sleep(60)
            continue

        tick = dados.iloc[-1][["rsi_6", "rsi_14", "rsi_21"]].to_dict()
        print("📄 Tick usado pela IA:", tick)

        posicao = obter_posicao(ativo)
        decisao = prever_sinal(tick, posicao_atual="compra" if posicao else None, limiar=limiar, verboso=True)
        print("📊 Sinal da IA:", decisao.upper())

        salvar_analise_ia(dados, ativo, decisao)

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
    print("🚀 Iniciando robô de trade IA com loop contínuo...\n")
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

# # Caminho até o backend
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

# from robot_trader.coletar_e_salvar_candles import coletar_candles_mt5
# from robot_trader.ia.treinar_modelo_ia import treinar_e_avaliar_modelos, calcular_features
# from robot_trader.ia.lightgbm_model import prever_sinal
# from robot_trader.mt5_interface import inicializar_mt5, enviar_ordem_compra, enviar_ordem_venda
# from web_interface.backend.database.db import conectar

# # Limites alinhados com o backtest
# LIMIAR_LUCRO = 30.0
# LIMITE_PERDA = -200.0

# def obter_ativo_configurado():
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT simbolo, valor_ponto FROM ativos_configurados LIMIT 1")
#     resultado = cur.fetchone()
#     conn.close()
#     if resultado:
#         return {"simbolo": resultado[0], "valor_ponto": resultado[1]}
#     return None

# def obter_parametros_ia():
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT rsi_6, rsi_14, rsi_21, limiar FROM parametros_ia LIMIT 1")
#     resultado = cur.fetchone()
#     conn.close()
#     if resultado:
#         return {
#             "rsi_6": resultado[0],
#             "rsi_14": resultado[1],
#             "rsi_21": resultado[2],
#             "limiar": float(resultado[3])
#         }
#     return {
#         "rsi_6": 6,
#         "rsi_14": 14,
#         "rsi_21": 21,
#         "limiar": 0.7
#     }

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
#         float(row["rsi_6"]),
#         float(row["rsi_14"]),
#         float(row["rsi_21"]),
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

#         parametros = obter_parametros_ia()
#         rsi_6 = parametros["rsi_6"]
#         rsi_14 = parametros["rsi_14"]
#         rsi_21 = parametros["rsi_21"]
#         limiar = parametros["limiar"]

#         if not mt5.initialize():
#             print("🔄 Re-inicializando conexão com MT5...")
#             time.sleep(5)
#             continue

#         print(f"\n⏰ {datetime.now().strftime('%H:%M:%S')} - Analisando ativo {ativo}...")

#         dados = coletar_candles_mt5(ativo, ultimos=30)
#         if dados is None or dados.empty:
#             print("❌ Não foi possível obter candle recente.")
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         dados.rename(columns={"tick_volume": "volume"}, inplace=True)
#         dados = calcular_features(dados)

#         # 📌 Filtros do backtest replicados:
#         agora = datetime.now().time()
#         if agora < time_obj(10, 15) or agora > time_obj(16, 45):
#             print("🕒 Fora do horário permitido. Ignorando candle.")
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         if dados.iloc[-1]["volume"] < 50:
#             print("📉 Volume insuficiente. Ignorando candle.")
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         corpo = abs(dados.iloc[-1]["close"] - dados.iloc[-1]["open"])
#         pavio_total = dados.iloc[-1]["high"] - dados.iloc[-1]["low"]

#         if pavio_total == 0 or corpo / pavio_total < 0.2:
#             pavio_sup = dados.iloc[-1]["high"] - max(dados.iloc[-1]["open"], dados.iloc[-1]["close"])
#             pavio_inf = min(dados.iloc[-1]["open"], dados.iloc[-1]["close"]) - dados.iloc[-1]["low"]
            
#             if pavio_sup > pavio_inf:
#                 tipo_pavio = f"superior ({pavio_sup:.2f})"
#             elif pavio_inf > pavio_sup:
#                 tipo_pavio = f"inferior ({pavio_inf:.2f})"
#             else:
#                 tipo_pavio = "equilibrado"

#             print(f"🕯️ Pavio dominante: {tipo_pavio}. Ignorando candle.")
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         mm_curta = dados["close"].rolling(window=5).mean().iloc[-1]
#         mm_longa = dados["close"].rolling(window=21).mean().iloc[-1]
#         preco = dados.iloc[-1]["close"]

#         if not (preco > mm_curta > mm_longa):
#             print("📉 Sem tendência de alta. Ignorando entrada.")
#             mt5.shutdown()
#             time.sleep(60)
#             continue

#         tick = dados.iloc[-1][["rsi_6", "rsi_14", "rsi_21"]].to_dict()
#         print("📄 Tick usado pela IA:", tick)

#         posicao = obter_posicao(ativo)
#         decisao = prever_sinal(tick, posicao_atual="compra" if posicao else None, limiar=limiar, verboso=True)
#         print("📊 Sinal da IA:", decisao.upper())

#         salvar_analise_ia(dados, ativo, decisao)

#         if posicao is None:
#             if decisao == "compra":
#                 if enviar_ordem_compra():
#                     salvar_ordem(ativo, "compra", preco)
#                     salvar_posicao(ativo, "compra", preco)
#         else:
#             preco_entrada = posicao["preco"]
#             volume = obter_volume_aberto(ativo, "compra")
#             lucro_por_ponto = (preco - preco_entrada)
#             lucro_total = lucro_por_ponto * valor_ponto * volume
#             print(f"📈 Lucro atual: R$ {lucro_total:.2f}")

#             if lucro_total >= LIMIAR_LUCRO or lucro_total <= LIMITE_PERDA:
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

