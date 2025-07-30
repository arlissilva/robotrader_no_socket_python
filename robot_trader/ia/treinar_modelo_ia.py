import os
import psycopg2
import pandas as pd
import numpy as np
import lightgbm as lgb
import xgboost as xgb
import joblib
from sklearn.model_selection import cross_val_score

def calcular_features(df):
    # Comentadas por enquanto:
    # df["retorno"] = df["close"].pct_change()
    # df["volatilidade"] = df["close"].rolling(window=10).std()
    # df["dist_media_21"] = (df["close"] - df["close"].rolling(window=21).mean()) / df["close"]

    # Triple RSI
    delta = df["close"].diff()
    ganhos = np.where(delta > 0, delta, 0)
    perdas = np.where(delta < 0, -delta, 0)

    df["rsi_6"] = 100 - (100 / (1 + pd.Series(ganhos).rolling(window=6).mean() / pd.Series(perdas).rolling(window=6).mean()))
    df["rsi_14"] = 100 - (100 / (1 + pd.Series(ganhos).rolling(window=14).mean() / pd.Series(perdas).rolling(window=14).mean()))
    df["rsi_21"] = 100 - (100 / (1 + pd.Series(ganhos).rolling(window=21).mean() / pd.Series(perdas).rolling(window=21).mean()))

    # Comentado: MACD
    # ema12 = df["close"].ewm(span=12, adjust=False).mean()
    # ema26 = df["close"].ewm(span=26, adjust=False).mean()
    # df["macd"] = ema12 - ema26
    # df["macd_sinal"] = df["macd"].ewm(span=9, adjust=False).mean()

    return df

def definir_alvo_retorno(df, shift_periodos=5, limiar=0.0015):
    df["retorno_futuro"] = df["close"].shift(-shift_periodos) / df["close"] - 1

    def classificar(r):
        if r > limiar:
            return 1   # compra
        elif r < -limiar:
            return 0   # venda
        else:
            return -1  # manter

    df["sinal"] = df["retorno_futuro"].apply(classificar)
    return df

def treinar_e_avaliar_modelos():
    conn = psycopg2.connect(dbname="ia_trader", user="user", password="pass", host="localhost")
    query = "SELECT time, open, high, low, close, tick_volume FROM candles ORDER BY time"
    df = pd.read_sql(query, conn)
    conn.close()

    df.rename(columns={"tick_volume": "volume"}, inplace=True)
    df = calcular_features(df)
    df = definir_alvo_retorno(df)
    df.dropna(inplace=True)
    df = df[df["sinal"] != -1]

    # Apenas Triple RSI por enquanto:
    features = ["rsi_6", "rsi_14", "rsi_21"]

    # Comentado - versão completa para fácil reativação:
    # features = [
    #     "open", "high", "low", "close", "volume",
    #     "retorno", "volatilidade", "dist_media_21",
    #     "rsi", "macd", "macd_sinal"
    # ]

    X = df[features]
    y = df["sinal"]

    print(f"📊 Total de amostras para treino: {len(X)}")

    modelo_lgb = lgb.LGBMClassifier()
    scores_lgb = cross_val_score(modelo_lgb, X, y, cv=5, scoring='accuracy')
    print(f"✅ LightGBM - Acurácia média (5-fold): {scores_lgb.mean() * 100:.2f}%")
    modelo_lgb.fit(X, y)

    modelo_xgb = xgb.XGBClassifier(use_label_encoder=False, eval_metric='logloss')
    scores_xgb = cross_val_score(modelo_xgb, X, y, cv=5, scoring='accuracy')
    print(f"✅ XGBoost - Acurácia média (5-fold): {scores_xgb.mean() * 100:.2f}%")
    modelo_xgb.fit(X, y)

    base_dir = os.path.dirname(__file__)
    joblib.dump(modelo_lgb, os.path.join(base_dir, "modelo_lightgbm.pkl"))
    joblib.dump(modelo_xgb, os.path.join(base_dir, "modelo_xgboost.pkl"))

    print("💾 Modelos treinados e salvos com sucesso.")

if __name__ == "__main__":
    treinar_e_avaliar_modelos()

# import os
# import psycopg2
# import pandas as pd
# import numpy as np
# import lightgbm as lgb
# import xgboost as xgb
# import joblib
# from sklearn.model_selection import cross_val_score

# def calcular_features(df):
#     df["retorno"] = df["close"].pct_change()
#     df["volatilidade"] = df["close"].rolling(window=10).std()
#     df["dist_media_21"] = (df["close"] - df["close"].rolling(window=21).mean()) / df["close"]

#     # RSI (14)
#     delta = df["close"].diff()
#     ganhos = np.where(delta > 0, delta, 0)
#     perdas = np.where(delta < 0, -delta, 0)
#     avg_gain = pd.Series(ganhos).rolling(window=14).mean()
#     avg_loss = pd.Series(perdas).rolling(window=14).mean()
#     rs = avg_gain / avg_loss
#     df["rsi"] = 100 - (100 / (1 + rs))

#     # MACD
#     ema12 = df["close"].ewm(span=12, adjust=False).mean()
#     ema26 = df["close"].ewm(span=26, adjust=False).mean()
#     df["macd"] = ema12 - ema26
#     df["macd_sinal"] = df["macd"].ewm(span=9, adjust=False).mean()

#     return df

# def definir_alvo_retorno(df, shift_periodos=5, limiar=0.0015):
#     df["retorno_futuro"] = df["close"].shift(-shift_periodos) / df["close"] - 1

#     def classificar(r):
#         if r > limiar:
#             return 1   # compra
#         elif r < -limiar:
#             return 0   # venda
#         else:
#             return -1  # manter

