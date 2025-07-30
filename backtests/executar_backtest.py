import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from datetime import datetime, time
import sys
import os
from collections import Counter

# Acesso ao modelo da IA
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from robot_trader.ia.lightgbm_model import prever_sinal
from web_interface.backend.database.db import conectar

ATIVO = "WINQ25"
STOP_LOSS = 100    # R$ máximo de perda
TAKE_PROFIT = 300    # R$ mínimo de ganho

def carregar_candles_do_banco(ativo):
    conn = conectar()
    query = """
        SELECT time, open, high, low, close, tick_volume
        FROM candles
        WHERE ativo = %s AND time >= NOW() - INTERVAL '60 days'
        ORDER BY time
    """
    df = pd.read_sql(query, conn, params=(ativo,))
    conn.close()
    return df

def executar_backtest(limiar=0.6, tendencia=True, horario=True, volume=True, pavio=True, verboso=False, modelo=None):
    candles = carregar_candles_do_banco(ATIVO)

    if candles.empty:
        print("❌ Nenhum dado de candle encontrado.")
        return 0, 0, 0, {}

    # === 📊 Features Técnicas ===
    candles["mm_curta"] = candles["close"].rolling(window=5).mean()
    candles["mm_longa"] = candles["close"].rolling(window=21).mean()

    # RSI (Triple RSI)
    delta = candles["close"].diff()
    ganhos = np.where(delta > 0, delta, 0)
    perdas = np.where(delta < 0, -delta, 0)

    candles["rsi_6"] = 100 - (100 / (1 + pd.Series(ganhos).rolling(window=6).mean() / pd.Series(perdas).rolling(window=6).mean()))
    candles["rsi_14"] = 100 - (100 / (1 + pd.Series(ganhos).rolling(window=14).mean() / pd.Series(perdas).rolling(window=14).mean()))
    candles["rsi_21"] = 100 - (100 / (1 + pd.Series(ganhos).rolling(window=21).mean() / pd.Series(perdas).rolling(window=21).mean()))

    posicao = None
    preco_entrada = None
    resultados = []
    sinais = Counter()

    for _, row in candles.iterrows():
        horario_atual = row["time"].time()

        if horario and (horario_atual < time(10, 15) or horario_atual > time(16, 45)):
            continue

        if pd.isna(row[["mm_curta", "mm_longa", "rsi_6", "rsi_14", "rsi_21"]]).any():
            continue

        if volume and row["tick_volume"] < 50:
            continue

        corpo = abs(row["close"] - row["open"])
        pavio_total = row["high"] - row["low"]
        if pavio and (pavio_total == 0 or corpo / pavio_total < 0.2):
            continue

        tick = {
            "rsi_6": row["rsi_6"],
            "rsi_14": row["rsi_14"],
            "rsi_21": row["rsi_21"],
        }

        preco = row["close"]
        mm_curta = row["mm_curta"]
        mm_longa = row["mm_longa"]

        if posicao == "compra":
            lucro = preco - preco_entrada
            if lucro <= -STOP_LOSS or lucro >= TAKE_PROFIT:
                resultados.append((row["time"], preco_entrada, "stop/take", preco, lucro))
                posicao = None
                preco_entrada = None
            continue

        sinal = prever_sinal(tick, posicao_atual=posicao, limiar=limiar, verboso=verboso)
        sinais[sinal] += 1

        if sinal != "compra":
            continue

        if tendencia and not (preco > mm_curta > mm_longa):
            continue

        posicao = "compra"
        preco_entrada = preco

    # === 🧾 Relatório final ===
    print("\n📊 RESULTADOS DO BACKTEST:")
    total = 0
    ganhos = []
    perdas = []

    for r in resultados:
        _, preco_entrada, saida, preco_saida, lucro = r
        total += lucro
        if lucro >= 0:
            ganhos.append(lucro)
        else:
            perdas.append(lucro)
        print(f"{saida.upper()} | Entrada: {preco_entrada:.2f} | Saída: {preco_saida:.2f} | Lucro: R$ {lucro:.2f}")

    print(f"\n💰 Lucro Total: R$ {total:.2f}")
    print(f"✅ Operações lucrativas: {len(ganhos)} | ❌ Operações negativas: {len(perdas)}")
    print(f"📈 Média lucro: R$ {sum(ganhos)/len(ganhos):.2f}" if ganhos else "📈 Média lucro: N/A")
    print(f"📉 Média prejuízo: R$ {sum(perdas)/len(perdas):.2f}" if perdas else "📉 Média prejuízo: N/A")
    print(f"🎯 Taxa de acerto: {(len(ganhos) / len(resultados) * 100):.2f}%" if resultados else "🎯 Sem operações.")

    print("\n🔢 Distribuição de sinais da IA:")
    for k, v in sinais.items():
        print(f" - {k}: {v}")

    # 📆 Agrupar por dia
    lucro_por_dia = {}
    for r in resultados:
        data = r[0].date() if isinstance(r[0], datetime) else datetime.now().date()
        lucro_por_dia.setdefault(data, 0)
        lucro_por_dia[data] += r[4]

    taxa_acerto = (len(ganhos) / len(resultados) * 100) if resultados else 0
    return total, taxa_acerto, total, lucro_por_dia

