import sys
import os
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from jose import jwt
from typing import List, Optional, Any
from pydantic import BaseModel
import json

from database.db import conectar  # ajustado: usa o db do backend

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
SECRET_KEY = os.environ.get("SECRET_KEY", "minhachavejwt")
ALGORITHM = "HS256"

NOME_ROBO_DEFAULT = "robodaytrade"


# --------------- helpers ---------------
def to_json_str(data: Any) -> str:
    if isinstance(data, str):
        return data
    return json.dumps(data)


def to_json_obj(data: Any) -> dict:
    if isinstance(data, dict):
        return data
    try:
        return json.loads(data)
    except Exception:
        return {}


# --------------- modelos ---------------
class Ordem(BaseModel):
    ativo: str
    tipo: str
    preco: float
    timestamp: str
    nome_robo: Optional[str] = NOME_ROBO_DEFAULT


class AtivoConfig(BaseModel):
    simbolo: str
    valor_ponto: float
    limite_lucro: float
    limite_perda: float
    parametros_ia_id: Optional[int] = None
    pacote_nome: Optional[str] = None


class ParamsIA(BaseModel):
    features: dict
    filters: dict
    inference: dict


class PacoteParametrosIA(BaseModel):
    id: Optional[int]
    nome: str
    descricao: Optional[str] = None
    params: dict
    is_default: bool = False
    ativo: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class PacoteParametrosIAInput(BaseModel):
    nome: str
    descricao: Optional[str] = None
    params: dict
    is_default: bool = False
    ativo: bool = True


class VincularPacoteAtivoInput(BaseModel):
    simbolo: str
    parametros_ia_id: int


class AtivoRemover(BaseModel):
    simbolo: str


class Robo(BaseModel):
    id: Optional[int]
    nome: str
    descricao: Optional[str] = None
    ativo: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class RoboInput(BaseModel):
    nome: str
    descricao: Optional[str] = None
    ativo: bool = True


# --------------- JWT token ---------------
def criar_token(usuario: str):
    exp = datetime.utcnow() + timedelta(minutes=10)
    return jwt.encode({"sub": usuario, "exp": exp}, SECRET_KEY, algorithm=ALGORITHM)


@app.post("/token")
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    return {"access_token": criar_token(form_data.username), "token_type": "bearer"}


# --------------- startup: garantir tabela robos ---------------
@app.on_event("startup")
def garantir_tabela_robos():
    conn = conectar()
    try:
        cur = conn.cursor()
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
        # trigger para updated_at
        cur.execute("""
        CREATE OR REPLACE FUNCTION set_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
           NEW.updated_at = NOW();
           RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """)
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
        # insere robô padrão se não existir
        cur.execute("""
        INSERT INTO robos (nome, descricao, ativo)
        SELECT %s, %s, TRUE
        WHERE NOT EXISTS (SELECT 1 FROM robos);
        """, (NOME_ROBO_DEFAULT, "Robô padrão de daytrade"))
        conn.commit()
    finally:
        conn.close()


