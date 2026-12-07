"""
modelo.py — Lógica estatística da ferramenta de projeção do preço FOB do pellet.

Concentra a leitura da base, a preparação das variáveis, a estimação das
regressões, a geração das projeções (Equação 19) e a validação com 29 meses
de treinamento e 4 de teste. Não depende da interface: pode ser testado
isoladamente (ver conferencia.py).
"""
from __future__ import annotations

import io
import math
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from openpyxl import load_workbook
from statsmodels.stats.outliers_influence import variance_inflation_factor

# ---------------------------------------------------------------------------
# 1. Constantes e valores publicados no TCC
# ---------------------------------------------------------------------------
PASTA = Path(__file__).resolve().parent
ARQUIVO_BASE = PASTA / "Base_dados_TCC_pellet.xlsx"
ABA_DADOS = "Dados"
LINHA_CABECALHO = 4
COR_HDD_ESTIMADO = "FFE699"  # "Laranja-claro: valor estimado por fórmula (HDD 2026)" — aba Legenda

# Coluna da planilha (1 = A) de cada variável e um trecho do título esperado,
# usado para detectar mudanças na estrutura da planilha.
COLUNAS = {
    "mes": (1, "Mês"),
    "gas": (3, "TTF"),
    "pet": (4, "Brent"),
    "car": (5, "Carvão"),
    "hdd_de": (6, "HDD Alemanha"),
    "hdd_at": (7, "HDD Áustria"),
    "hdd_fr": (8, "HDD França"),
    "fr": (10, "Pellet França"),
    "de": (11, "Pellet Alemanha"),
    "at": (12, "Pellet Áustria"),
    "fob": (14, "FOB"),
    "frete": (16, "Frete"),
}
CAMPOS_NUMERICOS = ["gas", "pet", "car", "hdd_de", "hdd_at", "hdd_fr", "fr", "de", "at", "fob", "frete"]
CAMPOS_BASE = ["mes"] + CAMPOS_NUMERICOS + ["hdd_estimado"]

VARIAVEIS = {
    "gas": ("Gás natural (TTF)", "US$/MMBtu"),
    "pet": ("Petróleo (Brent)", "US$/bbl"),
    "car": ("Carvão mineral", "US$/t"),
    "hdd": ("HDD médio DE/AT/FR", "graus-dia"),
    "dfr": ("Variação mensal do frete", "%"),
}
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
MESES_LONGOS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
                "agosto", "setembro", "outubro", "novembro", "dezembro"]

# Valores publicados no TCC (Seções 3.4.1 a 3.4.8): coeficientes originais da
# ferramenta e referência para a conferência dos valores recalculados.
TCC = {
    "correlacoes": {"gas": 0.714, "pet": 0.330, "car": -0.436, "hdd": -0.235, "dfr": 0.108},
    "simples": {
        "gas": {"b0": 84.13, "b1": 4.7109, "ep": 0.8293, "r2": 0.510, "ic": (3.02, 6.40), "eq": 12},
        "pet": {"b0": 104.22, "b1": 0.4933, "ep": 0.2531, "p": 0.060, "r2": 0.109, "ic": (-0.02, 1.01), "eq": 13},
        "car": {"b1": -1.362, "p": 0.011},
        "hdd": {"b1": -0.0264, "p": 0.187},
        "dfr": {"b1": 0.0818, "p": 0.551},
    },
    "multipla_fob": {
        "b": {"const": 90.8936, "gas": 4.6665, "pet": -0.0452, "hdd": -0.0141, "dfr": 0.0899},
        "p": {"pet": 0.840, "hdd": 0.344, "dfr": 0.378},
        "vif": {"gas": 1.28, "pet": 1.33, "hdd": 1.04, "dfr": 1.05},
        "r2": 0.538, "r2aj": 0.472,
    },
    "multipla_de": {
        "b": {"const": 199.48, "gas": 9.3513, "pet": -0.0081, "hdd": 0.0967},
        "p": {"gas": 0.004, "pet": 0.991, "hdd": 0.044},
        "r2": 0.334,
    },
    "indice": {"valor": 2.371, "min": 1.89, "max": 3.04},
    "hdd_fob": 0.0408,
    "tendencia": {"car": 2.533, "gas": 2.218, "pet": 0.346},
    "treino_pet": {"b": 0.143, "p": 0.506},
    "mape": {"simples": 2.1, "multipla": 2.0, "ingenuo": 3.3},
}