if __name__ == "__main__":
    executar_backtest()



# import pandas as pd
# import numpy as np
# from sqlalchemy import create_engine
# from datetime import datetime, time
# import sys
# import os
# from collections import Counter

# # Acesso ao modelo da IA
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
# from robot_trader.ia.lightgbm_model import prever_sinal
# from web_interface.backend.database.db import conectar

# ATIVO = "WINQ25"
# STOP_LOSS = 200     # R$ máximo de perda
# TAKE_PROFIT = 30   # R$ mínimo de ganho

# def carregar_candles_do_banco(ativo):
#     conn = conectar()
#     query = """
#         SELECT time, open, high, low, close, tick_volume
#         FROM candles
#         WHERE ativo = %s AND time >= NOW() - INTERVAL '60 days'
#         ORDER BY time
#     """
#     df = pd.read_sql(query, conn, params=(ativo,))
#     conn.close()
#     return df

# def executar_backtest(limiar=0.6, tendencia=True, horario=True, volume=True, pavio=True, verboso=False):
#     candles = carregar_candles_do_banco(ATIVO)

#     if candles.empty:
#         print("❌ Nenhum dado de candle encontrado.")
#         return 0, 0, 0

#     # === 📊 Features Técnicas ===
#     candles["mm_curta"] = candles["close"].rolling(window=5).mean()
#     candles["mm_longa"] = candles["close"].rolling(window=21).mean()

#     # Comentadas temporariamente
#     # candles["retorno"] = candles["close"].pct_change()
#     # candles["volatilidade"] = candles["close"].rolling(window=10).std()
#     # candles["dist_media_21"] = (candles["close"] - candles["close"].rolling(window=21).mean()) / candles["close"]

#     # RSI (Triple RSI)
#     delta = candles["close"].diff()
#     ganhos = np.where(delta > 0, delta, 0)
#     perdas = np.where(delta < 0, -delta, 0)

#     candles["rsi_6"] = 100 - (100 / (1 + pd.Series(ganhos).rolling(window=6).mean() / pd.Series(perdas).rolling(window=6).mean()))
#     candles["rsi_14"] = 100 - (100 / (1 + pd.Series(ganhos).rolling(window=14).mean() / pd.Series(perdas).rolling(window=14).mean()))
#     candles["rsi_21"] = 100 - (100 / (1 + pd.Series(ganhos).rolling(window=21).mean() / pd.Series(perdas).rolling(window=21).mean()))

#     # MACD (comentado)
#     # ema12 = candles["close"].ewm(span=12, adjust=False).mean()
#     # ema26 = candles["close"].ewm(span=26, adjust=False).mean()
#     # candles["macd"] = ema12 - ema26
#     # candles["macd_sinal"] = candles["macd"].ewm(span=9, adjust=False).mean()

#     posicao = None
#     preco_entrada = None
#     resultados = []
#     sinais = Counter()

#     for _, row in candles.iterrows():
#         horario_atual = row["time"].time()

#         if horario and (horario_atual < time(10, 15) or horario_atual > time(16, 45)):
#             continue

#         if pd.isna(row[["mm_curta", "mm_longa", "rsi_6", "rsi_14", "rsi_21"]]).any():
#             continue

#         if volume and row["tick_volume"] < 50:
#             continue

#         corpo = abs(row["close"] - row["open"])
#         pavio_total = row["high"] - row["low"]
#         if pavio and (pavio_total == 0 or corpo / pavio_total < 0.2):
#             continue