# --------------- endpoints financeiros / ordens ---------------
@app.get("/saldo")
def saldo(nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("SELECT valor FROM saldo ORDER BY atualizado_em DESC LIMIT 1")
        resultado = cur.fetchone()
        return {"saldo": resultado[0] if resultado else 0.0}
    finally:
        conn.close()


@app.get("/pnl")
def pnl(nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        if nome_robo:
            cur.execute("""
                SELECT SUM(lucro) FROM resultados
                WHERE DATE(timestamp) = CURRENT_DATE AND nome_robo = %s
            """, (nome_robo,))
        else:
            cur.execute("""
                SELECT SUM(lucro) FROM resultados
                WHERE DATE(timestamp) = CURRENT_DATE
            """)
        resultado = cur.fetchone()
        return {"pnl": round(resultado[0], 2) if resultado and resultado[0] is not None else 0.0}
    finally:
        conn.close()


@app.get("/ordens", response_model=List[Ordem])
def listar_ordens(
    nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)
):
    conn = conectar()
    try:
        cur = conn.cursor()
        if nome_robo:
            cur.execute(
                "SELECT ativo, tipo, preco, timestamp, nome_robo FROM ordens WHERE nome_robo = %s ORDER BY timestamp DESC",
                (nome_robo,)
            )
        else:
            cur.execute(
                "SELECT ativo, tipo, preco, timestamp, nome_robo FROM ordens ORDER BY timestamp DESC"
            )
        rows = cur.fetchall()
        return [
            {
                "ativo": r[0],
                "tipo": r[1],
                "preco": r[2],
                "timestamp": r[3].isoformat() if hasattr(r[3], "isoformat") else str(r[3]),
                "nome_robo": r[4]
            }
            for r in rows
        ]
    finally:
        conn.close()


# --------------- ativos e vinculações ---------------
@app.get("/ativos", response_model=List[AtivoConfig])
def listar_ativos(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT a.simbolo, a.valor_ponto, a.limite_lucro, a.limite_perda, a.parametros_ia_id, p.nome
            FROM ativos_configurados a
            LEFT JOIN parametros_ia p ON a.parametros_ia_id = p.id
        """)
        rows = cur.fetchall()
        return [
            AtivoConfig(
                simbolo=r[0],
                valor_ponto=r[1],
                limite_lucro=r[2],
                limite_perda=r[3],
                parametros_ia_id=r[4],
                pacote_nome=r[5]
            )
            for r in rows
        ]
    finally:
        conn.close()


@app.post("/ativos")
def setar_ativos(configs: List[AtivoConfig], _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        for cfg in configs:
            cur.execute("""
                INSERT INTO ativos_configurados (simbolo, valor_ponto, limite_lucro, limite_perda, parametros_ia_id)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (simbolo) DO UPDATE
                SET valor_ponto = EXCLUDED.valor_ponto,
                    limite_lucro = EXCLUDED.limite_lucro,
                    limite_perda = EXCLUDED.limite_perda,
                    parametros_ia_id = EXCLUDED.parametros_ia_id
            """, (cfg.simbolo.upper(), cfg.valor_ponto, cfg.limite_lucro, cfg.limite_perda, cfg.parametros_ia_id))
        conn.commit()
        return {"status": "ok"}
    finally:
        conn.close()


# --------------- CRUD DE PACOTES DE PARÂMETROS IA ---------------
@app.get("/parametros_ia", response_model=List[PacoteParametrosIA])
def listar_parametros_ia(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, nome, descricao, params, is_default, ativo, created_at, updated_at
            FROM parametros_ia
            ORDER BY is_default DESC, nome ASC
        """)
        pacotes = []
        for row in cur.fetchall():
            params_obj = to_json_obj(row[3])
            pacotes.append(PacoteParametrosIA(
                id=row[0], nome=row[1], descricao=row[2], params=params_obj,
                is_default=row[4], ativo=row[5], created_at=row[6], updated_at=row[7]
            ))
        return pacotes
    finally:
        conn.close()


@app.get("/parametros_ia/{id}", response_model=PacoteParametrosIA)
def obter_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, nome, descricao, params, is_default, ativo, created_at, updated_at
            FROM parametros_ia WHERE id = %s
        """, (id,))
        row = cur.fetchone()
        if row:
            params_obj = to_json_obj(row[3])
            return PacoteParametrosIA(
                id=row[0], nome=row[1], descricao=row[2], params=params_obj,
                is_default=row[4], ativo=row[5], created_at=row[6], updated_at=row[7]
            )
        raise HTTPException(status_code=404, detail="Pacote não encontrado")
    finally:
        conn.close()


@app.post("/parametros_ia", response_model=PacoteParametrosIA)
def criar_pacote_parametros_ia(pacote: PacoteParametrosIAInput, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        if pacote.is_default:
            cur.execute("UPDATE parametros_ia SET is_default = FALSE")
        params_db = to_json_str(pacote.params)
        cur.execute("""
            INSERT INTO parametros_ia (nome, descricao, params, is_default, ativo)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
        """, (
            pacote.nome,
            pacote.descricao,
            params_db,
            pacote.is_default,
            pacote.ativo
        ))
        novo = cur.fetchone()
        conn.commit()
        params_obj = to_json_obj(novo[3])
        return PacoteParametrosIA(
            id=novo[0], nome=novo[1], descricao=novo[2], params=params_obj,
            is_default=novo[4], ativo=novo[5], created_at=novo[6], updated_at=novo[7]
        )
    finally:
        conn.close()


@app.put("/parametros_ia/{id}", response_model=PacoteParametrosIA)
def editar_pacote_parametros_ia(id: int, pacote: PacoteParametrosIAInput, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        if pacote.is_default:
            cur.execute("UPDATE parametros_ia SET is_default = FALSE WHERE id <> %s", (id,))
        params_db = to_json_str(pacote.params)
        cur.execute("""
            UPDATE parametros_ia
            SET nome = %s, descricao = %s, params = %s, is_default = %s, ativo = %s, updated_at = NOW()
            WHERE id = %s
            RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
        """, (
            pacote.nome,
            pacote.descricao,
            params_db,
            pacote.is_default,
            pacote.ativo,
            id
        ))
        editado = cur.fetchone()
        if editado:
            params_obj = to_json_obj(editado[3])
            return PacoteParametrosIA(
                id=editado[0], nome=editado[1], descricao=editado[2], params=params_obj,
                is_default=editado[4], ativo=editado[5], created_at=editado[6], updated_at=editado[7]
            )
        raise HTTPException(status_code=404, detail="Pacote não encontrado")
    finally:
        conn.close()


@app.delete("/parametros_ia/{id}")
def deletar_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM parametros_ia WHERE id = %s", (id,))
        conn.commit()
        return {"status": "ok", "mensagem": "Pacote removido"}
    finally:
        conn.close()


@app.post("/parametros_ia/{id}/duplicar", response_model=PacoteParametrosIA)
def duplicar_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("SELECT nome, descricao, params, is_default, ativo FROM parametros_ia WHERE id = %s", (id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Pacote não encontrado")
        novo_nome = row[0] + " (Cópia)"
        params_db = to_json_str(row[2])
        cur.execute("""
            INSERT INTO parametros_ia (nome, descricao, params, is_default, ativo)
            VALUES (%s, %s, %s, FALSE, %s)
            RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
        """, (
            novo_nome,
            row[1],
            params_db,
            row[4]
        ))
        novo = cur.fetchone()
        conn.commit()
        params_obj = to_json_obj(novo[3])
        return PacoteParametrosIA(
            id=novo[0], nome=novo[1], descricao=novo[2], params=params_obj,
            is_default=novo[4], ativo=novo[5], created_at=novo[6], updated_at=novo[7]
        )
    finally:
        conn.close()


@app.post("/parametros_ia/{id}/set_default")
def setar_pacote_default(id: int, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE parametros_ia SET is_default = FALSE WHERE id <> %s", (id,))
        cur.execute("UPDATE parametros_ia SET is_default = TRUE WHERE id = %s", (id,))
        conn.commit()
        return {"status": "ok", "mensagem": "Pacote definido como padrão"}
    finally:
        conn.close()


# ----------- Vincular pacote de parâmetros ao ativo -----------
@app.put("/ativos/{simbolo}/parametros_ia")
def vincular_pacote_ativo(simbolo: str, body: VincularPacoteAtivoInput, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("""
            UPDATE ativos_configurados
            SET parametros_ia_id = %s
            WHERE simbolo = %s
        """, (body.parametros_ia_id, simbolo.upper()))
        conn.commit()
        return {"status": "ok", "mensagem": f"Ativo {simbolo.upper()} vinculado ao pacote {body.parametros_ia_id}"}
    finally:
        conn.close()


@app.post("/ativos/remover")
def remover_ativo(req: AtivoRemover, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM ativos_configurados WHERE simbolo = %s", (req.simbolo,))
        conn.commit()
        return {"status": "ok", "mensagem": f"Ativo {req.simbolo} removido"}
    finally:
        conn.close()


# ---------------- PnL diário ----------------
@app.get("/pnl/diario")
def pnl_diario(
    nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)
):
    conn = conectar()
    try:
        cur = conn.cursor()
        if nome_robo:
            cur.execute("""
                SELECT DATE(timestamp) AS data, SUM(lucro) AS pnl
                FROM resultados
                WHERE nome_robo = %s
                GROUP BY DATE(timestamp)
                ORDER BY data
            """, (nome_robo,))
        else:
            cur.execute("""
                SELECT DATE(timestamp) AS data, SUM(lucro) AS pnl
                FROM resultados
                GROUP BY DATE(timestamp)
                ORDER BY data
            """)
        dados = cur.fetchall()
        return [{"data": d[0].isoformat(), "pnl": float(d[1])} for d in dados if d[1] is not None]
    finally:
        conn.close()


# ---------------- Parâmetros antigos (compatibilidade) ----------------
class ParametrosIA(BaseModel):
    rsi_6: int
    rsi_14: int
    rsi_21: int
    limiar: float


@app.get("/parametros", response_model=ParametrosIA)
def obter_parametros(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("SELECT rsi_6, rsi_14, rsi_21, limiar FROM parametros_ia LIMIT 1")
        resultado = cur.fetchone()
        if resultado:
            return ParametrosIA(rsi_6=resultado[0], rsi_14=resultado[1], rsi_21=resultado[2], limiar=float(resultado[3]))
        else:
            return ParametrosIA(rsi_6=6, rsi_14=14, rsi_21=21, limiar=0.7)
    finally:
        conn.close()


@app.post("/parametros")
def atualizar_parametros(param: ParametrosIA, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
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
        return {"status": "ok", "mensagem": "Parâmetros atualizados"}
    finally:
        conn.close()


# --------------- CRUD DE ROBÔS ---------------
@app.get("/robos", response_model=List[Robo])
def listar_robos(_: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, nome, descricao, ativo, created_at, updated_at
            FROM robos
            ORDER BY nome
        """)
        rows = cur.fetchall()
        return [
            Robo(
                id=r[0],
                nome=r[1],
                descricao=r[2],
                ativo=r[3],
                criado_em=r[4],
                atualizado_em=r[5]
            ) for r in rows
        ]
    finally:
        conn.close()


