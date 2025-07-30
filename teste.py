import MetaTrader5 as mt5

mt5.initialize()
mt5.symbol_select("WINQ25", True)
info = mt5.symbol_info("WINQ25")
print(info)