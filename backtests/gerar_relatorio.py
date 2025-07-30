from datetime import datetime
from collections import defaultdict

def gerar_relatorio_html(resultados, caminho_html="relatorio_otimizador.html"):
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Identifica a melhor por acerto e por lucro
    melhor_por_acerto = max(resultados, key=lambda x: x[2])  # x[2] = taxa_acerto
    melhor_por_lucro = max(resultados, key=lambda x: x[3])   # x[3] = lucro_total

    # Agrega lucros por dia
    dias = defaultdict(float)
    for r in resultados:
        if isinstance(r[-1], dict):  # lucro_por_dia deve ser um dicionário
            for data, lucro in r[-1].items():
                dias[data] += lucro

    linhas = "\n".join(
        f"<tr><td>{data}</td><td>{lucro:.2f}</td></tr>"
        for data, lucro in sorted(dias.items())
    )

    with open(caminho_html, "w", encoding="utf-8") as f:
        f.write(f"""
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Relatório de Otimização</title>
            <style>
                body {{ font-family: Arial, sans-serif; background-color: #f9f9f9; color: #333; }}
                table {{ border-collapse: collapse; width: 60%; margin-top: 20px; }}
                th, td {{ border: 1px solid #ccc; padding: 8px; text-align: center; }}
                th {{ background-color: #eee; }}
            </style>
        </head>
        <body>
        <h1>📊 Relatório de Otimização</h1>
        <p><b>Gerado em:</b> {agora}</p>

        <h2>🏆 Melhor Configuração (Maior Acerto)</h2>
        <ul>
            <li><b>Limiar:</b> {melhor_por_acerto[0]}</li>
            <li><b>Filtros:</b> {melhor_por_acerto[1]}</li>
            <li><b>Taxa de Acerto:</b> {melhor_por_acerto[2]:.2f}%</li>
            <li><b>Lucro Total:</b> R$ {melhor_por_acerto[3]:.2f}</li>
        </ul>

        <h2>💰 Configuração com Maior Lucro Total</h2>
        <ul>
            <li><b>Limiar:</b> {melhor_por_lucro[0]}</li>
            <li><b>Filtros:</b> {melhor_por_lucro[1]}</li>
            <li><b>Lucro Total:</b> R$ {melhor_por_lucro[3]:.2f}</li>
            <li><b>Taxa de Acerto:</b> {melhor_por_lucro[2]:.2f}%</li>
        </ul>

        <h2>📅 Lucro / Prejuízo por Dia</h2>
        <p><b>Total de dias analisados:</b> {len(dias)}</p>
        <table>
            <tr><th>Data</th><th>Resultado (R$)</th></tr>
            {linhas}
        </table>

        </body>
        </html>
        """)
    print(f"\n📁 Relatório HTML salvo em: {caminho_html}")


# from datetime import datetime
# from collections import defaultdict

# def gerar_relatorio_html(resultados, caminho_html="relatorio_otimizador.html"):
#     agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

#     melhor_por_acerto = max(resultados, key=lambda x: x[3])
#     melhor_por_lucro = max(resultados, key=lambda x: x[4])

#     dias = defaultdict(float)
#     for r in resultados:
#         if hasattr(r[-1], "get"):  # resultado diário
#             for data, lucro in r[-1].items():
#                 dias[data] += lucro

#     linhas = "\n".join(f"<tr><td>{data}</td><td>{lucro:.2f}</td></tr>" for data, lucro in sorted(dias.items()))

#     with open(caminho_html, "w", encoding="utf-8") as f:
#         f.write(f"""
#         <html>
#         <head><meta charset="UTF-8"><title>Relatório de Otimização</title></head>
#         <body>
#         <h1>📊 Relatório de Otimização</h1>
#         <p>Gerado em: {agora}</p>

#         <h2>🏆 Melhor Configuração (Score com Acerto > 50%)</h2>
#         <ul>
#             <li><b>Limiar:</b> {melhor_por_acerto[1]}</li>
#             <li><b>Filtros:</b> {melhor_por_acerto[2]}</li>
#             <li><b>Taxa de Acerto:</b> {melhor_por_acerto[3]:.2f}%</li>
#             <li><b>Lucro Total:</b> R$ {melhor_por_acerto[4]:.2f}</li>
#         </ul>

#         <h2>💰 Configuração com Maior Lucro Total</h2>
#         <ul>
#             <li><b>Limiar:</b> {melhor_por_lucro[1]}</li>
#             <li><b>Filtros:</b> {melhor_por_lucro[2]}</li>
#             <li><b>Lucro Total:</b> R$ {melhor_por_lucro[4]:.2f}</li>
#             <li><b>Taxa de Acerto:</b> {melhor_por_lucro[3]:.2f}%</li>
#         </ul>

#         <h2>📅 Lucro/Prejuízo por Dia</h2>
#         <table border="1" cellspacing="0" cellpadding="5">
#             <tr><th>Data</th><th>Resultado (R$)</th></tr>
#             {linhas}
#         </table>

#         </body>
#         </html>
#         """)
#     print(f"\n📁 Relatório HTML salvo em: {caminho_html}")