@app.post("/robos", response_model=Robo)
def criar_robo(input: RoboInput, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO robos (nome, descricao, ativo)
            VALUES (%s, %s, %s)
            ON CONFLICT (nome) DO UPDATE 
              SET descricao = EXCLUDED.descricao, ativo = EXCLUDED.ativo, updated_at = NOW()
            RETURNING id, nome, descricao, ativo, created_at, updated_at
        """, (input.nome, input.descricao, input.ativo))
        row = cur.fetchone()
        conn.commit()
        return Robo(
            id=row[0], nome=row[1], descricao=row[2], ativo=row[3],
            criado_em=row[4], atualizado_em=row[5]
        )
    finally:
        conn.close()


@app.put("/robos/{id}", response_model=Robo)
def editar_robo(id: int, input: RoboInput, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("""
            UPDATE robos
            SET nome = %s, descricao = %s, ativo = %s, updated_at = NOW()
            WHERE id = %s
            RETURNING id, nome, descricao, ativo, created_at, updated_at
        """, (input.nome, input.descricao, input.ativo, id))
        row = cur.fetchone()
        conn.commit()
        if not row:
            raise HTTPException(status_code=404, detail="Robo não encontrado")
        return Robo(
            id=row[0], nome=row[1], descricao=row[2], ativo=row[3],
            criado_em=row[4], atualizado_em=row[5]
        )
    finally:
        conn.close()


@app.delete("/robos/{id}")
def deletar_robo(id: int, _: str = Depends(oauth2_scheme)):
    conn = conectar()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM robos WHERE id = %s", (id,))
        affected = cur.rowcount
        conn.commit()
        if affected == 0:
            raise HTTPException(status_code=404, detail="Robo não encontrado")
        return {"status": "ok", "mensagem": "Robo removido"}
    finally:
        conn.close()


# import sys
# import os
# from datetime import datetime, timedelta
# from fastapi import FastAPI, Depends, HTTPException, Query
# from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
# from fastapi.middleware.cors import CORSMiddleware
# from jose import jwt
# from typing import List, Optional, Any
# from pydantic import BaseModel
# import json

# from database.db import conectar  # ajustado: usa o db do backend

# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

# app = FastAPI()

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=False,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
# SECRET_KEY = "minhachavejwt"
# ALGORITHM = "HS256"

# NOME_ROBO_DEFAULT = "robodaytrade"


# # --------------- helpers ---------------
# def to_json_str(data: Any) -> str:
#     if isinstance(data, str):
#         return data
#     return json.dumps(data)


# def to_json_obj(data: Any) -> dict:
#     if isinstance(data, dict):
#         return data
#     try:
#         return json.loads(data)
#     except Exception:
#         return {}


# # --------------- modelos ---------------
# class Ordem(BaseModel):
#     ativo: str
#     tipo: str
#     preco: float
#     timestamp: str
#     nome_robo: Optional[str] = NOME_ROBO_DEFAULT


# class AtivoConfig(BaseModel):
#     simbolo: str
#     valor_ponto: float
#     limite_lucro: float
#     limite_perda: float
#     parametros_ia_id: Optional[int] = None
#     pacote_nome: Optional[str] = None


# class ParamsIA(BaseModel):
#     features: dict
#     filters: dict
#     inference: dict


# class PacoteParametrosIA(BaseModel):
#     id: Optional[int]
#     nome: str
#     descricao: Optional[str] = None
#     params: dict
#     is_default: bool = False
#     ativo: bool = True
#     created_at: Optional[datetime] = None
#     updated_at: Optional[datetime] = None


# class PacoteParametrosIAInput(BaseModel):
#     nome: str
#     descricao: Optional[str] = None
#     params: dict
#     is_default: bool = False
#     ativo: bool = True


# class VincularPacoteAtivoInput(BaseModel):
#     simbolo: str
#     parametros_ia_id: int


# class AtivoRemover(BaseModel):
#     simbolo: str


# class Robo(BaseModel):
#     id: Optional[int]
#     nome: str
#     descricao: Optional[str] = None
#     ativo: bool = True
#     criado_em: Optional[datetime] = None
#     atualizado_em: Optional[datetime] = None


# class RoboInput(BaseModel):
#     nome: str
#     descricao: Optional[str] = None
#     ativo: bool = True


# # --------------- JWT token ---------------
# def criar_token(usuario: str):
#     exp = datetime.utcnow() + timedelta(minutes=10)
#     return jwt.encode({"sub": usuario, "exp": exp}, SECRET_KEY, algorithm=ALGORITHM)


# @app.post("/token")
# def login(form_data: OAuth2PasswordRequestForm = Depends()):
#     return {"access_token": criar_token(form_data.username), "token_type": "bearer"}


# # --------------- startup: garantir tabela robos ---------------
# @app.on_event("startup")
# def garantir_tabela_robos():
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         CREATE TABLE IF NOT EXISTS robos (
#             id SERIAL PRIMARY KEY,
#             nome TEXT UNIQUE NOT NULL,
#             descricao TEXT,
#             ativo BOOLEAN NOT NULL DEFAULT TRUE,
#             criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
#             atualizado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
#         );
#     """)
#     conn.commit()
#     conn.close()


# # --------------- endpoints financeiros / ordens ---------------
# @app.get("/saldo")
# def saldo(nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT valor FROM saldo ORDER BY atualizado_em DESC LIMIT 1")
#     resultado = cur.fetchone()
#     conn.close()
#     return {"saldo": resultado[0] if resultado else 0.0}


# @app.get("/pnl")
# def pnl(nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     if nome_robo:
#         cur.execute("""
#             SELECT SUM(lucro) FROM resultados
#             WHERE DATE(timestamp) = CURRENT_DATE AND nome_robo = %s
#         """, (nome_robo,))
#     else:
#         cur.execute("""
#             SELECT SUM(lucro) FROM resultados
#             WHERE DATE(timestamp) = CURRENT_DATE
#         """)
#     resultado = cur.fetchone()
#     conn.close()
#     return {"pnl": round(resultado[0], 2) if resultado[0] else 0.0}


