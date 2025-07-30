import os
import sys
import numpy as np
from itertools import product
import matplotlib.pyplot as plt
from gerar_relatorio import gerar_relatorio_html

# Caminho para o backtest
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from executar_backtest import executar_backtest

# Limiares de confiança
LIMIARES = [round(x, 2) for x in np.arange(0.5, 0.91, 0.05)]

# Filtros com tendencia=True (apenas compra)
FILTROS = [
    {"tendencia": True, "horario": True, "volume": True, "pavio": True},
    {"tendencia": True, "horario": True, "volume": False, "pavio": True},
    {"tendencia": True, "horario": True, "volume": True, "pavio": False},
    {"tendencia": True, "horario": False, "volume": True, "pavio": True},
    {"tendencia": True, "horario": False, "volume": False, "pavio": False},
]

def plotar_resultados(resultados):
    limiares = [r[1] for r in resultados]
    lucros = [r[4] for r in resultados]
    acertos = [r[3] for r in resultados]

    # Gráfico: Lucro por limiar
    plt.figure(figsize=(10, 5))
    plt.bar(limiares, lucros, color='green')
    plt.xlabel("Limiar de Confiança")
    plt.ylabel("Lucro Total (R$)")
    plt.title("Lucro Total por Limiar")
    plt.grid(True)
    plt.tight_layout()
    plt.show()

    # Gráfico: Taxa de acerto por limiar
    plt.figure(figsize=(10, 5))
    plt.plot(limiares, acertos, marker='o', color='blue')
    plt.xlabel("Limiar de Confiança")
    plt.ylabel("Taxa de Acerto (%)")
    plt.title("Taxa de Acerto por Limiar")
    plt.grid(True)
    plt.tight_layout()
    plt.show()

def rodar_otimizacao():
    melhor_config = None
    melhor_score = float("-inf")
    resultados = []
    historico_por_config = []

    print("🚀 Iniciando otimização de backtest...\n")

    total_combinacoes = len(LIMIARES) * len(FILTROS)
    combinacao_atual = 1

    for limiar, filtros in product(LIMIARES, FILTROS):
        print(f"\n🔎 Testando combinação {combinacao_atual}/{total_combinacoes}")
        print(f" - Limiar: {limiar}")
        print(f" - Filtros: {filtros}")
        combinacao_atual += 1

        try:
            score, taxa_acerto, lucro_total, lucro_por_dia = executar_backtest(limiar=limiar, **filtros, verboso=False)
            resultados.append((score, limiar, filtros, taxa_acerto, lucro_total))
            historico_por_config.append((limiar, filtros, taxa_acerto, lucro_total, lucro_por_dia))

            print(f" ✅ Resultado: Lucro R$ {lucro_total:.2f} | Acerto: {taxa_acerto:.2f}%")

            if taxa_acerto > 50 and score > melhor_score:
                melhor_config = (limiar, filtros, taxa_acerto, lucro_total)
                melhor_score = score
                print(" 🏅 Nova melhor configuração!")

        except Exception as e:
            print(f"⚠️ Erro ao rodar configuração limiar={limiar}, filtros={filtros}: {e}")

    print("\n🎯 Otimização finalizada.")
    print(f"🔢 Total de combinações testadas: {len(resultados)}")

    if melhor_config:
        print("\n🏆 Melhor configuração com lucro e acerto > 50%:")
        print(f" - Limiar: {melhor_config[0]}")
        print(f" - Filtros: {melhor_config[1]}")
        print(f" - Taxa de acerto: {melhor_config[2]:.2f}%")
        print(f" - Lucro total: R$ {melhor_config[3]:.2f}")
    else:
        print("❌ Nenhuma configuração com taxa de acerto > 50% e lucro positivo foi encontrada.")

    if resultados:
        melhor_por_acerto = max(resultados, key=lambda x: x[3])
        print("\n📈 Configuração com maior taxa de acerto (mesmo com prejuízo):")
        print(f" - Limiar: {melhor_por_acerto[1]}")
        print(f" - Filtros: {melhor_por_acerto[2]}")
        print(f" - Taxa de acerto: {melhor_por_acerto[3]:.2f}%")
        print(f" - Lucro total: R$ {melhor_por_acerto[4]:.2f}")

        melhor_por_lucro = max(resultados, key=lambda x: x[4])
        print("\n💰 Configuração com maior lucro total:")
        print(f" - Limiar: {melhor_por_lucro[1]}")
        print(f" - Filtros: {melhor_por_lucro[2]}")
        print(f" - Lucro total: R$ {melhor_por_lucro[4]:.2f}")
        print(f" - Taxa de acerto: {melhor_por_lucro[3]:.2f}%")

        plotar_resultados(resultados)
        gerar_relatorio_html(historico_por_config)

if __name__ == "__main__":
    rodar_otimizacao()


# import os
# import sys
# import numpy as np
# from itertools import product
# import matplotlib.pyplot as plt
# from gerar_relatorio import gerar_relatorio_html