#         tick = {
#             # "open": row["open"],
#             # "high": row["high"],
#             # "low": row["low"],
#             # "close": row["close"],
#             # "volume": row["tick_volume"],
#             # "retorno": row.get("retorno"),
#             # "volatilidade": row.get("volatilidade"),
#             # "dist_media_21": row.get("dist_media_21"),
#             "rsi_6": row["rsi_6"],
#             "rsi_14": row["rsi_14"],
#             "rsi_21": row["rsi_21"],
#             # "macd": row.get("macd"),
#             # "macd_sinal": row.get("macd_sinal"),
#         }

#         preco = row["close"]
#         mm_curta = row["mm_curta"]
#         mm_longa = row["mm_longa"]

#         # 🟠 Se já estiver comprado, verifica stop ou take
#         if posicao == "compra":
#             lucro = preco - preco_entrada
#             if lucro <= -STOP_LOSS or lucro >= TAKE_PROFIT:
#                 resultados.append(("compra", preco_entrada, "stop/take", preco, lucro))
#                 posicao = None
#                 preco_entrada = None
#             continue

#         # 🔎 Geração de sinal (somente se não estiver em posição)
#         sinal = prever_sinal(tick, posicao_atual=posicao, limiar=limiar, verboso=verboso)
#         sinais[sinal] += 1

#         if sinal != "compra":
#             continue

#         if tendencia and not (preco > mm_curta > mm_longa):
#             continue

#         # 🟢 Entrada comprada
#         posicao = "compra"
#         preco_entrada = preco

#     # === 🧾 Relatório final ===
#     print("\n📊 RESULTADOS DO BACKTEST:")
#     total = 0
#     ganhos = []
#     perdas = []

#     for r in resultados:
#         entrada, preco_entrada, saida, preco_saida, lucro = r
#         total += lucro
#         if lucro >= 0:
#             ganhos.append(lucro)
#         else:
#             perdas.append(lucro)
#         print(f"{entrada.upper()} → {saida.upper()} | Entrada: {preco_entrada:.2f} | Saída: {preco_saida:.2f} | Lucro: R$ {lucro:.2f}")

#     print(f"\n💰 Lucro Total: R$ {total:.2f}")
#     print(f"✅ Operações lucrativas: {len(ganhos)} | ❌ Operações negativas: {len(perdas)}")
#     print(f"📈 Média lucro: R$ {sum(ganhos)/len(ganhos):.2f}" if ganhos else "📈 Média lucro: N/A")
#     print(f"📉 Média prejuízo: R$ {sum(perdas)/len(perdas):.2f}" if perdas else "📉 Média prejuízo: N/A")
#     print(f"🎯 Taxa de acerto: {(len(ganhos) / len(resultados) * 100):.2f}%" if resultados else "🎯 Sem operações.")

#     print("\n🔢 Distribuição de sinais da IA:")
#     for k, v in sinais.items():
#         print(f" - {k}: {v}")

#     return total, (len(ganhos) / len(resultados) * 100 if resultados else 0), total

# if __name__ == "__main__":
#     executar_backtest()


# import pandas as pd
# import numpy as np
# from sqlalchemy import create_engine
# from datetime import datetime, time
# import sys
# import os
# from collections import Counter

# # Acesso ao modelo da IA
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
# from robot_trader.ia.lightgbm_model import prever_sinal
# from web_interface.backend.database.db import conectar

# ATIVO = "WINQ25"
# STOP_LOSS = 200     # R$ máximo de perda
# TAKE_PROFIT = 250   # R$ mínimo de ganho

# def carregar_candles_do_banco(ativo):
#     conn = conectar()
#     query = """
#         SELECT time, open, high, low, close, tick_volume
#         FROM candles
#         WHERE ativo = %s AND time >= NOW() - INTERVAL '60 days'
#         ORDER BY time
#     """
#     df = pd.read_sql(query, conn, params=(ativo,))
#     conn.close()
#     return df

# def executar_backtest(limiar=0.6, tendencia=True, horario=True, volume=True, pavio=True, verboso=False):
#     candles = carregar_candles_do_banco(ATIVO)

#     if candles.empty:
#         print("❌ Nenhum dado de candle encontrado.")
#         return 0, 0, 0

#     # === 📊 Features Técnicas ===
#     candles["mm_curta"] = candles["close"].rolling(window=5).mean()
#     candles["mm_longa"] = candles["close"].rolling(window=21).mean()
#     candles["retorno"] = candles["close"].pct_change()
#     candles["volatilidade"] = candles["close"].rolling(window=10).std()
#     candles["dist_media_21"] = (candles["close"] - candles["close"].rolling(window=21).mean()) / candles["close"]