# @app.get("/ordens", response_model=List[Ordem])
# def listar_ordens(
#     nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)
# ):
#     conn = conectar()
#     cur = conn.cursor()
#     if nome_robo:
#         cur.execute(
#             "SELECT ativo, tipo, preco, timestamp, nome_robo FROM ordens WHERE nome_robo = %s ORDER BY timestamp DESC",
#             (nome_robo,)
#         )
#     else:
#         cur.execute(
#             "SELECT ativo, tipo, preco, timestamp, nome_robo FROM ordens ORDER BY timestamp DESC"
#         )
#     rows = cur.fetchall()
#     conn.close()
#     return [
#         {
#             "ativo": r[0],
#             "tipo": r[1],
#             "preco": r[2],
#             "timestamp": r[3].isoformat() if hasattr(r[3], "isoformat") else str(r[3]),
#             "nome_robo": r[4]
#         }
#         for r in rows
#     ]


# # --------------- ativos e vinculações ---------------
# @app.get("/ativos", response_model=List[AtivoConfig])
# def listar_ativos(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT a.simbolo, a.valor_ponto, a.limite_lucro, a.limite_perda, a.parametros_ia_id, p.nome
#         FROM ativos_configurados a
#         LEFT JOIN parametros_ia p ON a.parametros_ia_id = p.id
#     """)
#     rows = cur.fetchall()
#     conn.close()
#     return [
#         AtivoConfig(
#             simbolo=r[0],
#             valor_ponto=r[1],
#             limite_lucro=r[2],
#             limite_perda=r[3],
#             parametros_ia_id=r[4],
#             pacote_nome=r[5]
#         )
#         for r in rows
#     ]


# @app.post("/ativos")
# def setar_ativos(configs: List[AtivoConfig], _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     for cfg in configs:
#         cur.execute("""
#             INSERT INTO ativos_configurados (simbolo, valor_ponto, limite_lucro, limite_perda, parametros_ia_id)
#             VALUES (%s, %s, %s, %s, %s)
#             ON CONFLICT (simbolo) DO UPDATE
#             SET valor_ponto = EXCLUDED.valor_ponto,
#                 limite_lucro = EXCLUDED.limite_lucro,
#                 limite_perda = EXCLUDED.limite_perda,
#                 parametros_ia_id = EXCLUDED.parametros_ia_id
#         """, (cfg.simbolo.upper(), cfg.valor_ponto, cfg.limite_lucro, cfg.limite_perda, cfg.parametros_ia_id))
#     conn.commit()
#     conn.close()
#     return {"status": "ok"}


# # --------------- CRUD DE PACOTES DE PARÂMETROS IA ---------------
# @app.get("/parametros_ia", response_model=List[PacoteParametrosIA])
# def listar_parametros_ia(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT id, nome, descricao, params, is_default, ativo, created_at, updated_at
#         FROM parametros_ia
#         ORDER BY is_default DESC, nome ASC
#     """)
#     pacotes = []
#     for row in cur.fetchall():
#         params_obj = to_json_obj(row[3])
#         pacotes.append(PacoteParametrosIA(
#             id=row[0], nome=row[1], descricao=row[2], params=params_obj,
#             is_default=row[4], ativo=row[5], created_at=row[6], updated_at=row[7]
#         ))
#     conn.close()
#     return pacotes


# @app.get("/parametros_ia/{id}", response_model=PacoteParametrosIA)
# def obter_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT id, nome, descricao, params, is_default, ativo, created_at, updated_at
#         FROM parametros_ia WHERE id = %s
#     """, (id,))
#     row = cur.fetchone()
#     conn.close()
#     if row:
#         params_obj = to_json_obj(row[3])
#         return PacoteParametrosIA(
#             id=row[0], nome=row[1], descricao=row[2], params=params_obj,
#             is_default=row[4], ativo=row[5], created_at=row[6], updated_at=row[7]
#         )
#     raise HTTPException(status_code=404, detail="Pacote não encontrado")


# @app.post("/parametros_ia", response_model=PacoteParametrosIA)
# def criar_pacote_parametros_ia(pacote: PacoteParametrosIAInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     if pacote.is_default:
#         cur.execute("UPDATE parametros_ia SET is_default = FALSE")
#     params_db = to_json_str(pacote.params)
#     cur.execute("""
#         INSERT INTO parametros_ia (nome, descricao, params, is_default, ativo)
#         VALUES (%s, %s, %s, %s, %s)
#         RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
#     """, (
#         pacote.nome,
#         pacote.descricao,
#         params_db,
#         pacote.is_default,
#         pacote.ativo
#     ))
#     novo = cur.fetchone()
#     conn.commit()
#     conn.close()
#     params_obj = to_json_obj(novo[3])
#     return PacoteParametrosIA(
#         id=novo[0], nome=novo[1], descricao=novo[2], params=params_obj,
#         is_default=novo[4], ativo=novo[5], created_at=novo[6], updated_at=novo[7]
#     )


# @app.put("/parametros_ia/{id}", response_model=PacoteParametrosIA)
# def editar_pacote_parametros_ia(id: int, pacote: PacoteParametrosIAInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     if pacote.is_default:
#         cur.execute("UPDATE parametros_ia SET is_default = FALSE WHERE id <> %s", (id,))
#     params_db = to_json_str(pacote.params)
#     cur.execute("""
#         UPDATE parametros_ia
#         SET nome = %s, descricao = %s, params = %s, is_default = %s, ativo = %s, updated_at = NOW()
#         WHERE id = %s
#         RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
#     """, (
#         pacote.nome,
#         pacote.descricao,
#         params_db,
#         pacote.is_default,
#         pacote.ativo,
#         id
#     ))
#     editado = cur.fetchone()
#     conn.commit()
#     conn.close()
#     if editado:
#         params_obj = to_json_obj(editado[3])
#         return PacoteParametrosIA(
#             id=editado[0], nome=editado[1], descricao=editado[2], params=params_obj,
#             is_default=editado[4], ativo=editado[5], created_at=editado[6], updated_at=editado[7]
#         )
#     raise HTTPException(status_code=404, detail="Pacote não encontrado")


# @app.delete("/parametros_ia/{id}")
# def deletar_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("DELETE FROM parametros_ia WHERE id = %s", (id,))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": "Pacote removido"}


# @app.post("/parametros_ia/{id}/duplicar", response_model=PacoteParametrosIA)
# def duplicar_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT nome, descricao, params, is_default, ativo FROM parametros_ia WHERE id = %s", (id,))
#     row = cur.fetchone()
#     if not row:
#         conn.close()
#         raise HTTPException(status_code=404, detail="Pacote não encontrado")
#     novo_nome = row[0] + " (Cópia)"
#     params_db = to_json_str(row[2])
#     cur.execute("""
#         INSERT INTO parametros_ia (nome, descricao, params, is_default, ativo)
#         VALUES (%s, %s, %s, FALSE, %s)
#         RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
#     """, (
#         novo_nome,
#         row[1],
#         params_db,
#         row[4]
#     ))
#     novo = cur.fetchone()
#     conn.commit()
#     conn.close()
#     params_obj = to_json_obj(novo[3])
#     return PacoteParametrosIA(
#         id=novo[0], nome=novo[1], descricao=novo[2], params=params_obj,
#         is_default=novo[4], ativo=novo[5], created_at=novo[6], updated_at=novo[7]
#     )


