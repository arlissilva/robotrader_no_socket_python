from pydantic import BaseModel
from typing import List

class Ordem(BaseModel):
    ativo: str
    tipo: str
    preco: float
    timestamp: str

class AtivoConfig(BaseModel):
    simbolos: List[str]
