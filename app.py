"""
app.py — Interface da ferramenta de projeção do preço FOB do pellet (Streamlit).

Este módulo não executa cálculos estatísticos: envia as informações do usuário
ao módulo de modelo (modelo.py) e apresenta os resultados que ele retorna.

Execução:  streamlit run app.py
"""
from __future__ import annotations

import copy
import html
import json
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import modelo as m
from modelo import fmt, fmt_p, fmt_s, rotulo

st.set_page_config(page_title="Preço FOB do pellet", page_icon="🌲", layout="wide")
ss = st.session_state

# Paleta: verde-pinho da floresta, âmbar do pellet, vermelho/verde só para queda/alta de preço.
COR = {"pinho": "#24493A", "pinho_claro": "#6E9A82", "treino": "#3F7A5C", "teste": "#B9801C",
       "sobe": "#2F7A4F", "desce": "#A8453F", "cinza": "#7D8A83", "ocre": "#B9801C", "azul": "#4F6497",
       "grade": "#E3EAE5", "linha": "#D5DFD8", "texto": "#3A4640"}
CEN_COR = {"pess": COR["desce"], "base": COR["pinho"], "otim": COR["sobe"]}
COLS_CENARIO = ["nome", "gas", "pet", "hdd_desvio", "frete_var"]
FONTE = "Archivo, 'Segoe UI', system-ui, sans-serif"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Archivo+Narrow:wght@500;600;700&family=Archivo:wght@400;500;600;700&display=swap');
:root{--pinho:#24493A;--agulha:#EEF3EF;--tinta:#1B2621;--suave:#5E6B64;--ambar:#B9801C;
--sobe:#2F7A4F;--desce:#A8453F;--linha:#D5DFD8;--num:'Archivo Narrow','Arial Narrow',Archivo,sans-serif;}
.block-container{padding-top:4.6rem;padding-bottom:3rem;max-width:1320px}
[data-testid="stAppDeployButton"]{display:none}
/* Cabeçalho de página */
.cab{display:flex;justify-content:space-between;align-items:flex-start;gap:1.5rem;flex-wrap:wrap;
 padding-bottom:.9rem;margin-bottom:.4rem;border-bottom:1px solid var(--linha)}
.cab h1{font-family:Archivo,sans-serif;font-size:1.85rem;font-weight:650;color:var(--tinta);margin:0;padding:0;letter-spacing:-.01em;line-height:1.2}
.cab p{color:var(--suave);margin:.3rem 0 0;max-width:68ch;font-size:.97rem;line-height:1.45}
.chip{display:inline-flex;align-items:center;gap:.45rem;font-size:.85rem;font-weight:500;border-radius:999px;
 padding:.3rem .8rem;white-space:nowrap;border:1px solid}
.chip i{width:.5rem;height:.5rem;border-radius:50%;display:inline-block}
.chip.ok{color:#24493A;background:#E7F0EA;border-color:#C5D8CB}.chip.ok i{background:#2F7A4F}
.chip.aj{color:#7A5310;background:#FBF1DE;border-color:#EBD3A3}.chip.aj i{background:#B9801C}
.chip-nota{font-size:.82rem;color:#7A5310;margin:.35rem 0 0;text-align:right}
/* Faixa de negociação (resultado dos três cenários) */
.faixa{border:1px solid var(--linha);border-radius:14px;background:#fff;padding:1.15rem 1.3rem 1.05rem}
.faixa-top{display:flex;justify-content:space-between;align-items:baseline;gap:1rem;flex-wrap:wrap;margin-bottom:.9rem}
.faixa-top b{font-weight:600;color:var(--tinta);font-size:1.02rem}
.faixa-top span{color:var(--suave);font-size:.9rem}
.cens{display:grid;grid-template-columns:1fr 1.25fr 1fr;gap:.75rem}
.cen{border-radius:10px;padding:.75rem .9rem;background:var(--agulha);border-top:4px solid var(--c)}
.cen.base{background:#E4EDE7}
.cen .n{display:flex;align-items:center;gap:.4rem;font-size:.88rem;color:var(--suave);font-weight:500}
.cen .n i{width:.6rem;height:.6rem;border-radius:50%;background:var(--c);display:inline-block}
.cen .v{font-family:var(--num);font-weight:700;font-size:2.15rem;line-height:1.1;color:var(--tinta);
 font-variant-numeric:tabular-nums;margin-top:.15rem}
.cen.base .v{font-size:2.75rem}
.cen .v small{font-family:Archivo,sans-serif;font-size:.85rem;font-weight:500;color:var(--suave);margin-left:.25rem}
.cen .d{font-size:.88rem;font-weight:600;font-variant-numeric:tabular-nums;margin-top:.1rem}
.d.up{color:var(--sobe)}.d.dn{color:var(--desce)}.d.eq{color:var(--suave)}
.trilho{position:relative;height:2.6rem;margin:1.1rem .4rem 0}
.trilho .eixo{position:absolute;left:0;right:0;top:.9rem;height:4px;border-radius:2px;background:#E1E8E3}
.trilho .banda{position:absolute;top:.9rem;height:4px;border-radius:2px;background:linear-gradient(90deg,var(--desce),var(--pinho),var(--sobe));opacity:.55}
.trilho .pt{position:absolute;top:.55rem;width:14px;height:14px;border-radius:50%;background:var(--c);
 border:2px solid #fff;box-shadow:0 0 0 1px var(--c);transform:translateX(-50%)}
.trilho .ref{position:absolute;top:.35rem;width:2px;height:1.2rem;background:var(--ambar);transform:translateX(-50%)}
.trilho .ref-t{position:absolute;top:1.65rem;font-size:.78rem;color:#7A5310;transform:translateX(-50%);white-space:nowrap}
@media (max-width:760px){.cens{grid-template-columns:1fr}.cen.base .v{font-size:2.3rem}}
/* Pequenos ajustes nos componentes nativos */
[data-testid="stMetricValue"]{font-family:var(--num);font-variant-numeric:tabular-nums;font-weight:700}
[data-testid="stExpander"] summary p{font-weight:550}
.var{font-size:.82rem;color:var(--suave);margin:-.55rem 0 .55rem;font-variant-numeric:tabular-nums}
.var b{font-weight:600}.var .up{color:var(--sobe)}.var .dn{color:var(--desce)}
.secao{font-weight:600;color:var(--tinta);font-size:1.02rem;margin:0 0 .15rem}
.secao-d{color:var(--suave);font-size:.88rem;margin:0 0 .6rem;line-height:1.4}
</style>
"""

# ---------------------------------------------------------------------------
# Estado da sessão
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Lendo a planilha…")
def ler_planilha(caminho: str, modificado_em: float):
    return m.carregar_base(caminho)


def carregar_originais() -> None:
    caminho = m.ARQUIVO_BASE
    base, periodo = ler_planilha(str(caminho), caminho.stat().st_mtime)
    cfg = copy.deepcopy(m.CONFIG_ORIGINAL)
    cfg.update(periodo)
    ss.orig = {"base": base, "cfg": cfg}


def iniciar() -> None:
    if ss.get("iniciado"):
        return
    try:
        carregar_originais()
    except FileNotFoundError:
        st.error(f"Planilha não encontrada. Coloque o arquivo **{m.ARQUIVO_BASE.name}** na mesma pasta do app.py "
                 "e recarregue a página.")
        st.stop()
    except ValueError as erro:
        st.error(f"A planilha não pôde ser lida: {erro}")
        st.stop()
    ss.base = ss.orig["base"].copy()
    ss.base_fonte, ss.base_versao = ss.base.copy(), 0
    ss.cfg = copy.deepcopy(ss.orig["cfg"])
    ss.frete = copy.deepcopy(m.FRETE_ORIGINAL)
    ss.sim = copy.deepcopy(m.SIM_ORIGINAL)
    ss.cen = pd.DataFrame(m.CENARIOS_ORIGINAIS)
    ss.cen_fonte, ss.cen_versao = ss.cen.copy(), 0
    ss.ver = "base"
    ss.filtro_base = "modelo"
    ss.iniciado = True


@st.cache_data(show_spinner=False)
def contexto_de(base: pd.DataFrame, cfg_json: str) -> dict:
    return m.montar_contexto(base, json.loads(cfg_json))


def ctx_atual() -> dict:
    return contexto_de(ss.base, json.dumps(ss.cfg, sort_keys=True))


def ctx_original() -> dict:
    return contexto_de(ss.orig["base"], json.dumps(ss.orig["cfg"], sort_keys=True))


def bases_iguais(a: pd.DataFrame, b: pd.DataFrame) -> bool:
    try:
        return a.reset_index(drop=True)[m.CAMPOS_BASE].equals(b.reset_index(drop=True)[m.CAMPOS_BASE])
    except Exception:  # noqa: BLE001
        return False


def diferencas() -> list[str]:
    d, o = [], ss.orig["cfg"]
    if not bases_iguais(ss.base.sort_values("mes"), ss.orig["base"].sort_values("mes")):
        d.append("base histórica editada")
    if (ss.cfg["inicio"], ss.cfg["fim"], ss.cfg["n_teste"]) != (o["inicio"], o["fim"], o["n_teste"]):
        d.append("período ou divisão treino/teste")
    if ss.cfg["fonte_coef"] != "tcc":
        d.append("coeficientes: " + m.FONTES_COEF[ss.cfg["fonte_coef"]].lower())
    if ss.cfg["modelo"] != "eq19":
        d.append("modelo alternativo (regressão múltipla)")
    return d


def campo(rotulo_campo: str, dic: dict, chave: str, pref: str, **kw):
    """number_input sincronizado com um dicionário do estado (ex.: ss.sim['gas'])."""
    k = f"w_{pref}_{chave}"
    if k not in ss:
        ss[k] = float(dic[chave])

    def _sync():
        dic[chave] = float(ss[k])
    return st.number_input(rotulo_campo, key=k, on_change=_sync, **kw)


def limpar_widgets(*chaves: str) -> None:
    for k in list(ss.keys()):
        if isinstance(k, str) and k.startswith("w_") and (not chaves or any(c in k for c in chaves)):
            del ss[k]


def opcoes_ref(ctx: dict) -> list[str]:
    return ctx["df"].loc[ctx["df"]["fob"].notna(), "mes"].tolist()


def opcoes_alvo(ref: str) -> list[str]:
    return [m.soma_mes(ref, k) for k in range(1, 13)]


def garantir_alvo() -> None:
    if ss.sim["alvo"] not in opcoes_alvo(ss.sim["ref"]):
        ss.sim["alvo"] = m.soma_mes(ss.sim["ref"], 1)


def mudar_ref(nova: str, ctx: dict) -> None:
    """Ao trocar o mês de referência, mantém as variações relativas de gás e petróleo."""
    df = ctx["df"].set_index("mes")
    antiga = ss.sim["ref"]
    if antiga in df.index and nova in df.index:
        for k in ("gas", "pet"):
            a, n = df.loc[antiga, k], df.loc[nova, k]
            if m.num(a) and m.num(n) and a:
                ss.sim[k] = round(float(n * ss.sim[k] / a), 4)
    ss.sim["ref"] = nova
    garantir_alvo()
    limpar_widgets("gas", "pet")


def calcular_tres(ctx: dict) -> tuple[list[dict] | None, str | None]:
    res = []
    for c in m.cenarios_do_simulador(ss.sim):
        p = m.projetar(ctx, c["entrada"], ss.frete)
        if "erro" in p:
            return None, p["erro"]
        res.append({**c, "p": p})
    return res, None


# ---------------------------------------------------------------------------
# Elementos visuais reutilizáveis
# ---------------------------------------------------------------------------
def e(texto) -> str:
    return html.escape(str(texto))


def cabecalho(titulo: str, descricao: str) -> None:
    """Título da página, descrição curta e selo indicando se os parâmetros são os do TCC."""
    d = diferencas()
    if d:
        selo = (f'<div><span class="chip aj" title="{e("; ".join(d))}"><i></i>Parâmetros ajustados</span>'
                f'<p class="chip-nota">{e("; ".join(d)).capitalize()}</p></div>')
    else:
        selo = '<span class="chip ok" title="Equação 19 com os coeficientes publicados"><i></i>Parâmetros do TCC</span>'
    st.html(f'<div class="cab"><div><h1>{e(titulo)}</h1><p>{e(descricao)}</p></div>{selo}</div>')


def secao(titulo: str, descricao: str | None = None) -> None:
    st.html(f'<p class="secao">{e(titulo)}</p>' + (f'<p class="secao-d">{e(descricao)}</p>' if descricao else ""))


def classe_delta(v: float) -> tuple[str, str]:
    if v >= 0.005:
        return "up", "▲"
    if v <= -0.005:
        return "dn", "▼"
    return "eq", "●"


def variacao(atual: float, ref: float, unidade: str) -> None:
    """Linha discreta sob o campo: valor do mês de referência e variação percentual."""
    if not (m.num(ref) and ref):
        return
    pct = (atual / ref - 1) * 100
    cl, _ = classe_delta(pct)
    st.html(f'<p class="var">{e(rotulo(ss.sim["ref"]))}: {e(fmt(ref))} {e(unidade)} · '
            f'<b class="{cl}">{e(fmt_s(pct, 1))}%</b></p>')


def faixa_precos(res: list[dict]) -> None:
    """Resultado principal: os três cenários e a posição de cada um em relação ao preço de referência."""
    p0 = res[1]["p"]
    ref = p0["ref_fob"]
    precos = [r["p"]["preco"] for r in res]
    lo, hi = min(precos + [ref]), max(precos + [ref])
    folga = max(1.5, (hi - lo) * 0.15)
    lo, hi = lo - folga, hi + folga

    def pos(v: float) -> float:
        return (v - lo) / (hi - lo) * 100

    cards = []
    for r in res:
        p = r["p"]
        cl, seta = classe_delta(p["delta"])
        cards.append(
            f'<div class="cen {r["chave"]}" style="--c:{CEN_COR[r["chave"]]}">'
            f'<div class="n"><i></i>{e(r["nome"])}</div>'
            f'<div class="v">{e(fmt(p["preco"]))}<small>€/t</small></div>'
            f'<div class="d {cl}">{seta} {e(fmt_s(p["delta"]))} €/t ({e(fmt_s(p["delta_pct"], 1))}%)</div></div>')
    a, b = sorted([pos(precos[0]), pos(precos[2])])
    pontos = "".join(f'<span class="pt" style="left:{pos(r["p"]["preco"]):.2f}%;--c:{CEN_COR[r["chave"]]}" '
                     f'title="{e(r["nome"])}: {e(fmt(r["p"]["preco"]))} €/t"></span>' for r in res)
    st.html(
        f'<div class="faixa"><div class="faixa-top"><b>Preço FOB projetado para {e(m.mes_longo(ss.sim["alvo"]))}</b>'
        f'<span>Partindo de {e(fmt(ref))} €/t praticados em {e(rotulo(p0["ref_mes"]))}</span></div>'
        f'<div class="cens">{"".join(cards)}</div>'
        f'<div class="trilho" aria-hidden="true"><div class="eixo"></div>'
        f'<div class="banda" style="left:{a:.2f}%;width:{max(b - a, 0.5):.2f}%"></div>'
        f'<span class="ref" style="left:{pos(ref):.2f}%"></span>'
        f'<span class="ref-t" style="left:{min(max(pos(ref), 12), 88):.2f}%">Referência {e(fmt(ref))}</span>'
        f'{pontos}</div></div>')


# ---------------------------------------------------------------------------
# Gráficos (Plotly)
# ---------------------------------------------------------------------------
def estilo(fig: go.Figure, altura: int, legenda: bool = True) -> go.Figure:
    fig.update_layout(
        height=altura, template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONTE, size=13, color=COR["texto"]), margin=dict(l=8, r=8, t=36 if legenda else 12, b=8),
        hoverlabel=dict(bgcolor="white", bordercolor=COR["linha"], font=dict(family=FONTE, color="#1B2621")),
        showlegend=legenda, legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(size=12.5),
                                        bgcolor="rgba(0,0,0,0)"),
        separators=",.")
    fig.update_xaxes(showgrid=False, linecolor=COR["linha"], ticks="outside", tickcolor=COR["linha"])
    fig.update_yaxes(gridcolor=COR["grade"], zeroline=False, title_font=dict(size=12, color=COR["cinza"]))
    return fig


def mostrar(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False, "locale": "pt-BR"})


def grafico_historico(ctx: dict, res: list[dict] | None) -> go.Figure:
    mod = ctx["modelo"]
    eixo = [rotulo(x) for x in mod["mes"]]
    fig = go.Figure()
    idx_teste = [i for i, p in enumerate(mod["papel"]) if p == "teste"]
    if idx_teste:
        fig.add_vrect(x0=idx_teste[0] - 0.5, x1=idx_teste[-1] + 0.5, fillcolor=COR["teste"], opacity=0.09,
                      line_width=0, annotation_text="Teste", annotation_position="top left",
                      annotation_font=dict(color="#7A5310", size=12))
    fig.add_trace(go.Scatter(x=eixo, y=mod["fob"], mode="lines+markers", name="Preço FOB praticado",
                             line=dict(color=COR["pinho"], width=2.6), marker=dict(size=5, color=COR["pinho"]),
                             hovertemplate="%{x}: %{y:,.2f} €/t<extra></extra>"))
    if res:
        mes = mod["mes"].iloc[-1] if len(mod) else ss.sim["ref"]
        while mes < ss.sim["alvo"]:
            mes = m.soma_mes(mes, 1)
            eixo.append(rotulo(mes))
        x = [rotulo(ss.sim["ref"]), rotulo(ss.sim["alvo"])]
        pess, base, otim = res
        fig.add_trace(go.Scatter(x=x, y=[otim["p"]["ref_fob"], otim["p"]["preco"]], mode="lines",
                                 line=dict(color=COR["sobe"], width=1, dash="dot"), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=x, y=[pess["p"]["ref_fob"], pess["p"]["preco"]], mode="lines", fill="tonexty",
                                 fillcolor="rgba(36,73,58,0.10)", line=dict(color=COR["desce"], width=1, dash="dot"),
                                 name="Faixa entre pessimista e otimista", hoverinfo="skip"))
        for r in res:
            fig.add_trace(go.Scatter(
                x=[x[1]], y=[r["p"]["preco"]], mode="markers", name=f"{r['nome']}: {fmt(r['p']['preco'])} €/t",
                marker=dict(size=11 if r["chave"] == "base" else 9, color=CEN_COR[r["chave"]],
                            line=dict(color="white", width=1.5)),
                hovertemplate=f"{r['nome']}: %{{y:,.2f}} €/t<extra></extra>"))
        fig.add_trace(go.Scatter(x=x, y=[base["p"]["ref_fob"], base["p"]["preco"]], mode="lines",
                                 line=dict(color=COR["pinho"], width=2, dash="dash"), showlegend=False, hoverinfo="skip"))
        fig.update_xaxes(categoryorder="array", categoryarray=eixo)
    estilo(fig, 400)
    fig.update_yaxes(title_text="€/t")
    fig.update_layout(hovermode="closest", legend_traceorder="normal")
    return fig


def grafico_ponte(p: dict) -> go.Figure:
    nomes = ["Referência"] + [c["nome"] for c in p["comp"]] + ["Projetado"]
    valores = [p["ref_fob"]] + [c["valor"] for c in p["comp"]] + [0]
    fig = go.Figure(go.Waterfall(
        x=nomes, y=valores, measure=["absolute"] + ["relative"] * len(p["comp"]) + ["total"],
        text=[fmt(p["ref_fob"])] + [fmt_s(c["valor"]) for c in p["comp"]] + [fmt(p["preco"])],
        textposition="outside", textfont=dict(family=FONTE, size=13),
        increasing=dict(marker=dict(color=COR["sobe"])), decreasing=dict(marker=dict(color=COR["desce"])),
        totals=dict(marker=dict(color=COR["pinho"])), connector=dict(line=dict(color=COR["cinza"], dash="dot", width=1)),
        hovertemplate="%{x}: %{text} €/t<extra></extra>"))
    vals = [p["ref_fob"], p["preco"]]
    acum = p["ref_fob"]
    for c in p["comp"]:
        acum += c["valor"]
        vals.append(acum)
    folga = max(5, (max(vals) - min(vals)) * 0.6)
    estilo(fig, 340, legenda=False)
    fig.update_layout(yaxis_title="€/t", yaxis_range=[min(vals) - folga, max(vals) + folga * 0.7])
    return fig


# ---------------------------------------------------------------------------
# Páginas de uso diário
# ---------------------------------------------------------------------------
def pagina_painel(ctx: dict) -> None:
    garantir_alvo()
    cabecalho("Painel", "Visão rápida do preço FOB: ajuste o mercado esperado e veja a faixa de preço "
                        "para o mês de embarque.")
    if (len(ctx["modelo"]), len(ctx["treino"]), len(ctx["teste"])) != (33, 29, 4):
        st.warning(f"A divisão atual ({len(ctx['modelo'])} = {len(ctx['treino'])} + {len(ctx['teste'])}) "
                   "difere da metodologia do TCC (33 = 29 + 4). Revise o período em Configurações.")
    res, erro = calcular_tres(ctx)
    if erro:
        st.error(erro)
    else:
        faixa_precos(res)

    with st.container(border=True):
        secao("Mercado esperado", f"Valores para o mês projetado. O ponto de partida é o preço praticado em "
                                  f"{rotulo(ss.sim['ref'])}; para mudar a referência, use o Simulador.")
        c0, c1, c2, c3, c4 = st.columns([1.1, 1, 1, 1, 1])
        opcoes = opcoes_alvo(ss.sim["ref"])
        ss.sim["alvo"] = c0.selectbox("Mês projetado", opcoes, index=opcoes.index(ss.sim["alvo"]), format_func=rotulo)
        with c1:
            campo("Gás TTF (US$/MMBtu)", ss.sim, "gas", "p", min_value=0.0, step=0.5, format="%.2f")
        with c2:
            campo("Brent (US$/bbl)", ss.sim, "pet", "p", min_value=0.0, step=1.0, format="%.2f")
        with c3:
            campo("Frio vs. normal (%)", ss.sim, "hdd_desvio", "p", min_value=-100.0, step=5.0, format="%.0f",
                  help="Quanto o mês será mais frio ou mais ameno que a média histórica do mesmo mês. "
                       "0 = normal; +20 = 20% mais frio; −20 = 20% mais ameno.")
        with c4:
            campo("Variação do frete (%)", ss.sim, "frete_var", "p", min_value=-100.0, step=5.0, format="%.0f",
                  help="Variação acumulada do índice de frete entre a referência e o mês projetado.")
        st.page_link(PAGINAS["simulador"], label="Detalhar no simulador: amplitude, custo do frete e memória de cálculo",
                     icon=":material/arrow_forward:")

    with st.container(border=True):
        secao("Histórico e projeção", "Preço FOB praticado no período do modelo. A área sombreada marca os meses "
                                      "de teste; à direita, a faixa entre os cenários pessimista e otimista.")
        mostrar(grafico_historico(ctx, None if erro else res))


def pagina_simulador(ctx: dict) -> None:
    garantir_alvo()
    cabecalho("Simulador", "Informe como o mercado deve estar no mês projetado. O preço é recalculado a cada "
                           "alteração, a partir do último preço praticado.")
    df = ctx["df"].set_index("mes")
    esq, dir_ = st.columns([1, 1.55], gap="large")
    with esq:
        with st.container(border=True):
            secao("Período")
            refs = opcoes_ref(ctx)
            if ss.sim["ref"] not in refs:
                ss.sim["ref"] = refs[-1]
                garantir_alvo()
            p1, p2 = st.columns(2)
            nova_ref = p1.selectbox("Mês de referência", refs, index=refs.index(ss.sim["ref"]),
                                    format_func=lambda x: f"{rotulo(x)} · {fmt(df.loc[x, 'fob'])} €/t",
                                    help="Último preço praticado: ponto de partida da projeção.")
            if nova_ref != ss.sim["ref"]:
                mudar_ref(nova_ref, ctx)
                st.rerun()
            ss.sim["alvo"] = p2.selectbox("Mês projetado", opcoes_alvo(ss.sim["ref"]),
                                          index=opcoes_alvo(ss.sim["ref"]).index(ss.sim["alvo"]), format_func=rotulo,
                                          help="Mês de embarque. Define qual média histórica de HDD é o inverno normal.")
        ref = df.loc[ss.sim["ref"]]
        with st.container(border=True):
            secao("Mercado no mês projetado", "Estes valores formam o cenário base.")
            m1, m2 = st.columns(2)
            with m1:
                campo("Gás natural TTF (US$/MMBtu)", ss.sim, "gas", "s", min_value=0.0, step=0.5, format="%.2f")
                variacao(ss.sim["gas"], ref["gas"], "US$/MMBtu")
            with m2:
                campo("Petróleo Brent (US$/bbl)", ss.sim, "pet", "s", min_value=0.0, step=1.0, format="%.2f")
                variacao(ss.sim["pet"], ref["pet"], "US$/bbl")
            m3, m4 = st.columns(2)
            with m3:
                campo("Frio vs. normal (%)", ss.sim, "hdd_desvio", "s", min_value=-100.0, step=5.0, format="%.0f",
                      help="Quanto o mês será mais frio ou mais ameno que a média histórica do mesmo mês. "
                           "0 = normal; +20 = 20% mais frio; −20 = 20% mais ameno.")
                norm = m.hdd_normal(ctx["df"], m.mes_do_ano(ss.sim["alvo"]))
                if norm:
                    st.html(f'<p class="var">Normal: {e(fmt(norm["valor"], 1))} → '
                            f'<b>{e(fmt(norm["valor"] * (1 + ss.sim["hdd_desvio"] / 100), 1))}</b> graus-dia</p>')
            with m4:
                campo("Variação do frete (%)", ss.sim, "frete_var", "s", min_value=-100.0, step=5.0, format="%.0f",
                      help="Variação acumulada do índice de frete entre o mês de referência e o mês projetado.")
            st.caption("Carvão mineral não entra no cálculo (excluído na Seção 3.4.5).")

            def _manter():
                ss.sim.update({"gas": float(ref["gas"]), "pet": float(ref["pet"]), "hdd_desvio": 0.0, "frete_var": 0.0})
                limpar_widgets("gas", "pet", "hdd_desvio", "frete_var")
            st.button("Repetir o mercado da referência", on_click=_manter, icon=":material/restart_alt:",
                      help="Gás e Brent iguais aos do mês de referência, frio normal e frete estável.")

        a = ss.sim["amp"]
        with st.expander(f"Amplitude dos cenários · gás ±{fmt(a['gas'], 0)}%, Brent ±{fmt(a['pet'], 0)}%, "
                         f"frio ±{fmt(a['hdd'], 0)} p.p., frete ±{fmt(a['frete'], 0)} p.p.",
                         icon=":material/unfold_more:"):
            st.caption("O pessimista e o otimista aplicam estas variações sobre o cenário base, do ponto de vista "
                       "do exportador. Valores iniciais: exemplos do TCC.")
            a1, a2 = st.columns(2)
            with a1:
                campo("Gás natural (± %)", ss.sim["amp"], "gas", "a", min_value=0.0, step=5.0, format="%.0f")
                campo("Frio (± p.p.)", ss.sim["amp"], "hdd", "a", min_value=0.0, step=5.0, format="%.0f")
            with a2:
                campo("Petróleo (± %)", ss.sim["amp"], "pet", "a", min_value=0.0, step=5.0, format="%.0f")
                campo("Frete (± p.p.)", ss.sim["amp"], "frete", "a", min_value=0.0, step=5.0, format="%.0f")

        cf = ss.frete["FC"] / (ss.frete["QC"] * ss.frete["E"]) if ss.frete["QC"] and ss.frete["E"] else float("nan")
        with st.expander(f"Custo do frete por tonelada · {fmt(cf)} €/t", icon=":material/directions_boat:"):
            st.caption("Equação 17. Valores iniciais = exemplo ilustrativo do TCC; substitua pela cotação vigente.")
            campo("Frete por contêiner até a Europa (US$)", ss.frete, "FC", "f", min_value=0.0, step=50.0, format="%.2f")
            f1, f2 = st.columns(2)
            with f1:
                campo("Pellet por contêiner (t)", ss.frete, "QC", "f", min_value=0.1, step=0.5, format="%.1f")
            with f2:
                campo("Câmbio (US$ por €)", ss.frete, "E", "f", min_value=0.01, step=0.01, format="%.2f")

        with st.popover("Salvar como cenário", icon=":material/bookmark_add:", width="stretch"):
            nome = st.text_input("Nome do cenário", value=f"Cenário {len(ss.cen) + 1}")
            if st.button("Salvar na página Cenários", type="primary"):
                nova = pd.DataFrame([{"nome": nome.strip() or f"Cenário {len(ss.cen) + 1}", "gas": ss.sim["gas"],
                                      "pet": ss.sim["pet"], "hdd_desvio": ss.sim["hdd_desvio"],
                                      "frete_var": ss.sim["frete_var"]}])
                ss.cen = pd.concat([ss.cen, nova], ignore_index=True)
                ss.cen_fonte, ss.cen_versao = ss.cen.copy(), ss.cen_versao + 1
                st.toast(f"Cenário “{nome}” salvo. Veja em Cenários.", icon=":material/check_circle:")

    with dir_:
        res, erro = calcular_tres(ctx)
        if erro:
            st.error(erro)
            return
        faixa_precos(res)
        if diferencas():
            orig = [m.projetar(ctx_original(), r["entrada"], ss.frete) for r in res]
            if any("erro" in o for o in orig):
                st.info("Com os parâmetros originais do TCC, esta simulação não pôde ser calculada.",
                        icon=":material/info:")
            else:
                st.info("Com os parâmetros originais do TCC, os mesmos valores dariam "
                        + ", ".join(f"{r['nome'].lower()} {fmt(o['preco'])} €/t" for r, o in zip(res, orig)) + ".",
                        icon=":material/info:")
        if ss.cfg["modelo"] == "multipla":
            st.warning("Modelo alternativo em uso. O TCC adotou a Equação 19; a regressão múltipla serve só para "
                       "comparação.", icon=":material/warning:")

        st.write("")
        nomes = {r["chave"]: r["nome"] for r in res}
        escolha = st.segmented_control("Detalhar o cenário", list(nomes), default=ss.get("ver", "base"),
                                       format_func=nomes.get, key="seg_ver")
        ss.ver = escolha or ss.get("ver", "base")
        sel = next(r for r in res if r["chave"] == ss.ver)
        p = sel["p"]
        t1, t2, t3 = st.tabs(["Ponte do preço", "Memória de cálculo", "Entradas dos três cenários"])
        with t1:
            st.caption(f"Como o preço sai de {fmt(p['ref_fob'])} €/t e chega a {fmt(p['preco'])} €/t no cenário "
                       f"{sel['nome'].lower()}.")
            mostrar(grafico_ponte(p))
        with t2:
            memoria = pd.DataFrame(
                [{"Componente": "Preço de referência", "Cálculo": f"P_FOB,ref ({rotulo(p['ref_mes'])})", "€/t": fmt(p["ref_fob"])}]
                + [{"Componente": c["nome"], "Cálculo": c["calculo"], "€/t": fmt_s(c["valor"])} for c in p["comp"]]
                + [{"Componente": "Preço projetado", "Cálculo": f"{fmt(p['ref_fob'])} "
                    + " ".join(("− " + fmt(-c["valor"])) if c["valor"] < 0 else ("+ " + fmt(c["valor"])) for c in p["comp"]),
                    "€/t": fmt(p["preco"])}])
            st.dataframe(memoria, hide_index=True, width="stretch")
            if p["modelo"] == "eq19":
                sinal = "−" if sel["entrada"]["hdd_desvio"] < 0 else "+"
                st.caption(f"HDD projetado = normal de {m.MESES_LONGOS[m.mes_do_ano(ss.sim['alvo']) - 1]} "
                           f"({fmt(p['normal']['valor'], 1)}, média de {', '.join(rotulo(x) for x in p['normal']['meses'])}) "
                           f"× (1 {sinal} {fmt(abs(sel['entrada']['hdd_desvio']), 0)}%) = {fmt(p['hdd_proj'], 1)} graus-dia. "
                           f"C_F = {fmt(ss.frete['FC'])} / ({fmt(ss.frete['QC'], 1)} × {fmt(ss.frete['E'])}) = "
                           f"{fmt(p['cf'])} €/t. Coeficientes: {m.FONTES_COEF[ss.cfg['fonte_coef']].lower()}.")
            else:
                st.caption(f"Regressão múltipla: HDD e frete comparados com {rotulo(p['ref_mes'])} "
                           f"({fmt(p['ref_hdd'], 1)} graus-dia; {fmt(p['ref_dfr'], 1)}%).")
        with t3:
            tabela = pd.DataFrame({
                "Variável": ["Gás natural (US$/MMBtu)", "Petróleo Brent (US$/bbl)", "HDD projetado (graus-dia)",
                             "Variação do frete", "Preço projetado (€/t)"],
                **{r["nome"]: [fmt(r["entrada"]["gas"]), fmt(r["entrada"]["pet"]), fmt(r["p"]["hdd_proj"], 1),
                               f"{fmt_s(r['entrada']['frete_var'], 1)}%", fmt(r["p"]["preco"])] for r in res}})
            st.dataframe(tabela, hide_index=True, width="stretch")


def pagina_cenarios(ctx: dict) -> None:
    garantir_alvo()
    cabecalho("Cenários", "Compare hipóteses de mercado lado a lado. Cenários não têm probabilidade associada: "
                          "são hipóteses, não previsões de ocorrência.")
    df = ctx["df"].set_index("mes")
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.2, 1, 1, 1], vertical_alignment="bottom")
        refs = opcoes_ref(ctx)
        nova_ref = c1.selectbox("Mês de referência", refs,
                                index=refs.index(ss.sim["ref"]) if ss.sim["ref"] in refs else len(refs) - 1,
                                format_func=lambda x: f"{rotulo(x)} · {fmt(df.loc[x, 'fob'])} €/t")
        if nova_ref != ss.sim["ref"]:
            mudar_ref(nova_ref, ctx)
            st.rerun()
        ss.sim["alvo"] = c2.selectbox("Mês projetado", opcoes_alvo(ss.sim["ref"]),
                                      index=opcoes_alvo(ss.sim["ref"]).index(ss.sim["alvo"]), format_func=rotulo)
        with c3.popover("Gerar a partir da referência", icon=":material/auto_awesome:", width="stretch"):
            st.caption("Substitui os cenários atuais por pessimista, base e otimista: gás e Brent ±10%, "
                       "frio ±30% e frete ±20%, como nos exemplos do TCC.")
            if st.button("Gerar cenários", type="primary"):
                r = df.loc[ss.sim["ref"]]
                ss.cen = pd.DataFrame([
                    {"nome": "Pessimista", "gas": round(r["gas"] * 0.9, 2), "pet": round(r["pet"] * 0.9, 2), "hdd_desvio": -30.0, "frete_var": 20.0},
                    {"nome": "Base", "gas": r["gas"], "pet": r["pet"], "hdd_desvio": 0.0, "frete_var": 0.0},
                    {"nome": "Otimista", "gas": round(r["gas"] * 1.1, 2), "pet": round(r["pet"] * 1.1, 2), "hdd_desvio": 30.0, "frete_var": -20.0}])
                ss.cen_fonte, ss.cen_versao = ss.cen.copy(), ss.cen_versao + 1
                st.rerun()
        with c4.popover("Restaurar originais", icon=":material/history:", width="stretch"):
            st.caption("Os cenários atuais serão substituídos pelos três cenários originais.")
            if st.button("Restaurar cenários", type="primary"):
                ss.cen = pd.DataFrame(m.CENARIOS_ORIGINAIS)
                ss.cen_fonte, ss.cen_versao = ss.cen.copy(), ss.cen_versao + 1
                st.rerun()

    secao("Hipóteses", "Edite as células. Para adicionar, use a última linha; para excluir, marque a caixa à "
                       "esquerda da linha e pressione Delete.")
    editado = st.data_editor(
        ss.cen_fonte, key=f"ed_cen_{ss.cen_versao}", num_rows="dynamic", hide_index=True, width="stretch",
        column_config={
            "nome": st.column_config.TextColumn("Cenário", required=True),
            "gas": st.column_config.NumberColumn("Gás natural (US$/MMBtu)", min_value=0.0, format="%.2f", required=True),
            "pet": st.column_config.NumberColumn("Petróleo Brent (US$/bbl)", min_value=0.0, format="%.2f", required=True),
            "hdd_desvio": st.column_config.NumberColumn("Frio vs. normal (%)", min_value=-100.0, format="%.0f", required=True),
            "frete_var": st.column_config.NumberColumn("Variação do frete (%)", format="%.0f", required=True)})
    ss.cen = editado[COLS_CENARIO].dropna(how="all").reset_index(drop=True)
    st.caption(f"Frete calculado com {fmt(ss.frete['FC'])} US$ por contêiner, {fmt(ss.frete['QC'], 1)} t e câmbio "
               f"{fmt(ss.frete['E'])}. Para alterar, use o Simulador.")
    mod = bool(diferencas())
    linhas, ok = [], []
    for _, c in ss.cen.iterrows():
        ent = {"ref": ss.sim["ref"], "alvo": ss.sim["alvo"], "gas": c["gas"], "pet": c["pet"],
               "hdd_desvio": c["hdd_desvio"], "frete_var": c["frete_var"]}
        p = m.projetar(ctx, ent, ss.frete)
        if "erro" in p:
            linhas.append({"Cenário": c["nome"], "Preço projetado": p["erro"]})
            continue
        ok.append((c["nome"], p))
        linha = {"Cenário": c["nome"], "HDD proj.": fmt(p["hdd_proj"], 1)}
        linha.update({f"Efeito {x['nome'].split(' (')[0].lower()}": fmt_s(x["valor"]) for x in p["comp"]})
        linha.update({"Preço projetado": fmt(p["preco"]), "Δ €/t": fmt_s(p["delta"]), "Δ %": f"{fmt_s(p['delta_pct'], 1)}%"})
        if mod:
            po = m.projetar(ctx_original(), ent, ss.frete)
            linha["Com parâmetros do TCC"] = "—" if "erro" in po else fmt(po["preco"])
        linhas.append(linha)
    with st.container(border=True):
        secao("Comparação", (f"Referência: {rotulo(ss.sim['ref'])}, {fmt(ok[0][1]['ref_fob'])} €/t. Projeção para "
                             f"{rotulo(ss.sim['alvo'])}. Valores em €/t, exceto quando indicado.") if ok else None)
        if ok:
            g1, g2 = st.columns(2)
            ref_fob = ok[0][1]["ref_fob"]
            f1 = go.Figure(go.Bar(x=[n for n, _ in ok], y=[p["preco"] for _, p in ok],
                                  marker_color=[COR["sobe"] if p["delta"] >= 0.005 else (COR["desce"] if p["delta"] <= -0.005 else COR["cinza"]) for _, p in ok],
                                  text=[fmt(p["preco"]) for _, p in ok], textposition="outside", name="Preço projetado",
                                  hovertemplate="%{x}: %{text} €/t<extra></extra>"))
            f1.add_hline(y=ref_fob, line_dash="dash", line_color=COR["ocre"],
                         annotation_text=f"Referência {fmt(ref_fob)}", annotation_position="top left",
                         annotation_font=dict(color="#7A5310", size=12))
            minimo = min([p["preco"] for _, p in ok] + [ref_fob])
            estilo(f1, 320, legenda=False)
            f1.update_layout(yaxis_title="€/t", title=dict(text="Preço projetado", font=dict(size=14), x=0),
                             margin=dict(t=40), yaxis_range=[max(0, minimo - 25), max([p["preco"] for _, p in ok] + [ref_fob]) + 20])
            with g1:
                mostrar(f1)
            f2 = go.Figure()
            for i, (nome_c, cor) in enumerate(zip(["Gás natural", "Petróleo", "Clima (HDD)", "Frete"],
                                                  [COR["pinho"], COR["pinho_claro"], COR["azul"], COR["ocre"]])):
                f2.add_trace(go.Bar(x=[n for n, _ in ok], y=[p["comp"][i]["valor"] for _, p in ok], name=nome_c,
                                    marker_color=cor, hovertemplate=f"{nome_c}: %{{y:+,.2f}} €/t<extra></extra>"))
            estilo(f2, 320)
            f2.update_layout(barmode="relative", yaxis_title="€/t sobre a referência",
                             title=dict(text="Efeito de cada variável", font=dict(size=14), x=0, y=0.98),
                             legend=dict(y=-0.12, yanchor="top"), margin=dict(t=40, b=40))
            f2.add_hline(y=0, line_color=COR["linha"])
            with g2:
                mostrar(f2)
        st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")

def _conf(valor, doc, d) -> str:
    if not (m.num(valor) and m.num(doc)):
        return "—"
    return "✓" if round(float(valor), d) == round(float(doc), d) else "≠"


def tabela_coef(res: dict, termos: list[tuple[str, str, int]], doc_b: dict | None, doc_p: dict | None,
                comparar: bool, vif: dict | None = None) -> None:
    if "erro" in res:
        st.error(res["erro"])
        return
    linhas = []
    for k, nome, d in termos:
        linha = {"Termo": nome, "β": fmt(res["b"][k], d), "Erro-padrão": fmt(res["ep"][k], 4),
                 "t": fmt(res["t"][k], 2), "p-valor": fmt_p(res["p"][k]),
                 "IC 95%": f"{fmt(res['ic'][k][0])} a {fmt(res['ic'][k][1])}"}
        if vif is not None:
            linha["VIF"] = "—" if k == "const" else fmt(vif.get(k), 2)
        if comparar:
            bd = (doc_b or {}).get(k)
            pd_ = (doc_p or {}).get(k)
            linha.update({"β no TCC": fmt(bd, d) if m.num(bd) else "—",
                          "p no TCC": fmt_p(pd_) if m.num(pd_) else "—", "Confere": _conf(res["b"][k], bd, d)})
        linhas.append(linha)
    st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
    st.caption(f"R² {fmt(res['r2'], 3)} · R² ajustado {fmt(res['r2aj'], 3)} · {res['n']} observações · "
               f"{res['gl']} graus de liberdade · {rotulo(res['meses'][0])} a {rotulo(res['meses'][1])}")


def pagina_modelos(ctx: dict) -> None:
    cabecalho("Modelos estatísticos", "Regressões recalculadas a partir da base histórica, ao lado dos valores "
                                      "publicados no TCC. “Confere” mostra ✓ quando os dois coincidem nas mesmas casas decimais.")
    opc = {"amostra": f"{len(ctx['modelo'])} meses (estimação do TCC)", "treino": f"{len(ctx['treino'])} meses (treinamento)"}
    am = st.segmented_control("Amostra das estimativas", list(opc), default="amostra", format_func=opc.get,
                              key="seg_amostra") or "amostra"
    e_ = ctx["est"][am]
    comparar = am == "amostra"
    T = m.TCC
    st.caption(f"{e_['n']} observações, de {rotulo(e_['meses'][0])} a {rotulo(e_['meses'][1])}. "
               f"Os {len(ctx['teste'])} meses de teste nunca entram na amostra de treinamento.")
    t1, t2, t3 = st.tabs(["Correlações", "Modelos usados na projeção", "Modelos avaliados e não adotados"])
    with t1:
        situacao = {"gas": "Usada na projeção", "pet": "Usada na projeção", "car": "Excluída (Seção 3.4.5)",
                    "hdd": "Efeito medido no preço alemão", "dfr": "Netback (não estimado)"}
        linhas = []
        for k, (nome, unid) in m.VARIAVEIS.items():
            linha = {"Variável": nome, "Unidade": unid, "r recalculado": fmt(e_["corr"][k], 3)}
            if comparar:
                linha.update({"r no TCC": fmt(T["correlacoes"][k], 3), "Confere": _conf(e_["corr"][k], T["correlacoes"][k], 3)})
            linha.update({"Sinal esperado": "Negativo" if k == "dfr" else "Positivo", "Situação no modelo": situacao[k]})
            linhas.append(linha)
        secao("Correlação com o preço FOB")
        st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
        with st.expander("Correlação entre as variáveis explicativas"):
            cx = e_["corr_x"].copy()
            cx.index = cx.columns = [m.VARIAVEIS[k][0] for k in cx.columns]
            st.dataframe(cx.map(lambda v: fmt(v, 3)), width="stretch")
    with t2:
        with st.container(border=True):
            secao("Sensibilidade ao gás natural", "Regressão linear simples (Equação 12), usada na Equação 19.")
            st.latex(r"P_{FOB,t} = \beta_0 + \beta_{\text{GÁS}}\cdot \text{GÁS}_t + \varepsilon_t")
            tabela_coef(e_["simples"]["gas"], [("const", "Intercepto (β₀)", 2), ("gas", "Gás natural (β_GÁS)", 4)],
                        {"const": T["simples"]["gas"]["b0"], "gas": T["simples"]["gas"]["b1"]}, None, comparar)
        with st.container(border=True):
            secao("Sensibilidade ao petróleo", "Regressão linear simples (Equação 13), usada na Equação 19.")
            st.latex(r"P_{FOB,t} = \beta_0 + \beta_{PET}\cdot PET_t + \varepsilon_t")
            tabela_coef(e_["simples"]["pet"], [("const", "Intercepto (β₀)", 2), ("pet", "Petróleo (β_PET)", 4)],
                        {"const": T["simples"]["pet"]["b0"], "pet": T["simples"]["pet"]["b1"]}, {"pet": T["simples"]["pet"]["p"]}, comparar)
            if am == "treino":
                st.caption("No TCC, com os 29 meses de treinamento: β = 0,143; p = 0,506 (Seção 3.4.2).")
        with st.container(border=True):
            secao("Efeito do clima", "Regressão do preço alemão (Equações 14 a 16), usada na Equação 19.")
            st.latex(r"P_{DE,t} = \beta_0 + \beta_1 \text{GÁS}_t + \beta_2 PET_t + \beta_{HDD,DE}\cdot HDD_t + \varepsilon_t")
            tabela_coef(e_["de"], [("const", "Intercepto", 2), ("gas", "Gás natural", 4), ("pet", "Petróleo", 4),
                                   ("hdd", "HDD (β_HDD,DE)", 4)], T["multipla_de"]["b"], T["multipla_de"]["p"], comparar)
            if "erro" not in e_["de"] and m.num(e_["indice"]):
                st.latex(r"\hat{I} = %s \qquad \beta_{HDD,FOB} = \frac{\beta_{HDD,DE}}{\hat{I}} = %s"
                         % (fmt(e_["indice"], 4), fmt(e_["de"]["b"]["hdd"] / e_["indice"], 4)))
                st.caption(f"Índice entre {fmt(e_['idx_min'])} e {fmt(e_['idx_max'])} no período."
                           + (" TCC: Î = 2,371 (entre 1,89 e 3,04); β_HDD,FOB = 0,0408." if comparar else ""))
    with t3:
        with st.container(border=True):
            secao("Regressão múltipla do preço FOB", "Não adotada (Seção 3.4.2).")
            st.latex(r"P_{FOB,t} = \beta_0 + \beta_1 \text{GÁS}_t + \beta_2 PET_t + \beta_3 HDD_t + \beta_4 \Delta F_t + \varepsilon_t")
            tabela_coef(e_["multipla"], [("const", "Intercepto", 4), ("gas", "Gás natural", 4), ("pet", "Petróleo", 4),
                                         ("hdd", "HDD médio", 4), ("dfr", "Variação do frete (%)", 4)],
                        T["multipla_fob"]["b"], T["multipla_fob"]["p"], comparar, vif=e_["multipla"].get("vif", {}))
            st.caption("Petróleo, HDD e frete apresentam sinal contrário ao esperado e não são significativos; "
                       "por isso o TCC adotou as regressões simples.")
        with st.container(border=True):
            secao("Diagnóstico das demais variáveis", "Regressões simples e com controle de tendência (Seções 3.4.5 a 3.4.7).")
            decisao = {"car": "Excluído: sinal inverte com a tendência", "hdd": "Efeito medido no preço alemão",
                       "dfr": "Aplicado por netback, sem coeficiente", "gas": "Mantido; efeito pode estar superestimado",
                       "pet": "Mantido; significativo com tendência"}
            linhas = []
            for k in ("car", "hdd", "dfr", "gas", "pet"):
                s, t = e_["simples"][k], e_["tendencia"].get(k)
                linha = {"Variável": m.VARIAVEIS[k][0], "β simples": fmt(s["b"][k], 4) if "erro" not in s else "—",
                         "p": fmt_p(s["p"][k]) if "erro" not in s else "—"}
                if comparar:
                    linha["β simples no TCC"] = fmt(T["simples"][k]["b1"], 3 if k == "car" else 4)
                linha.update({"β com tendência": fmt(t["b"][k], 3) if t and "erro" not in t else "—",
                              "p (tendência)": fmt_p(t["p"][k]) if t and "erro" not in t else "—"})
                if comparar:
                    linha["β tendência no TCC"] = fmt(T["tendencia"][k], 3) if k in T["tendencia"] else "—"
                linha["Decisão"] = decisao[k]
                linhas.append(linha)
            st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
            st.caption(f"Tendência temporal: t = 1 no primeiro mês da amostra. Correlação com o tempo: carvão "
                       f"{fmt(e_['corr_tempo']['car'], 3)}; preço FOB {fmt(e_['corr_tempo']['fob'], 3)}.")


def pagina_validacao(ctx: dict) -> None:
    tr, te = ctx["treino"], ctx["teste"]
    if tr.empty or te.empty:
        cabecalho("Validação", "Erro de previsão fora da amostra.")
        st.error("Não há meses suficientes para treinamento e teste. Revise o período em Configurações.")
        return
    cabecalho("Validação", f"Coeficientes estimados só com os {len(tr)} meses de treinamento "
                           f"({rotulo(tr['mes'].iloc[0])} a {rotulo(tr['mes'].iloc[-1])}). Os {len(te)} meses de teste "
                           f"({rotulo(te['mes'].iloc[0])} a {rotulo(te['mes'].iloc[-1])}) servem apenas para medir o erro.")
    v = m.validar(ctx)
    for aviso in v["avisos"]:
        st.warning(aviso)
    met, T = v["metricas"], m.TCC
    c = st.columns(4)
    for col, (k, nome) in zip(c, [("simples", "MAPE · regressão simples (adotada)"), ("multipla", "MAPE · regressão múltipla"),
                                  ("ingenuo", "MAPE · modelo ingênuo")]):
        with col.container(border=True):
            st.metric(nome, f"{fmt(met[k]['mape'])}%" if met[k] else "—",
                      help="Erro percentual absoluto médio nos meses de teste (Equação 8).")
            st.caption(f"Publicado no TCC: {fmt(T['mape'][k], 1)}%")
    with c[3].container(border=True):
        st.metric("Meses avaliados", len(v["tabela"]))
        st.caption("Previsão de um mês à frente")
    tab = v["tabela"]
    with st.container(border=True):
        secao("Observado e estimado", "Cada previsão parte do preço praticado no mês anterior e soma o efeito da "
                                      "variação das variáveis naquele mês.")
        contexto_meses = ctx["modelo"][ctx["modelo"]["mes"] >= m.soma_mes(te["mes"].iloc[0], -6)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=[rotulo(x) for x in contexto_meses["mes"]], y=contexto_meses["fob"], name="Observado",
                                 mode="lines+markers", line=dict(color=COR["pinho"], width=2.6),
                                 hovertemplate="Observado: %{y:,.2f} €/t<extra></extra>"))
        for k, nome, cor, traco in [("simples", "Regressão simples", COR["ocre"], "dash"),
                                    ("multipla", "Regressão múltipla", COR["azul"], "dot"),
                                    ("ingenuo", "Ingênuo", COR["cinza"], "longdash")]:
            fig.add_trace(go.Scatter(x=[rotulo(x) for x in tab["mes"]], y=tab[k], name=nome, mode="lines+markers",
                                     line=dict(color=cor, dash=traco), hovertemplate=f"{nome}: %{{y:,.2f}} €/t<extra></extra>"))
        estilo(fig, 360)
        fig.update_layout(yaxis_title="€/t", hovermode="x unified")
        mostrar(fig)
    t1, t2, t3 = st.tabs(["Indicadores de erro", "Resultado mês a mês", "Coeficientes do treinamento"])
    with t1:
        st.dataframe(pd.DataFrame([{"Método": nome, "MAE (€/t)": fmt(met[k]["mae"]) if met[k] else "—",
                                    "RMSE (€/t)": fmt(met[k]["rmse"]) if met[k] else "—",
                                    "MAPE": f"{fmt(met[k]['mape'])}%" if met[k] else "—",
                                    "MAPE no TCC": f"{fmt(T['mape'][k], 1)}%",
                                    "Confere": _conf(met[k]["mape"], T["mape"][k], 1) if met[k] else "—"}
                                   for k, nome in [("simples", "Regressão simples (gás e petróleo)"),
                                                   ("multipla", "Regressão múltipla (4 variáveis)"),
                                                   ("ingenuo", "Modelo ingênuo")]]),
                     hide_index=True, width="stretch")
        st.caption(f"Com apenas {len(tab)} meses de teste, diferenças de 0,1 ponto percentual não permitem distinguir os "
                   "métodos (Seção 3.4.2). Na regressão simples, o TCC testou só gás e petróleo; os componentes de clima "
                   "e frete da Equação 19 não foram avaliados fora da amostra.")
    with t2:
        linhas = []
        for _, r in tab.iterrows():
            linha = {"Mês": rotulo(r["mes"]), "Observado": fmt(r["observado"]), "Preço anterior": fmt(r["anterior"])}
            for k, nome in (("simples", "Simples"), ("multipla", "Múltipla"), ("ingenuo", "Ingênuo")):
                linha[nome] = fmt(r[k])
                linha[f"Erro {nome.lower()}"] = fmt_s(r["observado"] - r[k])
                linha[f"Erro % {nome.lower()}"] = f"{fmt(abs((r['observado'] - r[k]) / r['observado']) * 100)}%"
            linhas.append(linha)
        st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
        st.caption("Erro = observado − estimado (€/t). Erro % = |erro| / observado. "
                   "MAE (Equação 7) e MAPE (Equação 8) são as médias desses erros.")
    with t3:
        est = ctx["est"]["treino"]
        linhas = [{"Modelo": "Simples", "Termo": m.VARIAVEIS[k][0], "β": fmt(v["b_simples"][k], 4),
                   "p-valor": fmt_p(est["simples"][k]["p"][k]), "R²": fmt(est["simples"][k]["r2"], 3)} for k in ("gas", "pet")]
        if v["b_multipla"]:
            linhas += [{"Modelo": "Múltipla", "Termo": m.VARIAVEIS[k][0], "β": fmt(v["b_multipla"][k], 4),
                        "p-valor": fmt_p(est["multipla"]["p"][k]), "R²": fmt(est["multipla"]["r2"], 3) if k == "gas" else ""}
                       for k in ("gas", "pet", "hdd", "dfr")]
        st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
        st.info("Os coeficientes publicados no TCC, usados por padrão na projeção, foram estimados com os 33 meses, "
                "incluindo os 4 de teste. Isso não afeta esta validação, que usa só o treinamento. Para projetar com os "
                "coeficientes de treinamento, escolha “Recalculados só com os meses de treinamento” em Configurações.",
                icon=":material/info:")


def pagina_base(ctx: dict) -> None:
    cabecalho("Base histórica", f"Dados lidos de {m.ARQUIVO_BASE.name} (aba Dados). Para incluir meses de forma "
                                "permanente, registre-os na planilha e use Recarregar. Edições feitas aqui valem só "
                                "para esta sessão, salvo se exportadas em CSV.")
    with st.container(border=True):
        c1, c2 = st.columns([1.2, 2])
        filtro = c1.radio("Exibir", ["modelo", "todos"], horizontal=True, index=0 if ss.filtro_base == "modelo" else 1,
                          format_func={"modelo": f"Período do modelo ({len(ctx['modelo'])})",
                                       "todos": f"Base completa ({len(ctx['df'])})"}.get)
        if filtro != ss.filtro_base:
            ss.filtro_base = filtro
            ss.base_fonte, ss.base_versao = ss.base.copy(), ss.base_versao + 1
            st.rerun()
        with c2:
            b1, b2, b3, b4 = st.columns(4)
            b1.download_button("Exportar CSV", icon=":material/download:", data=m.exportar_csv(ss.base).encode("utf-8-sig"),
                               file_name="base_historica_pellet.csv", mime="text/csv", width="stretch")
            with b2.popover("Importar CSV", icon=":material/upload:", width="stretch"):
                arq = st.file_uploader("Arquivo CSV", type=["csv"], label_visibility="collapsed")
                if arq is not None:
                    try:
                        nova = m.importar_csv(arq.getvalue())
                        st.caption(f"{len(nova)} registros válidos, de {rotulo(nova['mes'].iloc[0])} a {rotulo(nova['mes'].iloc[-1])}.")
                        if st.button("Substituir a base", type="primary"):
                            ss.base = nova
                            ss.base_fonte, ss.base_versao = nova.copy(), ss.base_versao + 1
                            st.rerun()
                    except ValueError as erro:
                        st.error(f"Importação cancelada. {erro}")
            def _recarregar():
                ler_planilha.clear()
                carregar_originais()
                ss.base = ss.orig["base"].copy()
                ss.base_fonte, ss.base_versao = ss.base.copy(), ss.base_versao + 1
                ss.cfg.update({"inicio": ss.orig["cfg"]["inicio"], "fim": ss.orig["cfg"]["fim"]})
                st.toast("Planilha recarregada.", icon=":material/check_circle:")
            b3.button("Recarregar", icon=":material/refresh:", on_click=_recarregar, width="stretch", help="Lê de novo a planilha Excel (use depois de incluir novos meses).")
            with b4.popover("Restaurar base", icon=":material/history:", width="stretch"):
                st.caption("Todas as alterações feitas nesta sessão serão descartadas.")
                if st.button("Restaurar a base original", type="primary"):
                    ss.base = ss.orig["base"].copy()
                    ss.base_fonte, ss.base_versao = ss.base.copy(), ss.base_versao + 1
                    st.rerun()
        st.caption(f"Treinamento: {len(ctx['treino'])} meses · Teste: {len(ctx['teste'])} meses · "
                   f"Fora do modelo: {len(ctx['df']) - len(ctx['modelo'])} meses.")
    aba1, aba2 = st.tabs(["Dados", "Variáveis calculadas"])
    with aba1:
        fonte = ss.base_fonte
        if ss.filtro_base == "modelo":
            fonte = fonte[(fonte["mes"] >= ss.cfg["inicio"]) & (fonte["mes"] <= ss.cfg["fim"])]
        fonte = fonte.sort_values("mes").reset_index(drop=True)
        nc = st.column_config.NumberColumn
        editado = st.data_editor(
            fonte, key=f"ed_base_{ss.base_versao}_{ss.filtro_base}", num_rows="dynamic", hide_index=True,
            width="stretch", height=520,
            column_config={
                "mes": st.column_config.TextColumn("Mês (AAAA-MM)", required=True, validate=r"^\d{4}-\d{2}$"),
                "gas": nc("Gás TTF (US$/MMBtu)"), "pet": nc("Brent (US$/bbl)"), "car": nc("Carvão (US$/t)"),
                "hdd_de": nc("HDD DE"), "hdd_at": nc("HDD AT"), "hdd_fr": nc("HDD FR"),
                "fr": nc("Pellet FR (€/t)"), "de": nc("Pellet DE (€/t)"), "at": nc("Pellet AT (€/t)"),
                "fob": nc("FOB (€/t)"), "frete": nc("Frete (pontos)"),
                "hdd_estimado": st.column_config.CheckboxColumn("HDD estimado", default=False)})
        if not bases_iguais(editado, fonte):
            resto = ss.base_fonte[~ss.base_fonte["mes"].isin(fonte["mes"])]
            nova = pd.concat([resto, editado], ignore_index=True)
            nova["hdd_estimado"] = nova["hdd_estimado"].fillna(False).astype(bool)
            erro = m.validar_base(nova.dropna(subset=["mes"]))
            if erro:
                st.error(f"Alteração não aplicada: {erro}")
            else:
                nova = nova.dropna(subset=["mes"]).sort_values("mes").reset_index(drop=True)
                if not bases_iguais(nova, ss.base.sort_values("mes").reset_index(drop=True)):
                    ss.base = nova
                    st.rerun()
        st.caption("HDD estimado: meses cujo HDD foi calculado pela média de 2023–2025 (Equação 10). "
                   "Na planilha, são as células com preenchimento laranja-claro.")
    with aba2:
        df = ctx["df"]
        mostrar = df if ss.filtro_base == "todos" else df[df["papel"] != "fora"]
        st.dataframe(pd.DataFrame({
            "Mês": mostrar["mes"].map(rotulo), "Uso": mostrar["papel"].map({"treino": "Treinamento", "teste": "Teste", "fora": "Fora do modelo"}),
            "HDD médio (Eq. 9)": mostrar["hdd"].map(lambda x: fmt(x, 1)),
            "Variação do frete % (Eq. 11)": mostrar["dfr"].map(lambda x: fmt(x, 1)),
            "Pellet DE ÷ FOB": mostrar["idx"].map(lambda x: fmt(x, 3))}), hide_index=True, width="stretch", height=520)


def pagina_config(ctx: dict) -> None:
    cabecalho("Configurações", "Ajustes avançados. Qualquer mudança aqui aparece no selo do topo de cada página, "
                               "e o simulador passa a mostrar também o resultado com os parâmetros originais do TCC.")
    c1, c2 = st.columns(2)
    with c1.container(border=True):
        secao("Modelo de projeção")
        novo = st.radio("Modelo", list(m.MODELOS), index=list(m.MODELOS).index(ss.cfg["modelo"]),
                        format_func=m.MODELOS.get, label_visibility="collapsed")
        if novo != ss.cfg["modelo"]:
            ss.cfg["modelo"] = novo
            st.rerun()
        st.caption("A regressão múltipla serve só para comparação (Seção 3.4.2).")
        secao("Origem dos coeficientes")
        nova = st.selectbox("Coeficientes usados na projeção", list(m.FONTES_COEF),
                            index=list(m.FONTES_COEF).index(ss.cfg["fonte_coef"]), format_func=m.FONTES_COEF.get)
        if nova != ss.cfg["fonte_coef"]:
            ss.cfg["fonte_coef"] = nova
            st.rerun()
        st.caption("A validação sempre usa os 29 meses de treinamento, qualquer que seja a escolha aqui.")
    with c2.container(border=True):
        secao("Período e divisão da amostra")
        meses = ctx["df"]["mes"].tolist()
        p1, p2 = st.columns(2)
        ini = p1.selectbox("Primeiro mês do modelo", meses, index=meses.index(ss.cfg["inicio"]) if ss.cfg["inicio"] in meses else 0, format_func=rotulo)
        fim = p2.selectbox("Último mês do modelo", meses, index=meses.index(ss.cfg["fim"]) if ss.cfg["fim"] in meses else len(meses) - 1, format_func=rotulo)
        nt = st.number_input("Meses reservados para teste", min_value=1, max_value=12, step=1, value=int(ss.cfg["n_teste"]))
        if ini > fim:
            st.error("O primeiro mês deve ser anterior ao último.")
        elif (ini, fim, int(nt)) != (ss.cfg["inicio"], ss.cfg["fim"], ss.cfg["n_teste"]):
            ss.cfg.update({"inicio": ini, "fim": fim, "n_teste": int(nt)})
            st.rerun()
        texto = (f"Resultado: {len(ctx['modelo'])} observações, {len(ctx['treino'])} de treinamento e "
                 f"{len(ctx['teste'])} de teste. A metodologia do TCC usa 33 = 29 + 4.")
        (st.info if (len(ctx["modelo"]), len(ctx["treino"]), len(ctx["teste"])) == (33, 29, 4) else st.warning)(texto)

    with st.container(border=True):
        secao("Coeficientes")
        st.caption("Compare as origens. Editar um valor na coluna “Manual” ativa o modo manual.")
        ea, et, T = ctx["est"]["amostra"], ctx["est"]["treino"], m.TCC
        b = m._b
        linhas = [
            ("gas", "β_GÁS — gás natural", T["simples"]["gas"]["b1"], b(ea["simples"]["gas"], "gas"), b(et["simples"]["gas"], "gas")),
            ("pet", "β_PET — petróleo", T["simples"]["pet"]["b1"], b(ea["simples"]["pet"], "pet"), b(et["simples"]["pet"], "pet")),
            ("hdd_de", "β_HDD,DE — HDD no preço alemão", T["multipla_de"]["b"]["hdd"], b(ea["de"], "hdd"), b(et["de"], "hdd")),
            ("indice", "Î — índice Alemanha ÷ FOB", T["indice"]["valor"], ea["indice"], et["indice"]),
            ("m_gas", "Múltipla: gás natural", T["multipla_fob"]["b"]["gas"], b(ea["multipla"], "gas"), b(et["multipla"], "gas")),
            ("m_pet", "Múltipla: petróleo", T["multipla_fob"]["b"]["pet"], b(ea["multipla"], "pet"), b(et["multipla"], "pet")),
            ("m_hdd", "Múltipla: HDD", T["multipla_fob"]["b"]["hdd"], b(ea["multipla"], "hdd"), b(et["multipla"], "hdd")),
            ("m_dfr", "Múltipla: variação do frete", T["multipla_fob"]["b"]["dfr"], b(ea["multipla"], "dfr"), b(et["multipla"], "dfr")),
        ]
        tabela = pd.DataFrame([{"chave": k, "Coeficiente": n, "TCC": vt, f"Recalculado ({ea['n']} meses)": va,
                                f"Treinamento ({et['n']} meses)": vtr, "Manual": float(ss.cfg["coef_manual"][k])}
                               for k, n, vt, va, vtr in linhas])
        editado = st.data_editor(tabela, key=f"ed_coef_{ss.get('coef_versao', 0)}", hide_index=True, width="stretch",
                                 disabled=[c for c in tabela.columns if c != "Manual"],
                                 column_order=[c for c in tabela.columns if c != "chave"],
                                 column_config={c: st.column_config.NumberColumn(format="%.4f") for c in tabela.columns[2:]})
        novos = dict(zip(editado["chave"], editado["Manual"]))
        if any(m.num(v) and abs(v - ss.cfg["coef_manual"][k]) > 1e-12 for k, v in novos.items()):
            if not m.num(novos["indice"]) or novos["indice"] == 0:
                st.error("O índice Î precisa ser diferente de zero.")
            else:
                ss.cfg["coef_manual"].update({k: float(v) for k, v in novos.items() if m.num(v)})
                ss.cfg["fonte_coef"] = "manual"
                st.rerun()
        cm = ss.cfg["coef_manual"]
        st.caption(f"β_HDD,FOB = β_HDD,DE / Î: TCC {fmt(T['hdd_fob'], 4)} · manual {fmt(cm['hdd_de'] / cm['indice'], 4)}")

        def _copiar():
            ativos = ctx_atual()["coef"]
            for k in ss.cfg["coef_manual"]:
                if m.num(ativos.get(k)):
                    ss.cfg["coef_manual"][k] = round(float(ativos[k]), 6)
            ss.coef_versao = ss.get("coef_versao", 0) + 1
        st.button("Copiar coeficientes ativos para a coluna Manual", on_click=_copiar)

    c3, c4 = st.columns(2)
    with c3.container(border=True):
        secao("Arquivos de configuração")
        st.caption("Guarde e reabra o estado da ferramenta em JSON: modelo, coeficientes, período, cenários e simulação.")
        incluir = st.checkbox("Incluir a base histórica no arquivo")
        conteudo = {"aplicacao": "ferramenta-pellet-tcc", "versao": 1, "salvo_em": datetime.now().isoformat(timespec="seconds"),
                    "cfg": ss.cfg, "frete": ss.frete, "sim": ss.sim, "cenarios": ss.cen.to_dict("records")}
        if incluir:
            conteudo["base"] = json.loads(ss.base.to_json(orient="records"))
        st.download_button("Salvar configuração", json.dumps(conteudo, ensure_ascii=False, indent=2).encode("utf-8"),
                           "configuracao_pellet.json", "application/json", type="primary")
        arq = st.file_uploader("Abrir configuração", type=["json"])
        if arq is not None and st.button("Aplicar esta configuração"):
            try:
                o = json.loads(arq.getvalue().decode("utf-8"))
                if o.get("aplicacao") != "ferramenta-pellet-tcc":
                    raise ValueError("o arquivo não é uma configuração desta ferramenta.")
                cfg = copy.deepcopy(ss.orig["cfg"])
                cfg.update({k: v for k, v in o.get("cfg", {}).items() if k != "coef_manual"})
                cfg["coef_manual"].update(o.get("cfg", {}).get("coef_manual", {}))
                ss.cfg = cfg
                ss.frete.update(o.get("frete", {}))
                sim = copy.deepcopy(m.SIM_ORIGINAL)
                sim.update({k: v for k, v in o.get("sim", {}).items() if k != "amp"})
                sim["amp"].update(o.get("sim", {}).get("amp", {}))
                ss.sim = sim
                if o.get("cenarios"):
                    ss.cen = pd.DataFrame(o["cenarios"])[COLS_CENARIO]
                    ss.cen_fonte, ss.cen_versao = ss.cen.copy(), ss.cen_versao + 1
                if o.get("base"):
                    nova = pd.DataFrame(o["base"])
                    for c in m.CAMPOS_BASE:
                        if c not in nova:
                            nova[c] = None
                    nova = nova[m.CAMPOS_BASE]
                    nova[m.CAMPOS_NUMERICOS] = nova[m.CAMPOS_NUMERICOS].astype(float)
                    nova["hdd_estimado"] = nova["hdd_estimado"].fillna(False).astype(bool)
                    ss.base = nova
                    ss.base_fonte, ss.base_versao = nova.copy(), ss.base_versao + 1
                limpar_widgets()
                st.success("Configuração aplicada.")
                st.rerun()
            except (ValueError, KeyError, json.JSONDecodeError) as erro:
                st.error(f"Não foi possível abrir o arquivo: {erro}")
    with c4.container(border=True):
        secao("Restaurar")
        st.caption("Volte aos valores do TCC quando quiser comparar com o original.")

        def _restaurar_parametros():
            ss.cfg = copy.deepcopy(ss.orig["cfg"])
            ss.coef_versao = ss.get("coef_versao", 0) + 1
        st.button("Restaurar parâmetros originais do TCC", on_click=_restaurar_parametros)
        with st.popover("Restaurar tudo"):
            st.caption("Base, cenários, simulação, custo do frete e parâmetros voltam aos valores originais.")

            def _restaurar_tudo():
                ss.iniciado = False
                for k in list(ss.keys()):
                    if k != "pagina":
                        del ss[k]
            st.button("Confirmar", type="primary", on_click=_restaurar_tudo)
        st.caption("“Parâmetros” = modelo, origem dos coeficientes, coeficientes manuais e período.")




# ---------------------------------------------------------------------------
# Navegação e execução
# ---------------------------------------------------------------------------
def _painel():
    pagina_painel(ctx_atual())


def _simulador():
    pagina_simulador(ctx_atual())


def _cenarios():
    pagina_cenarios(ctx_atual())


def _modelos():
    pagina_modelos(ctx_atual())


def _validacao():
    pagina_validacao(ctx_atual())


def _base():
    pagina_base(ctx_atual())


def _config():
    pagina_config(ctx_atual())


LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" width="220" height="40" viewBox="0 0 220 40">'
        '<path d="M18 4 L30 20 H24 L33 32 H3 L12 20 H6 Z" fill="#24493A"/>'
        '<rect x="15.5" y="32" width="5" height="5" rx="1" fill="#B9801C"/>'
        '<text x="44" y="26" font-family="Archivo, Segoe UI, sans-serif" font-size="17" font-weight="650" '
        'fill="#1B2621">Preço FOB do pellet</text></svg>')

PAGINAS = {
    "painel": st.Page(_painel, title="Painel", icon=":material/space_dashboard:", url_path="painel", default=True),
    "simulador": st.Page(_simulador, title="Simulador", icon=":material/tune:", url_path="simulador"),
    "cenarios": st.Page(_cenarios, title="Cenários", icon=":material/compare_arrows:", url_path="cenarios"),
    "modelos": st.Page(_modelos, title="Modelos estatísticos", icon=":material/functions:", url_path="modelos"),
    "validacao": st.Page(_validacao, title="Validação", icon=":material/fact_check:", url_path="validacao"),
    "base": st.Page(_base, title="Base histórica", icon=":material/table_chart:", url_path="base"),
    "config": st.Page(_config, title="Configurações", icon=":material/settings:", url_path="configuracoes"),
}

st.html(CSS)
st.logo(LOGO, size="large")
iniciar()
navegacao = st.navigation(
    {"Projeção": [PAGINAS["painel"], PAGINAS["simulador"], PAGINAS["cenarios"]],
     "Modelo": [PAGINAS["modelos"], PAGINAS["validacao"]],
     "Dados": [PAGINAS["base"], PAGINAS["config"]]},
    position="top")
navegacao.run()