# @app.post("/parametros_ia/{id}/set_default")
# def setar_pacote_default(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("UPDATE parametros_ia SET is_default = FALSE WHERE id <> %s", (id,))
#     cur.execute("UPDATE parametros_ia SET is_default = TRUE WHERE id = %s", (id,))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": "Pacote definido como padrão"}


# # ----------- Vincular pacote de parâmetros ao ativo -----------
# @app.put("/ativos/{simbolo}/parametros_ia")
# def vincular_pacote_ativo(simbolo: str, body: VincularPacoteAtivoInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         UPDATE ativos_configurados
#         SET parametros_ia_id = %s
#         WHERE simbolo = %s
#     """, (body.parametros_ia_id, simbolo.upper()))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": f"Ativo {simbolo.upper()} vinculado ao pacote {body.parametros_ia_id}"}


# @app.post("/ativos/remover")
# def remover_ativo(req: AtivoRemover, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("DELETE FROM ativos_configurados WHERE simbolo = %s", (req.simbolo,))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": f"Ativo {req.simbolo} removido"}


# # ---------------- PnL diário ----------------
# @app.get("/pnl/diario")
# def pnl_diario(
#     nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)
# ):
#     conn = conectar()
#     cur = conn.cursor()
#     if nome_robo:
#         cur.execute("""
#             SELECT DATE(timestamp) AS data, SUM(lucro) AS pnl
#             FROM resultados
#             WHERE nome_robo = %s
#             GROUP BY DATE(timestamp)
#             ORDER BY data
#         """, (nome_robo,))
#     else:
#         cur.execute("""
#             SELECT DATE(timestamp) AS data, SUM(lucro) AS pnl
#             FROM resultados
#             GROUP BY DATE(timestamp)
#             ORDER BY data
#         """)
#     dados = cur.fetchall()
#     conn.close()
#     return [{"data": d[0].isoformat(), "pnl": float(d[1])} for d in dados if d[1] is not None]


# # ---------------- Parâmetros antigos (compatibilidade) ----------------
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


# # --------------- CRUD DE ROBÔS ---------------
# @app.get("/robos", response_model=List[Robo])
# def listar_robos(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT id, nome, descricao, ativo, criado_em, atualizado_em
#         FROM robos
#         ORDER BY nome
#     """)
#     rows = cur.fetchall()
#     conn.close()
#     return [
#         Robo(
#             id=r[0],
#             nome=r[1],
#             descricao=r[2],
#             ativo=r[3],
#             criado_em=r[4],
#             atualizado_em=r[5]
#         ) for r in rows
#     ]


# @app.post("/robos", response_model=Robo)
# def criar_robo(input: RoboInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         INSERT INTO robos (nome, descricao, ativo)
#         VALUES (%s, %s, %s)
#         ON CONFLICT (nome) DO UPDATE 
#           SET descricao = EXCLUDED.descricao, ativo = EXCLUDED.ativo, atualizado_em = NOW()
#         RETURNING id, nome, descricao, ativo, criado_em, atualizado_em
#     """, (input.nome, input.descricao, input.ativo))
#     row = cur.fetchone()
#     conn.commit()
#     conn.close()
#     return Robo(
#         id=row[0], nome=row[1], descricao=row[2], ativo=row[3],
#         criado_em=row[4], atualizado_em=row[5]
#     )


# @app.put("/robos/{id}", response_model=Robo)
# def editar_robo(id: int, input: RoboInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         UPDATE robos
#         SET nome = %s, descricao = %s, ativo = %s, atualizado_em = NOW()
#         WHERE id = %s
#         RETURNING id, nome, descricao, ativo, criado_em, atualizado_em
#     """, (input.nome, input.descricao, input.ativo, id))
#     row = cur.fetchone()
#     conn.commit()
#     conn.close()
#     if not row:
#         raise HTTPException(status_code=404, detail="Robo não encontrado")
#     return Robo(
#         id=row[0], nome=row[1], descricao=row[2], ativo=row[3],
#         criado_em=row[4], atualizado_em=row[5]
#     )


# @app.delete("/robos/{id}")
# def deletar_robo(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("DELETE FROM robos WHERE id = %s", (id,))
#     affected = cur.rowcount
#     conn.commit()
#     conn.close()
#     if affected == 0:
#         raise HTTPException(status_code=404, detail="Robo não encontrado")
#     return {"status": "ok", "mensagem": "Robo removido"}


# import sys
# import os
# from datetime import datetime, timedelta
# from fastapi import FastAPI, Depends, HTTPException, Query
# from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
# from fastapi.middleware.cors import CORSMiddleware
# from jose import jwt
# from typing import List, Optional
# from pydantic import BaseModel
# import json

# from models import Ordem
# from database.db import conectar

# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

# app = FastAPI()

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=False,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
# SECRET_KEY = "minhachavejwt"
# ALGORITHM = "HS256"

# NOME_ROBO_DEFAULT = "robodaytrade"

# def to_json_str(data):
#     if isinstance(data, str):
#         return data
#     return json.dumps(data)

# def to_json_obj(data):
#     if isinstance(data, dict):
#         return data
#     try:
#         return json.loads(data)
#     except Exception:
#         return {}

# # --- MODELOS ---

# class Ordem(BaseModel):
#     ativo: str
#     tipo: str
#     preco: float
#     timestamp: str
#     nome_robo: Optional[str] = NOME_ROBO_DEFAULT

# class AtivoConfig(BaseModel):
#     simbolo: str
#     valor_ponto: float
#     limite_lucro: float
#     limite_perda: float
#     parametros_ia_id: Optional[int] = None
#     pacote_nome: Optional[str] = None

# class ParamsIA(BaseModel):
#     features: dict
#     filters: dict
#     inference: dict

# class PacoteParametrosIA(BaseModel):
#     id: Optional[int]
#     nome: str
#     descricao: Optional[str] = None
#     params: dict
#     is_default: bool = False
#     ativo: bool = True
#     created_at: Optional[datetime] = None
#     updated_at: Optional[datetime] = None

# class PacoteParametrosIAInput(BaseModel):
#     nome: str
#     descricao: Optional[str] = None
#     params: dict
#     is_default: bool = False
#     ativo: bool = True

# class VincularPacoteAtivoInput(BaseModel):
#     simbolo: str
#     parametros_ia_id: int

# class AtivoRemover(BaseModel):
#     simbolo: str

# # 🔐 JWT Token
# def criar_token(usuario: str):
#     exp = datetime.utcnow() + timedelta(minutes=10)
#     return jwt.encode({"sub": usuario, "exp": exp}, SECRET_KEY, algorithm=ALGORITHM)