FONTES_COEF = {
    "tcc": "Valores publicados no TCC (33 meses)",
    "amostra": "Recalculados com a base atual (período do modelo)",
    "treino": "Recalculados só com os meses de treinamento",
    "manual": "Definidos manualmente",
}
MODELOS = {
    "eq19": "Equação 19 — modelo adotado no TCC",
    "multipla": "Regressão múltipla — alternativa não adotada",
}

CONFIG_ORIGINAL = {
    "modelo": "eq19",
    "fonte_coef": "tcc",
    "inicio": "2023-12",
    "fim": "2026-08",
    "n_teste": 4,
    "coef_manual": {"gas": 4.7109, "pet": 0.4933, "hdd_de": 0.0967, "indice": 2.371,
                    "m_gas": 4.6665, "m_pet": -0.0452, "m_hdd": -0.0141, "m_dfr": 0.0899},
}
# Equação 17: valores do exemplo ilustrativo da Seção 3.4.7 (o usuário informa a cotação vigente).
FRETE_ORIGINAL = {"FC": 2500.0, "QC": 26.0, "E": 1.10}
# amp = amplitude dos cenários (exemplos numéricos do TCC: gás e Brent ±10%, frio ±30 p.p., frete ±20 p.p.)
SIM_ORIGINAL = {"ref": "2026-08", "alvo": "2026-10", "gas": 21.11, "pet": 90.9, "hdd_desvio": 0.0,
                "frete_var": 0.0, "amp": {"gas": 10.0, "pet": 10.0, "hdd": 30.0, "frete": 20.0}}
CENARIOS_ORIGINAIS = [
    {"nome": "Pessimista", "gas": 19.00, "pet": 81.81, "hdd_desvio": -30.0, "frete_var": 20.0},
    {"nome": "Base", "gas": 21.11, "pet": 90.90, "hdd_desvio": 0.0, "frete_var": 0.0},
    {"nome": "Otimista", "gas": 23.22, "pet": 99.99, "hdd_desvio": 30.0, "frete_var": -20.0},
]


# ---------------------------------------------------------------------------
# 2. Utilitários
# ---------------------------------------------------------------------------
def num(x) -> bool:
    return x is not None and isinstance(x, (int, float, np.floating, np.integer)) and math.isfinite(float(x))


def fmt(x, d: int = 2) -> str:
    """Número no padrão brasileiro (1.234,56) com sinal de menos tipográfico."""
    if not num(x):
        return "—"
    s = f"{abs(float(x)):,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("−" if float(x) < 0 and round(abs(float(x)), d) != 0 else "") + s


def fmt_s(x, d: int = 2) -> str:
    """Número com sinal explícito (+/−)."""
    if not num(x):
        return "—"
    r = round(float(x), d)
    if r == 0:
        return fmt(0, d)
    return ("+" if r > 0 else "−") + fmt(abs(r), d)


def fmt_p(p) -> str:
    if not num(p):
        return "—"
    return "< 0,001" if p < 0.001 else fmt(p, 3)


def rotulo(ym: str | None) -> str:
    if not ym:
        return "—"
    return f"{MESES[int(ym[5:7]) - 1]}/{ym[:4]}"


def mes_longo(ym: str) -> str:
    return f"{MESES_LONGOS[int(ym[5:7]) - 1]} de {ym[:4]}"


def soma_mes(ym: str, k: int) -> str:
    a, m = int(ym[:4]), int(ym[5:7]) + k
    a += (m - 1) // 12
    m = (m - 1) % 12 + 1
    return f"{a:04d}-{m:02d}"


def mes_do_ano(ym: str) -> int:
    return int(ym[5:7])


