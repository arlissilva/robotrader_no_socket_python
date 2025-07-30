import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import os
import sys

# Importa conexão do backend
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))
from database.db import conectar

def coletar_candles_mt5(ativo, ultimos=None):
    print("📡 Inicializando conexão com MetaTrader 5...")
    if not mt5.initialize():
        print("❌ Erro ao iniciar o MetaTrader 5:", mt5.last_error())
        return None

    if ultimos is not None:
        print(f"⏳ Coletando os últimos {ultimos} candles do ativo {ativo}...")
        dados = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M1, 0, ultimos)
    else:
        fim = datetime.now()
        inicio = fim - timedelta(days=60)
        print(f"⏳ Coletando dados do ativo {ativo} de {inicio.strftime('%Y-%m-%d')} até {fim.strftime('%Y-%m-%d')}...")
        dados = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)

    if dados is None or len(dados) == 0:
        print("⚠️ Nenhum dado retornado do MetaTrader 5.")
        mt5.shutdown()
        return None

    df = pd.DataFrame(dados)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    print(f"✅ {len(df)} candles coletados.")
    print("🕒 Primeiro candle:", df.iloc[0]["time"])
    print("🕒 Último candle:", df.iloc[-1]["time"])

    try:
        conn = conectar()
        cur = conn.cursor()
        inseridos = 0

        for _, row in df.iterrows():
            cur.execute("""
                INSERT INTO candles (ativo, time, open, high, low, close, tick_volume)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """, (
                ativo,
                row["time"],
                row["open"],
                row["high"],
                row["low"],
                row["close"],
                row["tick_volume"]
            ))
            inseridos += 1

        conn.commit()
        conn.close()
        print(f"💾 {inseridos} candles salvos no banco com sucesso.")
    except Exception as e:
        print("❌ Erro ao salvar no banco de dados:", e)
    finally:
        mt5.shutdown()
        print("📴 Conexão com MT5 encerrada.")

    return df




# import MetaTrader5 as mt5
# import pandas as pd
# from datetime import datetime, timedelta
# import os
# import sys

# # Importa conexão do backend
# sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))
# from database.db import conectar

# def coletar_candles_mt5(ativo):
#     print("📡 Inicializando conexão com MetaTrader 5...")
#     if not mt5.initialize():
#         print("❌ Erro ao iniciar o MetaTrader 5:", mt5.last_error())
#         return

#     fim = datetime.now()
#     inicio = fim - timedelta(days=60)  # ⏱️ Agora busca últimos 60 dias

#     print(f"⏳ Coletando dados do ativo {ativo} de {inicio.strftime('%Y-%m-%d')} até {fim.strftime('%Y-%m-%d')}...")
#     dados = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)

#     if dados is None or len(dados) == 0:
#         print("⚠️ Nenhum dado retornado do MetaTrader 5.")
#         mt5.shutdown()
#         return

#     df = pd.DataFrame(dados)
#     df["time"] = pd.to_datetime(df["time"], unit="s")
#     print(f"✅ {len(df)} candles coletados.")
#     print("🕒 Primeiro candle:", df.iloc[0]["time"])
#     print("🕒 Último candle:", df.iloc[-1]["time"])

#     try:
#         conn = conectar()
#         cur = conn.cursor()
#         inseridos = 0

#         for _, row in df.iterrows():
#             cur.execute("""
#                 INSERT INTO candles (ativo, time, open, high, low, close, tick_volume)
#                 VALUES (%s, %s, %s, %s, %s, %s, %s)
#                 ON CONFLICT DO NOTHING
#             """, (
#                 ativo,
#                 row["time"],
#                 row["open"],
#                 row["high"],
#                 row["low"],
#                 row["close"],
#                 row["tick_volume"]
#             ))
#             inseridos += 1

#         conn.commit()
#         conn.close()
#         print(f"💾 {inseridos} candles salvos no banco com sucesso.")
#     except Exception as e:
#         print("❌ Erro ao salvar no banco de dados:", e)
#     finally:
#         mt5.shutdown()
#         print("📴 Conexão com MT5 encerrada.")
