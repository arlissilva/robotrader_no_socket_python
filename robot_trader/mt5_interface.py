import MetaTrader5 as mt5
import time

ATIVO = "WINQ25"
LOTE = 1.0
DESVIO = 20

def inicializar_mt5():
    if not mt5.initialize():
        raise Exception(f"❌ Erro ao iniciar MT5: {mt5.last_error()}")
    else:
        print("✅ MT5 inicializado com sucesso.")

def obter_preco_atual(ativo=ATIVO):
    if not mt5.initialize():
        print("⚠️ MT5 não estava inicializado. Tentando iniciar...")
        if not mt5.initialize():
            print(f"❌ Falha ao iniciar MT5: {mt5.last_error()}")
            return None

    info = mt5.symbol_info(ativo)
    if info is None:
        print(f"⚠️ Não foi possível obter informações do ativo {ativo}.")
        return None

    if not info.visible:
        print(f"🛠️ Ativo {ativo} não está visível. Tornando visível...")
        mt5.symbol_select(ativo, True)

    for tentativa in range(3):
        tick = mt5.symbol_info_tick(ativo)
        print(f"📡 Tentativa {tentativa + 1} - Tick retornado: {tick}")
        if tick:
            preco = tick.ask if tick.ask > 0 else tick.bid
            if preco > 0:
                return preco
            else:
                print(f"⚠️ Preço inválido retornado: {preco}")
        else:
            print("⚠️ Tick não disponível. Aguardando nova tentativa...")
        time.sleep(1)

    preco_info = info.ask if info.ask > 0 else info.bid
    if preco_info > 0:
        print(f"📉 Usando preço do symbol_info após falha nos ticks: {preco_info}")
        return preco_info

    print(f"❌ Nenhum preço válido encontrado para {ativo}.")
    return None

def enviar_ordem_compra(volume=LOTE):
    preco = obter_preco_atual()
    if preco is None:
        print("⚠️ Preço de compra indisponível.")
        return False

    ordem = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": ATIVO,
        "volume": volume,
        "type": mt5.ORDER_TYPE_BUY,
        "price": preco,
        "deviation": DESVIO,
        "magic": 123456,
        "comment": "IA Compra",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    resultado = mt5.order_send(ordem)

    if resultado.retcode != mt5.TRADE_RETCODE_DONE:
        print(f"❌ Falha ao enviar ordem de COMPRA: retcode={resultado.retcode}")
        print(f"📄 Detalhes do erro: {resultado}")
        return False
    else:
        print(f"✅ Ordem de COMPRA enviada com sucesso! Volume: {volume}")
        print(f"📄 Detalhes: {resultado}")
        return True

def enviar_ordem_venda(volume=LOTE):
    preco = obter_preco_atual()
    if preco is None:
        print("⚠️ Preço de venda indisponível.")
        return False

    ordem = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": ATIVO,
        "volume": volume,
        "type": mt5.ORDER_TYPE_SELL,
        "price": preco,
        "deviation": DESVIO,
        "magic": 123456,
        "comment": "IA Venda",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    resultado = mt5.order_send(ordem)

    if resultado.retcode != mt5.TRADE_RETCODE_DONE:
        print(f"❌ Falha ao enviar ordem de VENDA: retcode={resultado.retcode}")
        print(f"📄 Detalhes do erro: {resultado}")
        return False
    else:
        print(f"✅ Ordem de VENDA enviada com sucesso! Volume: {volume}")
        print(f"📄 Detalhes: {resultado}")
        return True


# import MetaTrader5 as mt5
# import time

# ATIVO = "WINQ25"
# LOTE = 1.0
# DESVIO = 20

# def inicializar_mt5():
#     if not mt5.initialize():
#         raise Exception(f"❌ Erro ao iniciar MT5: {mt5.last_error()}")
#     else:
#         print("✅ MT5 inicializado com sucesso.")

