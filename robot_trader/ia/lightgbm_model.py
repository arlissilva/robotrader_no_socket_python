import os
import sys
import joblib
import pandas as pd
import lightgbm as lgb
import xgboost as xgb
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from web_interface.backend.database.db import conectar

# Caminho dos modelos treinados
DIR_MODELOS = os.path.dirname(__file__)
CAMINHO_LGB = os.path.join(DIR_MODELOS, "modelo_lightgbm.pkl")
CAMINHO_XGB = os.path.join(DIR_MODELOS, "modelo_xgboost.pkl")

# Carrega os modelos
modelo_lgb = joblib.load(CAMINHO_LGB)
modelo_xgb = joblib.load(CAMINHO_XGB)

def obter_parametros_rsi():
    """Busca os parâmetros do Triple RSI da tabela com colunas fixas"""
    conn = conectar()
    cur = conn.cursor()
    cur.execute("""
        SELECT rsi_6, rsi_14, rsi_21 FROM parametros_ia LIMIT 1
    """)
    resultado = cur.fetchone()
    conn.close()

    if resultado:
        return [int(resultado[0]), int(resultado[1]), int(resultado[2])]
    else:
        return [6, 14, 21]  # fallback padrão

def obter_limiar_ia():
    """Busca o limiar de decisão da IA"""
    conn = conectar()
    cur = conn.cursor()
    cur.execute("SELECT limiar FROM parametros_ia LIMIT 1")
    resultado = cur.fetchone()
    conn.close()
    if resultado:
        return float(resultado[0])
    return 0.6  # fallback

def prever_sinal(tick, posicao_atual=None, limiar=None, verboso=False):
    rsi_periodos = obter_parametros_rsi()
    colunas_features = [f"rsi_{p}" for p in rsi_periodos]

    if limiar is None:
        limiar = obter_limiar_ia()

    df = pd.DataFrame([tick])
    try:
        X = df[colunas_features]
    except KeyError:
        if verboso:
            print(f"❌ Tick não contém colunas esperadas: {colunas_features}")
        return "manter"

    if X.isnull().any().any():
        if verboso:
            print("⚠️ Dados com NaN detectado. Ignorando tick.")
        return "manter"

    if X.shape[1] != len(colunas_features):
        if verboso:
            print(f"❌ Quantidade de features inválida: {X.shape[1]}")
        return "manter"

    # 🎯 Ensemble das probabilidades para classe 1 (compra)
    prob_lgb = modelo_lgb.predict_proba(X)[0][1]
    prob_xgb = modelo_xgb.predict_proba(X)[0][1]
    prob_media = (prob_lgb + prob_xgb) / 2

    if verboso:
        print(f"🔍 Probabilidade média de COMPRA: {prob_media:.2f}")

    if posicao_atual is None and prob_media >= limiar:
        return "compra"

    return "manter"


# import os
# import joblib
# import pandas as pd
# import lightgbm as lgb
# import xgboost as xgb

# from database.db import conectar

# # Caminho dos modelos treinados
# DIR_MODELOS = os.path.dirname(__file__)
# CAMINHO_LGB = os.path.join(DIR_MODELOS, "modelo_lightgbm.pkl")
# CAMINHO_XGB = os.path.join(DIR_MODELOS, "modelo_xgboost.pkl")

# # Carrega os modelos
# modelo_lgb = joblib.load(CAMINHO_LGB)
# modelo_xgb = joblib.load(CAMINHO_XGB)

# def obter_parametros_rsi():
#     """Busca os parâmetros do Triple RSI do banco de dados"""
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT nome, valor FROM parametros_ia
#         WHERE nome IN ('rsi_1', 'rsi_2', 'rsi_3')
#         ORDER BY nome
#     """)
#     resultados = cur.fetchall()
#     conn.close()

#     if len(resultados) != 3:
#         return [6, 14, 21]  # fallback

#     # Garante a ordem correta rsi_1, rsi_2, rsi_3
#     rsi_dict = {nome: int(valor) for nome, valor in resultados}
#     return [rsi_dict.get("rsi_1", 6), rsi_dict.get("rsi_2", 14), rsi_dict.get("rsi_3", 21)]

# def obter_limiar_ia():
#     """Busca o limiar de decisão da IA"""
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT valor FROM parametros_ia WHERE nome = 'limiar'")
#     resultado = cur.fetchone()
#     conn.close()
#     if resultado:
#         return float(resultado[0])
#     return 0.6  # fallback

# def prever_sinal(tick, posicao_atual=None, limiar=None, verboso=False):
#     rsi_periodos = obter_parametros_rsi()
#     colunas_features = [f"rsi_{p}" for p in rsi_periodos]

#     if limiar is None:
#         limiar = obter_limiar_ia()

#     df = pd.DataFrame([tick])
#     try:
#         X = df[colunas_features]
#     except KeyError:
#         if verboso:
#             print(f"❌ Tick não contém colunas esperadas: {colunas_features}")
#         return "manter"

#     if X.isnull().any().any():
#         if verboso:
#             print("⚠️ Dados com NaN detectado. Ignorando tick.")
#         return "manter"

#     if X.shape[1] != len(colunas_features):
#         if verboso:
#             print(f"❌ Quantidade de features inválida: {X.shape[1]}")
#         return "manter"

