from pydantic import BaseModel
from typing import List

class Ordem(BaseModel):
    ativo: str
    tipo: str
    preco: float
    timestamp: str
    nome_robo: str = "default"

class AtivoConfig(BaseModel):
    simbolos: List[str]