#     delta = candles["close"].diff()
#     ganhos = np.where(delta > 0, delta, 0)
#     perdas = np.where(delta < 0, -delta, 0)
#     avg_gain = pd.Series(ganhos).rolling(window=14).mean()
#     avg_loss = pd.Series(perdas).rolling(window=14).mean()
#     rs = avg_gain / avg_loss
#     candles["rsi"] = 100 - (100 / (1 + rs))

#     ema12 = candles["close"].ewm(span=12, adjust=False).mean()
#     ema26 = candles["close"].ewm(span=26, adjust=False).mean()
#     candles["macd"] = ema12 - ema26
#     candles["macd_sinal"] = candles["macd"].ewm(span=9, adjust=False).mean()

#     posicao = None
#     preco_entrada = None
#     resultados = []
#     sinais = Counter()

#     for _, row in candles.iterrows():
#         horario_atual = row["time"].time()

#         if horario and (horario_atual < time(10, 15) or horario_atual > time(16, 45)):
#             continue

#         if pd.isna(row[["mm_curta", "mm_longa", "rsi", "macd"]]).any():
#             continue

#         if volume and row["tick_volume"] < 50:
#             continue

#         corpo = abs(row["close"] - row["open"])
#         pavio_total = row["high"] - row["low"]
#         if pavio and (pavio_total == 0 or corpo / pavio_total < 0.2):
#             continue

#         tick = {
#             "open": row["open"],
#             "high": row["high"],
#             "low": row["low"],
#             "close": row["close"],
#             "volume": row["tick_volume"],
#             "retorno": row["retorno"],
#             "volatilidade": row["volatilidade"],
#             "dist_media_21": row["dist_media_21"],
#             "rsi": row["rsi"],
#             "macd": row["macd"],
#             "macd_sinal": row["macd_sinal"],
#         }

#         preco = row["close"]
#         mm_curta = row["mm_curta"]
#         mm_longa = row["mm_longa"]

#         # 🟠 Se já estiver comprado, verifica stop ou take
#         if posicao == "compra":
#             lucro = preco - preco_entrada
#             if lucro <= -STOP_LOSS or lucro >= TAKE_PROFIT:
#                 resultados.append(("compra", preco_entrada, "stop/take", preco, lucro))
#                 posicao = None
#                 preco_entrada = None
#             continue  # Ignora qualquer novo sinal enquanto em posição

#         # 🔎 Geração de sinal (somente se não estiver em posição)
#         sinal = prever_sinal(tick, posicao_atual=posicao, limiar=limiar, verboso=verboso)
#         sinais[sinal] += 1

#         if sinal != "compra":
#             continue  # ignora qualquer outro sinal

#         if tendencia and not (preco > mm_curta > mm_longa):
#             continue  # ignora se não está em tendência de alta

#         # 🟢 Entrada comprada
#         posicao = "compra"
#         preco_entrada = preco

#     # === 🧾 Relatório final ===
#     print("\n📊 RESULTADOS DO BACKTEST:")
#     total = 0
#     ganhos = []
#     perdas = []

#     for r in resultados:
#         entrada, preco_entrada, saida, preco_saida, lucro = r
#         total += lucro
#         if lucro >= 0:
#             ganhos.append(lucro)
#         else:
#             perdas.append(lucro)
#         print(f"{entrada.upper()} → {saida.upper()} | Entrada: {preco_entrada:.2f} | Saída: {preco_saida:.2f} | Lucro: R$ {lucro:.2f}")

#     print(f"\n💰 Lucro Total: R$ {total:.2f}")
#     print(f"✅ Operações lucrativas: {len(ganhos)} | ❌ Operações negativas: {len(perdas)}")
#     print(f"📈 Média lucro: R$ {sum(ganhos)/len(ganhos):.2f}" if ganhos else "📈 Média lucro: N/A")
#     print(f"📉 Média prejuízo: R$ {sum(perdas)/len(perdas):.2f}" if perdas else "📉 Média prejuízo: N/A")
#     print(f"🎯 Taxa de acerto: {(len(ganhos) / len(resultados) * 100):.2f}%" if resultados else "🎯 Sem operações.")

#     print("\n🔢 Distribuição de sinais da IA:")
#     for k, v in sinais.items():
#         print(f" - {k}: {v}")

#     return total, (len(ganhos) / len(resultados) * 100 if resultados else 0), total

# if __name__ == "__main__":
#     executar_backtest()

