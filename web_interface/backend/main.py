import sys
import os
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from jose import jwt
from typing import List
from pydantic import BaseModel

from models import Ordem
from database.db import conectar

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    # allow_origins=[
    #     "http://localhost:5173",
    #     "http://host.docker.internal:5173",
    # ],
    allow_origins=["*"],
    allow_credentials=False,
    
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
SECRET_KEY = "minhachavejwt"
ALGORITHM = "HS256"

class AtivoRemover(BaseModel):
    simbolo: str

# 🔐 JWT Token
def criar_token(usuario: str):
    exp = datetime.utcnow() + timedelta(minutes=5)
    return jwt.encode({"sub": usuario, "exp": exp}, SECRET_KEY, algorithm=ALGORITHM)

@app.post("/token")
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    return {"access_token": criar_token(form_data.username), "token_type": "bearer"}

# 💰 Último saldo
@app.get("/saldo")
def saldo(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    cur = conn.cursor()
    cur.execute("SELECT valor FROM saldo ORDER BY atualizado_em DESC LIMIT 1")
    resultado = cur.fetchone()
    conn.close()
    return {"saldo": resultado[0] if resultado else 0.0}

# 📈 PnL do dia
@app.get("/pnl")
def pnl(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    cur = conn.cursor()
    cur.execute("""
        SELECT SUM(lucro) FROM resultados
        WHERE DATE(timestamp) = CURRENT_DATE
    """)
    resultado = cur.fetchone()
    conn.close()
    return {"pnl": round(resultado[0], 2) if resultado[0] else 0.0}

# 📃 Ordens
@app.get("/ordens", response_model=List[Ordem])
def listar_ordens(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    cur = conn.cursor()
    cur.execute("SELECT ativo, tipo, preco, timestamp FROM ordens ORDER BY timestamp DESC")
    rows = cur.fetchall()
    conn.close()
    return [{"ativo": r[0], "tipo": r[1], "preco": r[2], "timestamp": r[3].isoformat()} for r in rows]

# 🎯 Ativos
class AtivoConfig(BaseModel):
    simbolo: str
    valor_ponto: float
    limite_lucro: float
    limite_perda: float

@app.get("/ativos", response_model=List[AtivoConfig])
def listar_ativos(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    cur = conn.cursor()
    cur.execute("""
        SELECT simbolo, valor_ponto, limite_lucro, limite_perda
        FROM ativos_configurados
    """)
    rows = cur.fetchall()
    conn.close()
    return [
        AtivoConfig(
            simbolo=r[0],
            valor_ponto=r[1],
            limite_lucro=r[2],
            limite_perda=r[3]
        )
        for r in rows
    ]

@app.post("/ativos")
def setar_ativos(configs: List[AtivoConfig], _: str = Depends(oauth2_scheme)):
    conn = conectar()
    cur = conn.cursor()
    for cfg in configs:
        cur.execute("""
            INSERT INTO ativos_configurados (simbolo, valor_ponto, limite_lucro, limite_perda)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (simbolo) DO UPDATE
            SET valor_ponto = EXCLUDED.valor_ponto,
                limite_lucro = EXCLUDED.limite_lucro,
                limite_perda = EXCLUDED.limite_perda
        """, (cfg.simbolo.upper(), cfg.valor_ponto, cfg.limite_lucro, cfg.limite_perda))
    conn.commit()
    conn.close()
    return {"status": "ok"}

# 📊 Parâmetros IA
class ParametrosIA(BaseModel):
    rsi_6: int
    rsi_14: int
    rsi_21: int
    limiar: float

@app.get("/parametros", response_model=ParametrosIA)
def obter_parametros(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    cur = conn.cursor()
    cur.execute("SELECT rsi_6, rsi_14, rsi_21, limiar FROM parametros_ia LIMIT 1")
    resultado = cur.fetchone()
    conn.close()
    if resultado:
        return ParametrosIA(rsi_6=resultado[0], rsi_14=resultado[1], rsi_21=resultado[2], limiar=float(resultado[3]))
    else:
        return ParametrosIA(rsi_6=6, rsi_14=14, rsi_21=21, limiar=0.7)

@app.post("/parametros")
def atualizar_parametros(param: ParametrosIA, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO parametros_ia (id, rsi_6, rsi_14, rsi_21, limiar)
        VALUES (1, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE
        SET rsi_6 = EXCLUDED.rsi_6,
            rsi_14 = EXCLUDED.rsi_14,
            rsi_21 = EXCLUDED.rsi_21,
            limiar = EXCLUDED.limiar
    """, (param.rsi_6, param.rsi_14, param.rsi_21, param.limiar))
    conn.commit()
    conn.close()
    return {"status": "ok", "mensagem": "Parâmetros atualizados"}

@app.post("/ativos/remover")
def remover_ativo(req: AtivoRemover, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    cur = conn.cursor()
    cur.execute("DELETE FROM ativos_configurados WHERE simbolo = %s", (req.simbolo,))
    conn.commit()
    conn.close()
    return {"status": "ok", "mensagem": f"Ativo {req.simbolo} removido"}

# 📅 Lucro/Prejuízo por dia para o calendário
@app.get("/pnl/diario")
def pnl_diario(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    cur = conn.cursor()
    cur.execute("""
        SELECT DATE(timestamp) AS data, SUM(lucro) AS pnl
        FROM resultados
        GROUP BY DATE(timestamp)
        ORDER BY data
    """)
    dados = cur.fetchall()
    conn.close()
    return [{"data": d[0].isoformat(), "pnl": float(d[1])} for d in dados if d[1] is not None]


# import sys
# import os
# from datetime import datetime, timedelta
# from fastapi import FastAPI, Depends
# from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
# from fastapi.middleware.cors import CORSMiddleware
# from jose import jwt
# from typing import List
# from pydantic import BaseModel

# from models import Ordem, AtivoConfig
# from database.db import conectar

# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

# app = FastAPI()

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
# SECRET_KEY = "minhachavejwt"
# ALGORITHM = "HS256"

# # 🔐 JWT Token
# def criar_token(usuario: str):
#     exp = datetime.utcnow() + timedelta(minutes=5)
#     return jwt.encode({"sub": usuario, "exp": exp}, SECRET_KEY, algorithm=ALGORITHM)

# @app.post("/token")
# def login(form_data: OAuth2PasswordRequestForm = Depends()):
#     return {"access_token": criar_token(form_data.username), "token_type": "bearer"}

# # 💰 Último saldo
# @app.get("/saldo")
# def saldo(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT valor FROM saldo ORDER BY atualizado_em DESC LIMIT 1")
#     resultado = cur.fetchone()
#     conn.close()
#     return {"saldo": resultado[0] if resultado else 0.0}

# # 📈 PnL do dia
# @app.get("/pnl")
# def pnl(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT SUM(lucro) FROM resultados
#         WHERE DATE(timestamp) = CURRENT_DATE
#     """)
#     resultado = cur.fetchone()
#     conn.close()
#     return {"pnl": round(resultado[0], 2) if resultado[0] else 0.0}

# # 📃 Ordens
# @app.get("/ordens", response_model=List[Ordem])
# def listar_ordens(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT ativo, tipo, preco, timestamp FROM ordens ORDER BY timestamp DESC")
#     rows = cur.fetchall()
#     conn.close()
#     return [{"ativo": r[0], "tipo": r[1], "preco": r[2], "timestamp": r[3].isoformat()} for r in rows]

# # 🎯 Ativos
# @app.get("/ativos")
# def ativos(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT simbolo FROM ativos_configurados")
#     ativos = [r[0] for r in cur.fetchall()]
#     conn.close()
#     return {"ativos": ativos}

# @app.post("/ativos")
# def setar_ativos(config: AtivoConfig, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     for simbolo in config.simbolos:
#         cur.execute("""
#             INSERT INTO ativos_configurados (simbolo)
#             VALUES (%s)
#             ON CONFLICT (simbolo) DO NOTHING
#         """, (simbolo.upper(),))
#     conn.commit()
#     conn.close()
#     return {"status": "ok"}

# # 📊 Parâmetros IA
# class ParametrosIA(BaseModel):
#     rsi_6: int
#     rsi_14: int
#     rsi_21: int
#     limiar: float

# @app.get("/parametros", response_model=ParametrosIA)
# def obter_parametros(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT rsi_6, rsi_14, rsi_21, limiar FROM parametros_ia LIMIT 1")
#     resultado = cur.fetchone()
#     conn.close()
#     if resultado:
#         return ParametrosIA(rsi_6=resultado[0], rsi_14=resultado[1], rsi_21=resultado[2], limiar=float(resultado[3]))
#     else:
#         # valores default caso não existam
#         return ParametrosIA(rsi_6=6, rsi_14=14, rsi_21=21, limiar=0.7)

# @app.post("/parametros")
# def atualizar_parametros(param: ParametrosIA, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         INSERT INTO parametros_ia (id, rsi_6, rsi_14, rsi_21, limiar)
#         VALUES (1, %s, %s, %s, %s)
#         ON CONFLICT (id) DO UPDATE
#         SET rsi_6 = EXCLUDED.rsi_6,
#             rsi_14 = EXCLUDED.rsi_14,
#             rsi_21 = EXCLUDED.rsi_21,
#             limiar = EXCLUDED.limiar
#     """, (param.rsi_6, param.rsi_14, param.rsi_21, param.limiar))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": "Parâmetros atualizados"}

# # 📅 Lucro/Prejuízo por dia para o calendário
# @app.get("/pnl/diario")
# def pnl_diario(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT DATE(timestamp) AS data, SUM(lucro) AS pnl
#         FROM resultados
#         GROUP BY DATE(timestamp)
#         ORDER BY data
#     """)
#     dados = cur.fetchall()
#     conn.close()
#     return [{"data": d[0].isoformat(), "pnl": float(d[1])} for d in dados if d[1] is not None]