# @app.post("/token")
# def login(form_data: OAuth2PasswordRequestForm = Depends()):
#     return {"access_token": criar_token(form_data.username), "token_type": "bearer"}

# # 💰 Último saldo (opcional: por robô, se desejar salvar saldo segmentado)
# @app.get("/saldo")
# def saldo(nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT valor FROM saldo ORDER BY atualizado_em DESC LIMIT 1")
#     resultado = cur.fetchone()
#     conn.close()
#     return {"saldo": resultado[0] if resultado else 0.0}

# # 📈 PnL do dia
# @app.get("/pnl")
# def pnl(nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT SUM(lucro) FROM resultados
#         WHERE DATE(timestamp) = CURRENT_DATE AND (nome_robo = %s OR %s IS NULL)
#     """, (nome_robo, nome_robo))
#     resultado = cur.fetchone()
#     conn.close()
#     return {"pnl": round(resultado[0], 2) if resultado[0] else 0.0}

# # 📃 Ordens
# @app.get("/ordens", response_model=List[Ordem])
# def listar_ordens(
#     nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)
# ):
#     conn = conectar()
#     cur = conn.cursor()
#     if nome_robo:
#         cur.execute(
#             "SELECT ativo, tipo, preco, timestamp, nome_robo FROM ordens WHERE nome_robo = %s ORDER BY timestamp DESC",
#             (nome_robo,)
#         )
#     else:
#         cur.execute(
#             "SELECT ativo, tipo, preco, timestamp, nome_robo FROM ordens ORDER BY timestamp DESC"
#         )
#     rows = cur.fetchall()
#     conn.close()
#     return [
#         {"ativo": r[0], "tipo": r[1], "preco": r[2], "timestamp": r[3].isoformat(), "nome_robo": r[4]}
#         for r in rows
#     ]

# # 🎯 Ativos
# @app.get("/ativos", response_model=List[AtivoConfig])
# def listar_ativos(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT a.simbolo, a.valor_ponto, a.limite_lucro, a.limite_perda, a.parametros_ia_id, p.nome
#         FROM ativos_configurados a
#         LEFT JOIN parametros_ia p ON a.parametros_ia_id = p.id
#     """)
#     rows = cur.fetchall()
#     conn.close()
#     return [
#         AtivoConfig(
#             simbolo=r[0],
#             valor_ponto=r[1],
#             limite_lucro=r[2],
#             limite_perda=r[3],
#             parametros_ia_id=r[4],
#             pacote_nome=r[5]
#         )
#         for r in rows
#     ]

# @app.post("/ativos")
# def setar_ativos(configs: List[AtivoConfig], _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     for cfg in configs:
#         cur.execute("""
#             INSERT INTO ativos_configurados (simbolo, valor_ponto, limite_lucro, limite_perda, parametros_ia_id)
#             VALUES (%s, %s, %s, %s, %s)
#             ON CONFLICT (simbolo) DO UPDATE
#             SET valor_ponto = EXCLUDED.valor_ponto,
#                 limite_lucro = EXCLUDED.limite_lucro,
#                 limite_perda = EXCLUDED.limite_perda,
#                 parametros_ia_id = EXCLUDED.parametros_ia_id
#         """, (cfg.simbolo.upper(), cfg.valor_ponto, cfg.limite_lucro, cfg.limite_perda, cfg.parametros_ia_id))
#     conn.commit()
#     conn.close()
#     return {"status": "ok"}

# # ---------------- CRUD DE PACOTES DE PARÂMETROS IA ----------------

# @app.get("/parametros_ia", response_model=List[PacoteParametrosIA])
# def listar_parametros_ia(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT id, nome, descricao, params, is_default, ativo, created_at, updated_at
#         FROM parametros_ia
#         ORDER BY is_default DESC, nome ASC
#     """)
#     pacotes = []
#     for row in cur.fetchall():
#         params_obj = to_json_obj(row[3])
#         pacotes.append(PacoteParametrosIA(
#             id=row[0], nome=row[1], descricao=row[2], params=params_obj,
#             is_default=row[4], ativo=row[5], created_at=row[6], updated_at=row[7]
#         ))
#     conn.close()
#     return pacotes

# @app.get("/parametros_ia/{id}", response_model=PacoteParametrosIA)
# def obter_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT id, nome, descricao, params, is_default, ativo, created_at, updated_at
#         FROM parametros_ia WHERE id = %s
#     """, (id,))
#     row = cur.fetchone()
#     conn.close()
#     if row:
#         params_obj = to_json_obj(row[3])
#         return PacoteParametrosIA(
#             id=row[0], nome=row[1], descricao=row[2], params=params_obj,
#             is_default=row[4], ativo=row[5], created_at=row[6], updated_at=row[7]
#         )
#     raise HTTPException(status_code=404, detail="Pacote não encontrado")

# @app.post("/parametros_ia", response_model=PacoteParametrosIA)
# def criar_pacote_parametros_ia(pacote: PacoteParametrosIAInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     if pacote.is_default:
#         cur.execute("UPDATE parametros_ia SET is_default = FALSE")
#     params_db = to_json_str(pacote.params)
#     cur.execute("""
#         INSERT INTO parametros_ia (nome, descricao, params, is_default, ativo)
#         VALUES (%s, %s, %s, %s, %s)
#         RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
#     """, (
#         pacote.nome,
#         pacote.descricao,
#         params_db,
#         pacote.is_default,
#         pacote.ativo
#     ))
#     novo = cur.fetchone()
#     conn.commit()
#     conn.close()
#     params_obj = to_json_obj(novo[3])
#     return PacoteParametrosIA(
#         id=novo[0], nome=novo[1], descricao=novo[2], params=params_obj,
#         is_default=novo[4], ativo=novo[5], created_at=novo[6], updated_at=novo[7]
#     )

# @app.put("/parametros_ia/{id}", response_model=PacoteParametrosIA)
# def editar_pacote_parametros_ia(id: int, pacote: PacoteParametrosIAInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     if pacote.is_default:
#         cur.execute("UPDATE parametros_ia SET is_default = FALSE WHERE id <> %s", (id,))
#     params_db = to_json_str(pacote.params)
#     cur.execute("""
#         UPDATE parametros_ia
#         SET nome = %s, descricao = %s, params = %s, is_default = %s, ativo = %s, updated_at = NOW()
#         WHERE id = %s
#         RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
#     """, (
#         pacote.nome,
#         pacote.descricao,
#         params_db,
#         pacote.is_default,
#         pacote.ativo,
#         id
#     ))
#     editado = cur.fetchone()
#     conn.commit()
#     conn.close()
#     if editado:
#         params_obj = to_json_obj(editado[3])
#         return PacoteParametrosIA(
#             id=editado[0], nome=editado[1], descricao=editado[2], params=params_obj,
#             is_default=editado[4], ativo=editado[5], created_at=editado[6], updated_at=editado[7]
#         )
#     raise HTTPException(status_code=404, detail="Pacote não encontrado")

