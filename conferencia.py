"""
conferencia.py — Confere, sem a interface, se o módulo de modelo reproduz os
valores publicados no TCC (Seção 3.4) e a validação com 29 + 4 meses.

Uso:  python conferencia.py
"""
import sys

import modelo as m


def main() -> int:
    base, periodo = m.carregar_base()
    cfg = dict(m.CONFIG_ORIGINAL, **periodo)
    ctx = m.montar_contexto(base, cfg)
    e, tr = ctx["est"]["amostra"], ctx["est"]["treino"]
    val = m.validar(ctx)
    T = m.TCC
    itens = [
        ("Observações no período do modelo", len(ctx["modelo"]), 33, 0),
        ("Observações de treinamento", len(ctx["treino"]), 29, 0),
        ("Observações de teste", len(ctx["teste"]), 4, 0),
    ]
    for k, v in T["correlacoes"].items():
        itens.append((f"Correlação FOB × {k}", e["corr"][k], v, 3))
    g, p = e["simples"]["gas"], e["simples"]["pet"]
    itens += [
        ("Gás: intercepto (Eq. 12)", g["b"]["const"], T["simples"]["gas"]["b0"], 2),
        ("Gás: β (Eq. 12)", g["b"]["gas"], T["simples"]["gas"]["b1"], 4),
        ("Gás: erro-padrão", g["ep"]["gas"], T["simples"]["gas"]["ep"], 4),
        ("Gás: R²", g["r2"], T["simples"]["gas"]["r2"], 3),
        ("Petróleo: intercepto (Eq. 13)", p["b"]["const"], T["simples"]["pet"]["b0"], 2),
        ("Petróleo: β (Eq. 13)", p["b"]["pet"], T["simples"]["pet"]["b1"], 4),
        ("Petróleo: p-valor", p["p"]["pet"], T["simples"]["pet"]["p"], 3),
        ("Petróleo: R²", p["r2"], T["simples"]["pet"]["r2"], 3),
        ("Carvão: β", e["simples"]["car"]["b"]["car"], T["simples"]["car"]["b1"], 3),
        ("HDD: β", e["simples"]["hdd"]["b"]["hdd"], T["simples"]["hdd"]["b1"], 4),
        ("Frete: β", e["simples"]["dfr"]["b"]["dfr"], T["simples"]["dfr"]["b1"], 4),
    ]
    for k, v in T["multipla_fob"]["b"].items():
        itens.append((f"Múltipla FOB: β {k} (Tabela U)", e["multipla"]["b"][k], v, 4))
    itens += [("Múltipla FOB: R²", e["multipla"]["r2"], T["multipla_fob"]["r2"], 3),
              ("Múltipla FOB: R² ajustado", e["multipla"]["r2aj"], T["multipla_fob"]["r2aj"], 3)]
    for k, v in T["multipla_fob"]["vif"].items():
        itens.append((f"Múltipla FOB: VIF {k}", e["multipla"]["vif"][k], v, 2))
    for k in ("gas", "pet", "hdd"):
        itens.append((f"Alemanha: β {k} (Eq. 14)", e["de"]["b"][k], T["multipla_de"]["b"][k], 4))
    itens += [("Alemanha: R²", e["de"]["r2"], T["multipla_de"]["r2"], 3),
              ("Índice Î (Eq. 15)", e["indice"], T["indice"]["valor"], 3),
              ("βHDD,FOB (Eq. 16)", e["de"]["b"]["hdd"] / e["indice"], T["hdd_fob"], 4)]
    for k, v in T["tendencia"].items():
        itens.append((f"Com tendência: β {k}", e["tendencia"][k]["b"][k], v, 3))
    itens += [("Treino: β petróleo", tr["simples"]["pet"]["b"]["pet"], T["treino_pet"]["b"], 3),
              ("Treino: p petróleo", tr["simples"]["pet"]["p"]["pet"], T["treino_pet"]["p"], 3)]
    for k, v in T["mape"].items():
        itens.append((f"MAPE no teste: {k}", val["metricas"][k]["mape"], v, 1))

    falhas = 0
    print(f"{'Item':45s} {'Recalculado':>13s} {'TCC':>10s}  Situação")
    for nome, calc, doc, d in itens:
        ok = round(float(calc), d) == round(float(doc), d)
        falhas += not ok
        print(f"{nome:45s} {m.fmt(calc, d):>13s} {m.fmt(doc, d):>10s}  {'OK' if ok else 'DIFERENTE'}")
    print(f"\n{len(itens) - falhas} de {len(itens)} valores conferem com o TCC.")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