# # Caminho para o backtest
# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
# from executar_backtest import executar_backtest

# # Limiares de confiança
# LIMIARES = [round(x, 2) for x in np.arange(0.5, 0.91, 0.05)]

# # Filtros com tendencia=True (apenas compra)
# FILTROS = [
#     {"tendencia": True, "horario": True, "volume": True, "pavio": True},
#     {"tendencia": True, "horario": True, "volume": False, "pavio": True},
#     {"tendencia": True, "horario": True, "volume": True, "pavio": False},
#     {"tendencia": True, "horario": False, "volume": True, "pavio": True},
#     {"tendencia": True, "horario": False, "volume": False, "pavio": False},
# ]

# def plotar_resultados(resultados):
#     limiares = [r[1] for r in resultados]
#     lucros = [r[4] for r in resultados]
#     acertos = [r[3] for r in resultados]

#     # Gráfico: Lucro por limiar
#     plt.figure(figsize=(10, 5))
#     plt.bar(limiares, lucros, color='green')
#     plt.xlabel("Limiar de Confiança")
#     plt.ylabel("Lucro Total (R$)")
#     plt.title("Lucro Total por Limiar")
#     plt.grid(True)
#     plt.tight_layout()
#     plt.show()

#     # Gráfico: Taxa de acerto por limiar
#     plt.figure(figsize=(10, 5))
#     plt.plot(limiares, acertos, marker='o', color='blue')
#     plt.xlabel("Limiar de Confiança")
#     plt.ylabel("Taxa de Acerto (%)")
#     plt.title("Taxa de Acerto por Limiar")
#     plt.grid(True)
#     plt.tight_layout()
#     plt.show()

# def rodar_otimizacao():
#     melhor_config = None
#     melhor_score = float("-inf")
#     resultados = []

#     print("🚀 Iniciando otimização de backtest...\n")

#     total_combinacoes = len(LIMIARES) * len(FILTROS)
#     combinacao_atual = 1

#     for limiar, filtros in product(LIMIARES, FILTROS):
#         print(f"\n🔎 Testando combinação {combinacao_atual}/{total_combinacoes}")
#         print(f" - Limiar: {limiar}")
#         print(f" - Filtros: {filtros}")
#         combinacao_atual += 1

#         try:
#             score, taxa_acerto, lucro_total = executar_backtest(limiar=limiar, **filtros, verboso=False)
#             resultados.append((score, limiar, filtros, taxa_acerto, lucro_total))

#             print(f" ✅ Resultado: Lucro R$ {lucro_total:.2f} | Acerto: {taxa_acerto:.2f}%")

#             if taxa_acerto > 50 and score > melhor_score:
#                 melhor_config = (limiar, filtros, taxa_acerto, lucro_total)
#                 melhor_score = score
#                 print(" 🏅 Nova melhor configuração!")

#         except Exception as e:
#             print(f"⚠️ Erro ao rodar configuração limiar={limiar}, filtros={filtros}: {e}")

#     print("\n🎯 Otimização finalizada.")
#     print(f"🔢 Total de combinações testadas: {len(resultados)}")

#     if melhor_config:
#         print("\n🏆 Melhor configuração com lucro e acerto > 50%:")
#         print(f" - Limiar: {melhor_config[0]}")
#         print(f" - Filtros: {melhor_config[1]}")
#         print(f" - Taxa de acerto: {melhor_config[2]:.2f}%")
#         print(f" - Lucro total: R$ {melhor_config[3]:.2f}")
#     else:
#         print("❌ Nenhuma configuração com taxa de acerto > 50% e lucro positivo foi encontrada.")

#     # Encontrar a melhor taxa de acerto absoluta
#     if resultados:
#         melhor_por_acerto = max(resultados, key=lambda x: x[3])  # x[3] = taxa_acerto
#         print("\n📈 Configuração com maior taxa de acerto (mesmo com prejuízo):")
#         print(f" - Limiar: {melhor_por_acerto[1]}")
#         print(f" - Filtros: {melhor_por_acerto[2]}")
#         print(f" - Taxa de acerto: {melhor_por_acerto[3]:.2f}%")
#         print(f" - Lucro total: R$ {melhor_por_acerto[4]:.2f}")

#         # 💰 Maior lucro total
#         melhor_por_lucro = max(resultados, key=lambda x: x[4])  # x[4] = lucro_total
#         print("\n💰 Configuração com maior lucro total:")
#         print(f" - Limiar: {melhor_por_lucro[1]}")
#         print(f" - Filtros: {melhor_por_lucro[2]}")
#         print(f" - Lucro total: R$ {melhor_por_lucro[4]:.2f}")
#         print(f" - Taxa de acerto: {melhor_por_lucro[3]:.2f}%")

#     if resultados:
#         plotar_resultados(resultados)
#         gerar_relatorio_html(resultados)

# if __name__ == "__main__":
#     rodar_otimizacao()