# @app.delete("/parametros_ia/{id}")
# def deletar_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("DELETE FROM parametros_ia WHERE id = %s", (id,))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": "Pacote removido"}

# @app.post("/parametros_ia/{id}/duplicar", response_model=PacoteParametrosIA)
# def duplicar_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT nome, descricao, params, is_default, ativo FROM parametros_ia WHERE id = %s", (id,))
#     row = cur.fetchone()
#     if not row:
#         conn.close()
#         raise HTTPException(status_code=404, detail="Pacote não encontrado")
#     novo_nome = row[0] + " (Cópia)"
#     params_db = to_json_str(row[2])
#     cur.execute("""
#         INSERT INTO parametros_ia (nome, descricao, params, is_default, ativo)
#         VALUES (%s, %s, %s, FALSE, %s)
#         RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
#     """, (
#         novo_nome,
#         row[1],
#         params_db,
#         row[4]
#     ))
#     novo = cur.fetchone()
#     conn.commit()
#     conn.close()
#     params_obj = to_json_obj(novo[3])
#     return PacoteParametrosIA(
#         id=novo[0], nome=novo[1], descricao=novo[2], params=params_obj,
#         is_default=novo[4], ativo=novo[5], created_at=novo[6], updated_at=novo[7]
#     )

# @app.post("/parametros_ia/{id}/set_default")
# def setar_pacote_default(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("UPDATE parametros_ia SET is_default = FALSE WHERE id <> %s", (id,))
#     cur.execute("UPDATE parametros_ia SET is_default = TRUE WHERE id = %s", (id,))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": "Pacote definido como padrão"}

# # ----------- Vincular pacote de parâmetros ao ativo -----------
# @app.put("/ativos/{simbolo}/parametros_ia")
# def vincular_pacote_ativo(simbolo: str, body: VincularPacoteAtivoInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         UPDATE ativos_configurados
#         SET parametros_ia_id = %s
#         WHERE simbolo = %s
#     """, (body.parametros_ia_id, simbolo.upper()))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": f"Ativo {simbolo.upper()} vinculado ao pacote {body.parametros_ia_id}"}

# @app.post("/ativos/remover")
# def remover_ativo(req: AtivoRemover, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("DELETE FROM ativos_configurados WHERE simbolo = %s", (req.simbolo,))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": f"Ativo {req.simbolo} removido"}

# # 📅 Lucro/Prejuízo por dia para o calendário
# @app.get("/pnl/diario")
# def pnl_diario(
#     nome_robo: Optional[str] = Query(NOME_ROBO_DEFAULT), _: str = Depends(oauth2_scheme)
# ):
#     conn = conectar()
#     cur = conn.cursor()
#     if nome_robo:
#         cur.execute("""
#             SELECT DATE(timestamp) AS data, SUM(lucro) AS pnl
#             FROM resultados
#             WHERE nome_robo = %s
#             GROUP BY DATE(timestamp)
#             ORDER BY data
#         """, (nome_robo,))
#     else:
#         cur.execute("""
#             SELECT DATE(timestamp) AS data, SUM(lucro) AS pnl
#             FROM resultados
#             GROUP BY DATE(timestamp)
#             ORDER BY data
#         """)
#     dados = cur.fetchall()
#     conn.close()
#     return [{"data": d[0].isoformat(), "pnl": float(d[1])} for d in dados if d[1] is not None]

# # ---------------- Parâmetros antigos (compatibilidade) ----------------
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


# import sys
# import os
# from datetime import datetime, timedelta
# from fastapi import FastAPI, Depends, HTTPException
# from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
# from fastapi.middleware.cors import CORSMiddleware
# from jose import jwt
# from typing import List, Optional
# from pydantic import BaseModel
# import json

# from models import Ordem
# from database.db import conectar

# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'web_interface', 'backend')))

# app = FastAPI()

# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],
#     allow_credentials=False,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
# SECRET_KEY = "minhachavejwt"
# ALGORITHM = "HS256"

# # --- Funções utilitárias para serialização robusta ---

# def to_json_str(data):
#     if isinstance(data, str):
#         return data
#     return json.dumps(data)

# def to_json_obj(data):
#     if isinstance(data, dict):
#         return data
#     try:
#         return json.loads(data)
#     except Exception:
#         return {}

# # ---------------- NOVO: MODELOS PARA PACOTES DE PARÂMETROS IA ----------------
# class ParamsIA(BaseModel):
#     features: dict
#     filters: dict
#     inference: dict

# class PacoteParametrosIA(BaseModel):
#     id: Optional[int]
#     nome: str
#     descricao: Optional[str] = None
#     params: dict
#     is_default: bool = False
#     ativo: bool = True
#     created_at: Optional[datetime] = None
#     updated_at: Optional[datetime] = None

# class PacoteParametrosIAInput(BaseModel):
#     nome: str
#     descricao: Optional[str] = None
#     params: dict
#     is_default: bool = False
#     ativo: bool = True

# class VincularPacoteAtivoInput(BaseModel):
#     simbolo: str
#     parametros_ia_id: int

# # ---------------- FIM MODELOS ----------------

# class AtivoRemover(BaseModel):
#     simbolo: str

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
# class AtivoConfig(BaseModel):
#     simbolo: str
#     valor_ponto: float
#     limite_lucro: float
#     limite_perda: float
#     parametros_ia_id: Optional[int] = None
#     pacote_nome: Optional[str] = None  # Nome do pacote de parâmetros vinculado (para exibir na UI)

# @app.get("/ativos", response_model=List[AtivoConfig])
# def listar_ativos(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT a.simbolo, a.valor_ponto, a.limite_lucro, a.limite_perda, a.parametros_ia_id, p.nome
#         FROM ativos_configurados a
#         LEFT JOIN parametros_ia p ON a.parametros_ia_id = p.id
#     """)
#     rows = cur.fetchall()
#     conn.close()
#     return [
#         AtivoConfig(
#             simbolo=r[0],
#             valor_ponto=r[1],
#             limite_lucro=r[2],
#             limite_perda=r[3],
#             parametros_ia_id=r[4],
#             pacote_nome=r[5]
#         )
#         for r in rows
#     ]

# @app.post("/ativos")
# def setar_ativos(configs: List[AtivoConfig], _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     for cfg in configs:
#         cur.execute("""
#             INSERT INTO ativos_configurados (simbolo, valor_ponto, limite_lucro, limite_perda, parametros_ia_id)
#             VALUES (%s, %s, %s, %s, %s)
#             ON CONFLICT (simbolo) DO UPDATE
#             SET valor_ponto = EXCLUDED.valor_ponto,
#                 limite_lucro = EXCLUDED.limite_lucro,
#                 limite_perda = EXCLUDED.limite_perda,
#                 parametros_ia_id = EXCLUDED.parametros_ia_id
#         """, (cfg.simbolo.upper(), cfg.valor_ponto, cfg.limite_lucro, cfg.limite_perda, cfg.parametros_ia_id))
#     conn.commit()
#     conn.close()
#     return {"status": "ok"}

