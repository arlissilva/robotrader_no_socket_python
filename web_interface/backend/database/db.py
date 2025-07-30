import psycopg2
import os
from dotenv import load_dotenv


load_dotenv()

def conectar():
    ambiente = os.getenv("ROBO_LOCAL", "false").lower()

    host = "localhost" if ambiente == "true" else "postgres"

    return psycopg2.connect(
        dbname="ia_trader",
        user="user",
        password="pass",
        host=host,
        port=5432
    )