# ---------------------------------------------------------------------------
# 3. Leitura da base (planilha Excel) e arquivos CSV
# ---------------------------------------------------------------------------
def carregar_base(caminho: Path | str = ARQUIVO_BASE) -> tuple[pd.DataFrame, dict]:
    """Lê a aba "Dados" da planilha. Retorna a base e o período do modelo (células C2 e F2).

    Os meses com HDD estimado (Equação 10) são identificados pelo preenchimento
    laranja-claro da célula de HDD da Alemanha, conforme a aba "Legenda".
    """
    wb = load_workbook(caminho, data_only=True)
    if ABA_DADOS not in wb.sheetnames:
        raise ValueError(f'A planilha não tem a aba "{ABA_DADOS}".')
    ws = wb[ABA_DADOS]
    for chave, (col, trecho) in COLUNAS.items():
        titulo = str(ws.cell(LINHA_CABECALHO, col).value or "")
        if trecho.lower() not in titulo.lower():
            raise ValueError(f'Estrutura da planilha alterada: a coluna {col} deveria conter "{trecho}" '
                             f'(encontrado: "{titulo}").')
    registros = []
    linha = LINHA_CABECALHO + 1
    while True:
        valor_mes = ws.cell(linha, COLUNAS["mes"][0]).value
        if valor_mes is None:
            break
        mes = pd.Timestamp(valor_mes).strftime("%Y-%m")
        reg = {"mes": mes}
        for chave in CAMPOS_NUMERICOS:
            v = ws.cell(linha, COLUNAS[chave][0]).value
            reg[chave] = float(v) if isinstance(v, (int, float)) else np.nan
        cor = ws.cell(linha, COLUNAS["hdd_de"][0]).fill.fgColor.rgb
        reg["hdd_estimado"] = isinstance(cor, str) and cor.upper().endswith(COR_HDD_ESTIMADO)
        registros.append(reg)
        linha += 1
    base = pd.DataFrame(registros, columns=CAMPOS_BASE)
    periodo = {}
    for chave, celula in (("inicio", "C2"), ("fim", "F2")):
        v = ws[celula].value
        if v is not None:
            periodo[chave] = pd.Timestamp(v).strftime("%Y-%m")
    return base, periodo


def exportar_csv(base: pd.DataFrame) -> str:
    """CSV com separador ponto e vírgula e decimal com vírgula (padrão do Excel em português)."""
    df = base[CAMPOS_BASE].sort_values("mes").copy()
    df["hdd_estimado"] = df["hdd_estimado"].map({True: "sim", False: "nao"})
    return df.to_csv(sep=";", decimal=",", index=False)


def importar_csv(conteudo: bytes) -> pd.DataFrame:
    """Lê e valida um CSV da base. Levanta ValueError com mensagem clara se algo estiver errado."""
    texto = conteudo.decode("utf-8-sig")
    primeira = texto.splitlines()[0] if texto.strip() else ""
    sep = ";" if ";" in primeira else ","
    decimal = "," if sep == ";" else "."
    try:
        df = pd.read_csv(io.StringIO(texto), sep=sep, decimal=decimal, dtype={"mes": str})
    except Exception as erro:  # noqa: BLE001
        raise ValueError(f"Não foi possível ler o arquivo: {erro}") from erro
    df.columns = [c.strip().lower() for c in df.columns]
    if "mes" not in df.columns:
        raise ValueError('A primeira linha precisa conter a coluna “mes” (formato AAAA-MM).')
    if df.empty:
        raise ValueError("O arquivo não tem linhas de dados.")
    df["mes"] = df["mes"].astype(str).str.strip()
    mmaaaa = df["mes"].str.fullmatch(r"\d{2}/\d{4}")
    df.loc[mmaaaa, "mes"] = df.loc[mmaaaa, "mes"].str[3:] + "-" + df.loc[mmaaaa, "mes"].str[:2]
    invalidos = df.loc[~df["mes"].str.fullmatch(r"\d{4}-\d{2}"), "mes"]
    if len(invalidos):
        raise ValueError(f"Mês inválido: “{invalidos.iloc[0]}”. Use AAAA-MM.")
    if df["mes"].duplicated().any():
        raise ValueError(f"Há meses repetidos no arquivo: {', '.join(df.loc[df['mes'].duplicated(), 'mes'])}.")
    for c in CAMPOS_NUMERICOS:
        if c not in df.columns:
            df[c] = np.nan
        convertido = pd.to_numeric(df[c], errors="coerce")
        problema = df[c].notna() & convertido.isna()
        if problema.any():
            raise ValueError(f"Coluna {c}: “{df.loc[problema, c].iloc[0]}” não é um número.")
        df[c] = convertido.astype(float)
    if "hdd_estimado" in df.columns:
        df["hdd_estimado"] = df["hdd_estimado"].astype(str).str.strip().str.lower().isin(
            ["sim", "true", "1", "s", "verdadeiro"])
    else:
        df["hdd_estimado"] = False
    return df[CAMPOS_BASE].sort_values("mes").reset_index(drop=True)