# # -------------- NOVO: CRUD DE PACOTES DE PARÂMETROS IA -------------------

# @app.get("/parametros_ia", response_model=List[PacoteParametrosIA])
# def listar_parametros_ia(_: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT id, nome, descricao, params, is_default, ativo, created_at, updated_at
#         FROM parametros_ia
#         ORDER BY is_default DESC, nome ASC
#     """)
#     pacotes = []
#     for row in cur.fetchall():
#         params_obj = to_json_obj(row[3])
#         pacotes.append(PacoteParametrosIA(
#             id=row[0], nome=row[1], descricao=row[2], params=params_obj,
#             is_default=row[4], ativo=row[5], created_at=row[6], updated_at=row[7]
#         ))
#     conn.close()
#     return pacotes

# @app.get("/parametros_ia/{id}", response_model=PacoteParametrosIA)
# def obter_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         SELECT id, nome, descricao, params, is_default, ativo, created_at, updated_at
#         FROM parametros_ia WHERE id = %s
#     """, (id,))
#     row = cur.fetchone()
#     conn.close()
#     if row:
#         params_obj = to_json_obj(row[3])
#         return PacoteParametrosIA(
#             id=row[0], nome=row[1], descricao=row[2], params=params_obj,
#             is_default=row[4], ativo=row[5], created_at=row[6], updated_at=row[7]
#         )
#     raise HTTPException(status_code=404, detail="Pacote não encontrado")

# @app.post("/parametros_ia", response_model=PacoteParametrosIA)
# def criar_pacote_parametros_ia(pacote: PacoteParametrosIAInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     if pacote.is_default:
#         cur.execute("UPDATE parametros_ia SET is_default = FALSE")
#     params_db = to_json_str(pacote.params)
#     cur.execute("""
#         INSERT INTO parametros_ia (nome, descricao, params, is_default, ativo)
#         VALUES (%s, %s, %s, %s, %s)
#         RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
#     """, (
#         pacote.nome,
#         pacote.descricao,
#         params_db,
#         pacote.is_default,
#         pacote.ativo
#     ))
#     novo = cur.fetchone()
#     conn.commit()
#     conn.close()
#     params_obj = to_json_obj(novo[3])
#     return PacoteParametrosIA(
#         id=novo[0], nome=novo[1], descricao=novo[2], params=params_obj,
#         is_default=novo[4], ativo=novo[5], created_at=novo[6], updated_at=novo[7]
#     )

# @app.put("/parametros_ia/{id}", response_model=PacoteParametrosIA)
# def editar_pacote_parametros_ia(id: int, pacote: PacoteParametrosIAInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     if pacote.is_default:
#         cur.execute("UPDATE parametros_ia SET is_default = FALSE WHERE id <> %s", (id,))
#     params_db = to_json_str(pacote.params)
#     cur.execute("""
#         UPDATE parametros_ia
#         SET nome = %s, descricao = %s, params = %s, is_default = %s, ativo = %s, updated_at = NOW()
#         WHERE id = %s
#         RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
#     """, (
#         pacote.nome,
#         pacote.descricao,
#         params_db,
#         pacote.is_default,
#         pacote.ativo,
#         id
#     ))
#     editado = cur.fetchone()
#     conn.commit()
#     conn.close()
#     if editado:
#         params_obj = to_json_obj(editado[3])
#         return PacoteParametrosIA(
#             id=editado[0], nome=editado[1], descricao=editado[2], params=params_obj,
#             is_default=editado[4], ativo=editado[5], created_at=editado[6], updated_at=editado[7]
#         )
#     raise HTTPException(status_code=404, detail="Pacote não encontrado")

# @app.delete("/parametros_ia/{id}")
# def deletar_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("DELETE FROM parametros_ia WHERE id = %s", (id,))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": "Pacote removido"}

# @app.post("/parametros_ia/{id}/duplicar", response_model=PacoteParametrosIA)
# def duplicar_pacote_parametros_ia(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("SELECT nome, descricao, params, is_default, ativo FROM parametros_ia WHERE id = %s", (id,))
#     row = cur.fetchone()
#     if not row:
#         conn.close()
#         raise HTTPException(status_code=404, detail="Pacote não encontrado")
#     novo_nome = row[0] + " (Cópia)"
#     params_db = to_json_str(row[2])
#     cur.execute("""
#         INSERT INTO parametros_ia (nome, descricao, params, is_default, ativo)
#         VALUES (%s, %s, %s, FALSE, %s)
#         RETURNING id, nome, descricao, params, is_default, ativo, created_at, updated_at
#     """, (
#         novo_nome,
#         row[1],
#         params_db,
#         row[4]
#     ))
#     novo = cur.fetchone()
#     conn.commit()
#     conn.close()
#     params_obj = to_json_obj(novo[3])
#     return PacoteParametrosIA(
#         id=novo[0], nome=novo[1], descricao=novo[2], params=params_obj,
#         is_default=novo[4], ativo=novo[5], created_at=novo[6], updated_at=novo[7]
#     )

# @app.post("/parametros_ia/{id}/set_default")
# def setar_pacote_default(id: int, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("UPDATE parametros_ia SET is_default = FALSE WHERE id <> %s", (id,))
#     cur.execute("UPDATE parametros_ia SET is_default = TRUE WHERE id = %s", (id,))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": "Pacote definido como padrão"}

# # -------------- VINCULAR PACOTE DE PARÂMETROS AO ATIVO -------------------

# @app.put("/ativos/{simbolo}/parametros_ia")
# def vincular_pacote_ativo(simbolo: str, body: VincularPacoteAtivoInput, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("""
#         UPDATE ativos_configurados
#         SET parametros_ia_id = %s
#         WHERE simbolo = %s
#     """, (body.parametros_ia_id, simbolo.upper()))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": f"Ativo {simbolo.upper()} vinculado ao pacote {body.parametros_ia_id}"}

# # -------------------------------------------------------------------------

# @app.post("/ativos/remover")
# def remover_ativo(req: AtivoRemover, _: str = Depends(oauth2_scheme)):
#     conn = conectar()
#     cur = conn.cursor()
#     cur.execute("DELETE FROM ativos_configurados WHERE simbolo = %s", (req.simbolo,))
#     conn.commit()
#     conn.close()
#     return {"status": "ok", "mensagem": f"Ativo {req.simbolo} removido"}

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

# # ---------------- OBSOLETO: Parâmetros antigos (mantenha para compatibilidade) ----------------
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