# def obter_preco_atual(ativo=ATIVO):
#     # 🔄 Garante que o MT5 esteja ativo
#     if not mt5.initialize():
#         print("⚠️ MT5 não estava inicializado. Tentando iniciar...")
#         if not mt5.initialize():
#             print(f"❌ Falha ao iniciar MT5: {mt5.last_error()}")
#             return None

#     # ℹ️ Obtém informações do ativo
#     info = mt5.symbol_info(ativo)
#     if info is None:
#         print(f"⚠️ Não foi possível obter informações do ativo {ativo}.")
#         return None

#     # 👁️ Garante visibilidade do ativo
#     if not info.visible:
#         print(f"🛠️ Ativo {ativo} não está visível. Tornando visível...")
#         mt5.symbol_select(ativo, True)

#     # 📈 Tenta obter preço pelo tick
#     for tentativa in range(3):
#         tick = mt5.symbol_info_tick(ativo)
#         print(f"📡 Tentativa {tentativa + 1} - Tick retornado: {tick}")
#         if tick:
#             preco = tick.ask if tick.ask > 0 else tick.bid
#             if preco > 0:
#                 return preco
#             else:
#                 print(f"⚠️ Preço inválido retornado: {preco}")
#         else:
#             print("⚠️ Tick não disponível. Aguardando nova tentativa...")
#         time.sleep(1)

#     # 🛟 Fallback: usa preço do symbol_info
#     preco_info = info.ask if info.ask > 0 else info.bid
#     if preco_info > 0:
#         print(f"📉 Usando preço do symbol_info após falha nos ticks: {preco_info}")
#         return preco_info

#     print(f"❌ Nenhum preço válido encontrado para {ativo}.")
#     return None

# def enviar_ordem_compra():
#     preco = obter_preco_atual()
#     if preco is None:
#         print("⚠️ Preço de compra indisponível.")
#         return False

#     ordem = {
#         "action": mt5.TRADE_ACTION_DEAL,
#         "symbol": ATIVO,
#         "volume": LOTE,
#         "type": mt5.ORDER_TYPE_BUY,
#         "price": preco,
#         "deviation": DESVIO,
#         "magic": 123456,
#         "comment": "IA Compra",
#         "type_time": mt5.ORDER_TIME_GTC,
#         "type_filling": mt5.ORDER_FILLING_IOC,
#     }

#     resultado = mt5.order_send(ordem)

#     if resultado.retcode != mt5.TRADE_RETCODE_DONE:
#         print(f"❌ Falha ao enviar ordem de COMPRA: retcode={resultado.retcode}")
#         print(f"📄 Detalhes do erro: {resultado}")
#         return False
#     else:
#         print("✅ Ordem de COMPRA enviada com sucesso!")
#         print(f"📄 Detalhes: {resultado}")
#         return True

# def enviar_ordem_venda():
#     preco = obter_preco_atual()
#     if preco is None:
#         print("⚠️ Preço de venda indisponível.")
#         return False

#     ordem = {
#         "action": mt5.TRADE_ACTION_DEAL,
#         "symbol": ATIVO,
#         "volume": LOTE,
#         "type": mt5.ORDER_TYPE_SELL,
#         "price": preco,
#         "deviation": DESVIO,
#         "magic": 123456,
#         "comment": "IA Venda",
#         "type_time": mt5.ORDER_TIME_GTC,
#         "type_filling": mt5.ORDER_FILLING_IOC,
#     }

#     resultado = mt5.order_send(ordem)

#     if resultado.retcode != mt5.TRADE_RETCODE_DONE:
#         print(f"❌ Falha ao enviar ordem de VENDA: retcode={resultado.retcode}")
#         print(f"📄 Detalhes do erro: {resultado}")
#         return False
#     else:
#         print("✅ Ordem de VENDA enviada com sucesso!")
#         print(f"📄 Detalhes: {resultado}")
#         return True