#     df["sinal"] = df["retorno_futuro"].apply(classificar)
#     return df

# def treinar_e_avaliar_modelos():
#     conn = psycopg2.connect(dbname="ia_trader", user="user", password="pass", host="localhost")
#     query = "SELECT time, open, high, low, close, tick_volume FROM candles ORDER BY time"
#     df = pd.read_sql(query, conn)
#     conn.close()

#     df.rename(columns={"tick_volume": "volume"}, inplace=True)
#     df = calcular_features(df)
#     df = definir_alvo_retorno(df)
#     df.dropna(inplace=True)

#     df = df[df["sinal"] != -1]  # remove neutros

#     features = [
#         "open", "high", "low", "close", "volume",
#         "retorno", "volatilidade", "dist_media_21",
#         "rsi", "macd", "macd_sinal"
#     ]
#     X = df[features]
#     y = df["sinal"]

#     print(f"📊 Total de amostras para treino: {len(X)}")

#     modelo_lgb = lgb.LGBMClassifier()
#     scores_lgb = cross_val_score(modelo_lgb, X, y, cv=5, scoring='accuracy')
#     print(f"✅ LightGBM - Acurácia média (5-fold): {scores_lgb.mean() * 100:.2f}%")
#     modelo_lgb.fit(X, y)

#     modelo_xgb = xgb.XGBClassifier(use_label_encoder=False, eval_metric='logloss')
#     scores_xgb = cross_val_score(modelo_xgb, X, y, cv=5, scoring='accuracy')
#     print(f"✅ XGBoost - Acurácia média (5-fold): {scores_xgb.mean() * 100:.2f}%")
#     modelo_xgb.fit(X, y)

#     base_dir = os.path.dirname(__file__)
#     joblib.dump(modelo_lgb, os.path.join(base_dir, "modelo_lightgbm.pkl"))
#     joblib.dump(modelo_xgb, os.path.join(base_dir, "modelo_xgboost.pkl"))

#     print("💾 Modelos treinados e salvos com sucesso.")

# if __name__ == "__main__":
#     treinar_e_avaliar_modelos()



# import os
# import psycopg2
# import pandas as pd
# import numpy as np
# import lightgbm as lgb
# import xgboost as xgb
# import joblib
# from sklearn.model_selection import cross_val_score

# def calcular_features(df):
#     df["retorno"] = df["close"].pct_change()
#     df["volatilidade"] = df["close"].rolling(window=10).std()
#     df["dist_media_21"] = (df["close"] - df["close"].rolling(window=21).mean()) / df["close"]

#     delta = df["close"].diff()
#     ganhos = np.where(delta > 0, delta, 0)
#     perdas = np.where(delta < 0, -delta, 0)
#     avg_gain = pd.Series(ganhos).rolling(window=14).mean()
#     avg_loss = pd.Series(perdas).rolling(window=14).mean()
#     rs = avg_gain / avg_loss
#     df["rsi"] = 100 - (100 / (1 + rs))

#     ema12 = df["close"].ewm(span=12, adjust=False).mean()
#     ema26 = df["close"].ewm(span=26, adjust=False).mean()
#     df["macd"] = ema12 - ema26
#     df["macd_sinal"] = df["macd"].ewm(span=9, adjust=False).mean()
#     return df

# def definir_alvo_compra(df, shift_periodos=5, limiar=0.0015):
#     df["retorno_futuro"] = df["close"].shift(-shift_periodos) / df["close"] - 1
#     df["sinal"] = (df["retorno_futuro"] > limiar).astype(int)  # 1 se retorno futuro for positivo o suficiente
#     return df

# def treinar_e_avaliar_modelos():
#     # Conexão com o banco
#     conn = psycopg2.connect(dbname="ia_trader", user="user", password="pass", host="localhost")
#     query = "SELECT time, open, high, low, close, tick_volume FROM candles ORDER BY time"
#     df = pd.read_sql(query, conn)
#     conn.close()

#     df.rename(columns={"tick_volume": "volume"}, inplace=True)
#     df = calcular_features(df)
#     df = definir_alvo_compra(df)
#     df.dropna(inplace=True)

#     features = [
#         "open", "high", "low", "close", "volume",
#         "retorno", "volatilidade", "dist_media_21",
#         "rsi", "macd", "macd_sinal"
#     ]
#     X = df[features]
#     y = df["sinal"]

#     print(f"📊 Total de amostras para treino: {len(X)} | Proporção de compras: {y.mean() * 100:.2f}%")

#     # === LightGBM ===
#     modelo_lgb = lgb.LGBMClassifier()
#     scores_lgb = cross_val_score(modelo_lgb, X, y, cv=5, scoring='accuracy')
#     print(f"✅ LightGBM - Acurácia média (5-fold): {scores_lgb.mean() * 100:.2f}%")
#     modelo_lgb.fit(X, y)

#     # === XGBoost ===
#     modelo_xgb = xgb.XGBClassifier(use_label_encoder=False, eval_metric='logloss')
#     scores_xgb = cross_val_score(modelo_xgb, X, y, cv=5, scoring='accuracy')
#     print(f"✅ XGBoost - Acurácia média (5-fold): {scores_xgb.mean() * 100:.2f}%")
#     modelo_xgb.fit(X, y)

#     # === Salvando os modelos ===
#     base_dir = os.path.dirname(__file__)
#     joblib.dump(modelo_lgb, os.path.join(base_dir, "modelo_lightgbm.pkl"))
#     joblib.dump(modelo_xgb, os.path.join(base_dir, "modelo_xgboost.pkl"))

#     print("💾 Modelos treinados e salvos com sucesso.")

# if __name__ == "__main__":
#     treinar_e_avaliar_modelos()