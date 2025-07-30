
# 🤖 Robô de Trade com IA (LightGBM) + MetaTrader 5

Projeto completo com:

- Robô Python com IA e integração com MT5  
- Coleta de dados históricos direto do MT5 (últimos 6 meses)  
- IA com LightGBM para previsão de entrada (compra/venda)  
- Banco PostgreSQL para armazenar candles, ordens, saldo  
- Interface Web com login, painel e configuração de ativos  
- Backend FastAPI com autenticação JWT  
- Docker Compose para orquestrar frontend, backend e banco  

---

## ▶️ Execução

### 1. Subir containers com Docker

```bash
docker compose up --build
```

- Interface Web: http://localhost:5173  
- Backend API: http://localhost:8000  

### 2. Executar robô no PC com MetaTrader 5

```bash
python robot_trader/main.py
```

---

## 📦 Estrutura

```
ia_trader_sem_socket/
├── docker-compose.yml
├── README.md
├── robot_trader/                  # Código do robô (IA, MT5, banco)
│   ├── main.py
│   ├── mt5_interface.py
│   ├── coletar_e_salvar_candles.py
│   ├── ia/
│   │   ├── lightgbm_model.py
│   │   └── treinar_lightgbm.py
│   └── database/
│       ├── db.py
│       └── atualizar_tabelas.py
├── web_interface/
│   ├── backend/                   # API FastAPI
│   │   ├── main.py
│   │   ├── models.py
│   │   └── Dockerfile
│   └── frontend/                  # React + Vite
│       ├── index.html
│       ├── package.json
│       ├── Dockerfile
│       └── src/
│           ├── App.jsx
│           ├── Login.jsx
│           ├── Painel.jsx
│           ├── Ativos.jsx
│           ├── api.js
│           └── main.jsx
```