#     # 🎯 Ensemble das probabilidades para classe 1 (compra)
#     prob_lgb = modelo_lgb.predict_proba(X)[0][1]
#     prob_xgb = modelo_xgb.predict_proba(X)[0][1]
#     prob_media = (prob_lgb + prob_xgb) / 2

#     if verboso:
#         print(f"🔍 Probabilidade média de COMPRA: {prob_media:.2f}")

#     if posicao_atual is None and prob_media >= limiar:
#         return "compra"

#     return "manter"


# import os
# import joblib
# import pandas as pd
# import lightgbm as lgb
# import xgboost as xgb

# from database.db import conectar

# # Caminho dos modelos treinados
# DIR_MODELOS = os.path.dirname(__file__)
# CAMINHO_LGB = os.path.join(DIR_MODELOS, "modelo_lightgbm.pkl")
# CAMINHO_XGB = os.path.join(DIR_MODELOS, "modelo_xgboost.pkl")

# # Carrega os modelos
# modelo_lgb = joblib.load(CAMINHO_LGB)
# modelo_xgb = joblib.load(CAMINHO_XGB)

# def obter_parametros_rsi():
#     """Busca os parâmetros do Triple RSI do banco de dados"""
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT valor FROM parametros_ia
#         WHERE nome IN ('rsi_1', 'rsi_2', 'rsi_3')
#         ORDER BY nome
#     """)
#     resultados = cur.fetchall()
#     conn.close()
#     if len(resultados) != 3:
#         return [6, 14, 21]  # fallback
#     return [int(row[0]) for row in resultados]

# def obter_limiar_ia():
#     """Busca o limiar de decisão da IA"""
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT valor FROM parametros WHERE nome = 'limiar'")
#     resultado = cur.fetchone()
#     conn.close()
#     if resultado:
#         return float(resultado[0])
#     return 0.6  # fallback

# def prever_sinal(tick, posicao_atual=None, limiar=None, verboso=False):
#     rsi_periodos = obter_parametros_rsi()
#     colunas_features = [f"rsi_{p}" for p in rsi_periodos]

#     if limiar is None:
#         limiar = obter_limiar_ia()

#     df = pd.DataFrame([tick])
#     try:
#         X = df[colunas_features]
#     except KeyError:
#         if verboso:
#             print(f"❌ Tick não contém colunas esperadas: {colunas_features}")
#         return "manter"

#     if X.isnull().any().any():
#         if verboso:
#             print("⚠️ Dados com NaN detectado. Ignorando tick.")
#         return "manter"

#     if X.shape[1] != len(colunas_features):
#         if verboso:
#             print(f"❌ Quantidade de features inválida: {X.shape[1]}")
#         return "manter"

#     # 🎯 Ensemble das probabilidades para classe 1 (compra)
#     prob_lgb = modelo_lgb.predict_proba(X)[0][1]
#     prob_xgb = modelo_xgb.predict_proba(X)[0][1]
#     prob_media = (prob_lgb + prob_xgb) / 2

#     if verboso:
#         print(f"🔍 Probabilidade média de COMPRA: {prob_media:.2f}")

#     if posicao_atual is None and prob_media >= limiar:
#         return "compra"

#     return "manter"

# import os
# import joblib
# import pandas as pd
# import lightgbm as lgb
# import xgboost as xgb

# # Caminho dos modelos treinados
# DIR_MODELOS = os.path.dirname(__file__)
# CAMINHO_LGB = os.path.join(DIR_MODELOS, "modelo_lightgbm.pkl")
# CAMINHO_XGB = os.path.join(DIR_MODELOS, "modelo_xgboost.pkl")

# # Carrega os modelos
# modelo_lgb = joblib.load(CAMINHO_LGB)
# modelo_xgb = joblib.load(CAMINHO_XGB)

# # Apenas Triple RSI por enquanto
# COLUNAS_FEATURES = [
#     "rsi_6", "rsi_14", "rsi_21"
# ]

# # Demais features técnicas (comentadas temporariamente)
# # "open", "high", "low", "close", "volume",
# # "retorno", "volatilidade", "dist_media_21",
# # "macd", "macd_sinal"

# def prever_sinal(tick, posicao_atual=None, limiar=0.6, verboso=False):
#     df = pd.DataFrame([tick])
#     X = df[COLUNAS_FEATURES]

#     if X.isnull().any().any():
#         if verboso:
#             print("⚠️ Dados com NaN detectado. Ignorando tick.")
#         return "manter"

#     if X.shape[1] != len(COLUNAS_FEATURES):
#         if verboso:
#             print(f"❌ Quantidade de features inválida: {X.shape[1]}")
#         return "manter"

#     # 🎯 Ensemble das probabilidades para classe 1 (compra)
#     prob_lgb = modelo_lgb.predict_proba(X)[0][1]
#     prob_xgb = modelo_xgb.predict_proba(X)[0][1]
#     prob_media = (prob_lgb + prob_xgb) / 2

#     if verboso:
#         print(f"🔍 Probabilidade média de COMPRA: {prob_media:.2f}")

#     if posicao_atual is None and prob_media >= limiar:
#         return "compra"

#     return "manter"