def validar_base(base: pd.DataFrame) -> str | None:
    """Retorna uma mensagem de erro, ou None se a base estiver consistente."""
    meses = base["mes"].astype(str)
    invalidos = meses[~meses.str.fullmatch(r"\d{4}-\d{2}")]
    if len(invalidos):
        return f"Mês inválido: “{invalidos.iloc[0]}”. Use AAAA-MM."
    if meses.duplicated().any():
        return f"Mês repetido: {meses[meses.duplicated()].iloc[0]}."
    return None


# ---------------------------------------------------------------------------
# 4. Preparação da base (Equações 9 e 11, índice DE/FOB, papel de cada mês)
# ---------------------------------------------------------------------------
def preparar(base: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    df = base.copy().sort_values("mes").reset_index(drop=True)
    df["hdd_estimado"] = df["hdd_estimado"].fillna(False).astype(bool)
    hdds = df[["hdd_de", "hdd_at", "hdd_fr"]]
    df["hdd"] = hdds.mean(axis=1).where(hdds.notna().all(axis=1))  # Eq. 9
    anterior_ok = df["mes"].shift(1) == df["mes"].map(lambda m: soma_mes(m, -1))
    frete_ant = df["frete"].shift(1)
    df["dfr"] = ((df["frete"] / frete_ant - 1) * 100).where(anterior_ok & (frete_ant != 0))  # Eq. 11
    df["idx"] = (df["de"] / df["fob"]).where(df["fob"] != 0)
    no_periodo = (df["mes"] >= cfg["inicio"]) & (df["mes"] <= cfg["fim"])
    meses_modelo = df.loc[no_periodo, "mes"].tolist()
    n_teste = max(0, int(cfg.get("n_teste", 4)))
    inicio_teste = meses_modelo[-n_teste] if 0 < n_teste < len(meses_modelo) else None
    df["papel"] = np.where(no_periodo, "treino", "fora")
    if inicio_teste is not None:
        df.loc[no_periodo & (df["mes"] >= inicio_teste), "papel"] = "teste"
    return df


# ---------------------------------------------------------------------------
# 5. Estimação (mínimos quadrados ordinários, statsmodels)
# ---------------------------------------------------------------------------
def ols(df: pd.DataFrame, y: str, xs: list[str]) -> dict:
    """Regressão por MQO. Linhas com valor ausente nas variáveis usadas são ignoradas."""
    d = df.dropna(subset=[y] + xs)
    n, k = len(d), len(xs)
    if n <= k + 2:
        return {"erro": f"Observações insuficientes ({n}).", "n": n}
    X = sm.add_constant(d[xs].astype(float), has_constant="add")
    try:
        r = sm.OLS(d[y].astype(float), X).fit()
    except Exception as erro:  # noqa: BLE001
        return {"erro": f"Não foi possível estimar: {erro}", "n": n}
    ic = r.conf_int(alpha=0.05)
    return {
        "b": r.params.to_dict(), "ep": r.bse.to_dict(), "t": r.tvalues.to_dict(), "p": r.pvalues.to_dict(),
        "ic": {c: (float(ic.loc[c, 0]), float(ic.loc[c, 1])) for c in ic.index},
        "r2": float(r.rsquared), "r2aj": float(r.rsquared_adj), "n": int(r.nobs), "gl": int(r.df_resid),
        "meses": (d["mes"].iloc[0], d["mes"].iloc[-1]),
    }


def vif(df: pd.DataFrame, xs: list[str]) -> dict:
    d = df.dropna(subset=xs)
    X = sm.add_constant(d[xs].astype(float), has_constant="add")
    return {x: float(variance_inflation_factor(X.values, i + 1)) for i, x in enumerate(xs)}


def estimar(amostra: pd.DataFrame) -> dict:
    """Estima todos os modelos da Seção 3.4 em uma amostra."""
    vars_ = ["gas", "pet", "car", "hdd", "dfr"]
    est = {"n": len(amostra),
           "meses": (amostra["mes"].iloc[0], amostra["mes"].iloc[-1]) if len(amostra) else (None, None)}
    est["simples"] = {x: ols(amostra, "fob", [x]) for x in vars_}  # Eq. 12 e 13 (gás e petróleo)
    est["multipla"] = ols(amostra, "fob", ["gas", "pet", "hdd", "dfr"])  # Tabela U
    if "erro" not in est["multipla"]:
        est["multipla"]["vif"] = vif(amostra, ["gas", "pet", "hdd", "dfr"])
    est["de"] = ols(amostra, "de", ["gas", "pet", "hdd"])  # Eq. 14
    idx = amostra["idx"].dropna()
    est["indice"] = float(idx.mean()) if len(idx) else None  # Eq. 15
    est["idx_min"] = float(idx.min()) if len(idx) else None
    est["idx_max"] = float(idx.max()) if len(idx) else None
    com_t = amostra.assign(t=np.arange(1, len(amostra) + 1))
    est["tendencia"] = {x: ols(com_t, "fob", [x, "t"]) for x in ["car", "gas", "pet"]}  # Tabela R
    est["corr"] = {x: amostra["fob"].corr(amostra[x]) for x in vars_}
    est["corr_x"] = amostra[vars_].corr()
    est["corr_tempo"] = {"car": com_t["t"].corr(com_t["car"]), "fob": com_t["t"].corr(com_t["fob"])}
    return est


def _b(modelo: dict, termo: str):
    return None if "erro" in modelo else modelo["b"].get(termo)


def coeficientes(cfg: dict, est: dict) -> dict:
    """Coeficientes usados na projeção, conforme a origem escolhida."""
    fonte = cfg["fonte_coef"]
    if fonte == "tcc":
        c = {"gas": TCC["simples"]["gas"]["b1"], "pet": TCC["simples"]["pet"]["b1"],
             "hdd_de": TCC["multipla_de"]["b"]["hdd"], "indice": TCC["indice"]["valor"],
             "m_gas": TCC["multipla_fob"]["b"]["gas"], "m_pet": TCC["multipla_fob"]["b"]["pet"],
             "m_hdd": TCC["multipla_fob"]["b"]["hdd"], "m_dfr": TCC["multipla_fob"]["b"]["dfr"]}
        c["hdd_fob"] = TCC["hdd_fob"]  # Eq. 16, como publicado (0,0967 / 2,371)
        return c
    if fonte == "manual":
        c = dict(cfg["coef_manual"])
    else:
        e = est["treino"] if fonte == "treino" else est["amostra"]
        c = {"gas": _b(e["simples"]["gas"], "gas"), "pet": _b(e["simples"]["pet"], "pet"),
             "hdd_de": _b(e["de"], "hdd"), "indice": e["indice"],
             "m_gas": _b(e["multipla"], "gas"), "m_pet": _b(e["multipla"], "pet"),
             "m_hdd": _b(e["multipla"], "hdd"), "m_dfr": _b(e["multipla"], "dfr")}
    c["hdd_fob"] = c["hdd_de"] / c["indice"] if num(c.get("hdd_de")) and num(c.get("indice")) and c["indice"] else None
    return c


def montar_contexto(base: pd.DataFrame, cfg: dict) -> dict:
    df = preparar(base, cfg)
    modelo = df[df["papel"] != "fora"].reset_index(drop=True)
    treino = df[df["papel"] == "treino"].reset_index(drop=True)
    teste = df[df["papel"] == "teste"].reset_index(drop=True)
    est = {"amostra": estimar(modelo), "treino": estimar(treino)}
    return {"df": df, "modelo": modelo, "treino": treino, "teste": teste, "est": est,
            "coef": coeficientes(cfg, est), "cfg": cfg}


# ---------------------------------------------------------------------------
# 6. Projeção — Equação 19 (adotada) ou regressão múltipla (comparação)
# ---------------------------------------------------------------------------
def hdd_normal(df: pd.DataFrame, mes_ano: int) -> dict | None:
    """Média histórica do HDD do mesmo mês, só com valores observados (Seção 3.4.6)."""
    obs = df[(~df["hdd_estimado"]) & (df["mes"].map(mes_do_ano) == mes_ano) & df["hdd"].notna()]
    if obs.empty:
        return None
    return {"valor": float(obs["hdd"].mean()), "meses": obs["mes"].tolist()}


def projetar(ctx: dict, e: dict, frete: dict) -> dict:
    """e = {ref, alvo, gas, pet, hdd_desvio, frete_var}. Retorna o preço e a memória de cálculo."""
    df, c, modelo = ctx["df"], ctx["coef"], ctx["cfg"]["modelo"]
    linha = df[df["mes"] == e["ref"]]
    if linha.empty or not num(linha["fob"].iloc[0]):
        return {"erro": f"O mês de referência ({rotulo(e['ref'])}) não tem preço FOB registrado na base."}
    ref = linha.iloc[0]
    if not (num(ref["gas"]) and num(ref["pet"])):
        return {"erro": f"Faltam os preços de gás ou petróleo de {rotulo(e['ref'])} na base."}
    for chave, nome in (("gas", "gás natural"), ("pet", "petróleo"), ("hdd_desvio", "desvio do frio"),
                        ("frete_var", "variação do frete")):
        if not num(e.get(chave)):
            return {"erro": f"Informe um valor numérico para {nome}."}
    norm = hdd_normal(df, mes_do_ano(e["alvo"]))
    if norm is None:
        return {"erro": f"Não há HDD observado para {MESES_LONGOS[mes_do_ano(e['alvo']) - 1]} na base."}
    hdd_proj = norm["valor"] * (1 + e["hdd_desvio"] / 100)
    ok_frete = all(num(frete.get(k)) for k in ("FC", "QC", "E")) and frete["QC"] > 0 and frete["E"] > 0
    cf = frete["FC"] / (frete["QC"] * frete["E"]) if ok_frete else None  # Eq. 17
    dg, dp = e["gas"] - ref["gas"], e["pet"] - ref["pet"]
    comp = []
    if modelo == "multipla":
        if not all(num(c.get(k)) for k in ("m_gas", "m_pet", "m_hdd", "m_dfr")):
            return {"erro": "Coeficientes da regressão múltipla indisponíveis."}
        if not (num(ref["hdd"]) and num(ref["dfr"])):
            return {"erro": f"Faltam HDD ou variação do frete em {rotulo(e['ref'])}."}
        comp = [
            ("Gás natural", c["m_gas"] * dg, f"{fmt(c['m_gas'], 4)} × ({fmt(e['gas'])} − {fmt(ref['gas'])})"),
            ("Petróleo", c["m_pet"] * dp, f"{fmt(c['m_pet'], 4)} × ({fmt(e['pet'])} − {fmt(ref['pet'])})"),
            ("Clima (HDD)", c["m_hdd"] * (hdd_proj - ref["hdd"]),
             f"{fmt(c['m_hdd'], 4)} × ({fmt(hdd_proj, 1)} − {fmt(ref['hdd'], 1)})"),
            ("Frete", c["m_dfr"] * (e["frete_var"] - ref["dfr"]),
             f"{fmt(c['m_dfr'], 4)} × ({fmt(e['frete_var'], 1)} − {fmt(ref['dfr'], 1)})"),
        ]
    else:
        if not all(num(c.get(k)) for k in ("gas", "pet", "hdd_fob")):
            return {"erro": "Coeficientes da Equação 19 indisponíveis. Verifique a base ou os coeficientes manuais."}
        if not ok_frete:
            return {"erro": "Informe frete por contêiner, toneladas por contêiner e câmbio válidos (maiores que zero)."}
        fv = e["frete_var"]
        comp = [
            ("Gás natural", c["gas"] * dg, f"{fmt(c['gas'], 4)} × ({fmt(e['gas'])} − {fmt(ref['gas'])})"),
            ("Petróleo", c["pet"] * dp, f"{fmt(c['pet'], 4)} × ({fmt(e['pet'])} − {fmt(ref['pet'])})"),
            ("Clima (HDD)", c["hdd_fob"] * (hdd_proj - norm["valor"]),
             f"{fmt(c['hdd_fob'], 4)} × ({fmt(hdd_proj, 1)} − {fmt(norm['valor'], 1)})"),
            ("Frete", -cf * fv / 100, f"−{fmt(cf)} × {('(' + fmt_s(fv, 1) + ')') if fv < 0 else fmt(fv, 1)} / 100"),
        ]
    comp = [{"nome": n, "valor": 0.0 if abs(v) < 1e-9 else float(v), "calculo": f} for n, v, f in comp]
    soma = sum(x["valor"] for x in comp)
    return {"preco": float(ref["fob"] + soma), "ref_mes": e["ref"], "ref_fob": float(ref["fob"]),
            "ref_hdd": ref["hdd"], "ref_dfr": ref["dfr"], "comp": comp, "delta": soma,
            "delta_pct": soma / ref["fob"] * 100, "hdd_proj": hdd_proj, "normal": norm, "cf": cf,
            "modelo": modelo, "entrada": dict(e)}


def cenarios_do_simulador(sim: dict) -> list[dict]:
    """Base = valores informados; pessimista e otimista aplicam a amplitude escolhida."""
    a = sim["amp"]
    def ent(gas, pet, hdd, fre):
        return {"ref": sim["ref"], "alvo": sim["alvo"], "gas": gas, "pet": pet,
                "hdd_desvio": max(-100.0, hdd), "frete_var": fre}
    return [
        {"chave": "pess", "nome": "Pessimista", "entrada": ent(sim["gas"] * (1 - a["gas"] / 100),
                                                               sim["pet"] * (1 - a["pet"] / 100),
                                                               sim["hdd_desvio"] - a["hdd"],
                                                               sim["frete_var"] + a["frete"])},
        {"chave": "base", "nome": "Base", "entrada": ent(sim["gas"], sim["pet"], sim["hdd_desvio"], sim["frete_var"])},
        {"chave": "otim", "nome": "Otimista", "entrada": ent(sim["gas"] * (1 + a["gas"] / 100),
                                                             sim["pet"] * (1 + a["pet"] / 100),
                                                             sim["hdd_desvio"] + a["hdd"],
                                                             sim["frete_var"] - a["frete"])},
    ]


# ---------------------------------------------------------------------------
# 7. Validação — coeficientes só com o treinamento; teste só mede o erro
# ---------------------------------------------------------------------------
def validar(ctx: dict) -> dict:
    tr = ctx["est"]["treino"]
    b_s = {"gas": _b(tr["simples"]["gas"], "gas"), "pet": _b(tr["simples"]["pet"], "pet")}
    b_m = None if "erro" in tr["multipla"] else tr["multipla"]["b"]
    df = ctx["df"]
    linhas, avisos = [], []
    for _, r in ctx["teste"].iterrows():
        anterior = df[df["mes"] == soma_mes(r["mes"], -1)]
        if anterior.empty or not num(anterior["fob"].iloc[0]) or not num(r["fob"]):
            avisos.append(f"{rotulo(r['mes'])} ignorado: falta o preço FOB do mês ou do mês anterior.")
            continue
        a = anterior.iloc[0]
        d = {k: r[k] - a[k] for k in ("gas", "pet", "hdd", "dfr")}
        simples = (a["fob"] + b_s["gas"] * d["gas"] + b_s["pet"] * d["pet"]
                   if num(b_s["gas"]) and num(b_s["pet"]) else np.nan)
        multipla = (a["fob"] + sum(b_m[k] * d[k] for k in ("gas", "pet", "hdd", "dfr")) if b_m else np.nan)
        linhas.append({"mes": r["mes"], "observado": r["fob"], "anterior": a["fob"],
                       "simples": simples, "multipla": multipla, "ingenuo": a["fob"]})
    tabela = pd.DataFrame(linhas)
    metricas = {}
    for m in ("simples", "multipla", "ingenuo"):
        if tabela.empty or tabela[m].isna().all():
            metricas[m] = None
            continue
        t = tabela.dropna(subset=[m])
        erro = t["observado"] - t[m]
        metricas[m] = {"mae": float(erro.abs().mean()),                                  # Eq. 7
                       "rmse": float(np.sqrt((erro ** 2).mean())),
                       "mape": float((erro.abs() / t["observado"]).mean() * 100)        # Eq. 8
                       if (t["observado"] != 0).all() else None,
                       "n": len(t)}
    return {"tabela": tabela, "metricas": metricas, "b_simples": b_s, "b_multipla": b_m, "avisos": avisos}
