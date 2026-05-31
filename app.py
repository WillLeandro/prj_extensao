"""
Dashboard — Suicídio em Ambiente Escolar no Brasil (1996–2022)
Autor : Leandro Alves de Souza — RU 2136383
Fonte : DATASUS / SIM
"""

import os
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from google.cloud import bigquery

# ── Configuração da página ────────────────────────────────────────────────────
st.set_page_config(
    page_title="Suicídio Escolar · Brasil",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS personalizado ─────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@300;400;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {
    font-family: 'Sora', sans-serif;
}

/* Fundo principal */
.main { background-color: #F7F8FA; }
[data-testid="stAppViewContainer"] { background-color: #F7F8FA; }

/* Sidebar */
[data-testid="stSidebar"] {
    background-color: #FFFFFF;
    border-right: 1px solid #E8EAF0;
}

/* Métricas */
[data-testid="metric-container"] {
    background: #FFFFFF;
    border: 1px solid #E8EAF0;
    border-radius: 12px;
    padding: 16px 20px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}
[data-testid="metric-container"] label {
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
    color: #8892A4 !important;
}
[data-testid="metric-container"] [data-testid="stMetricValue"] {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 1.8rem !important;
    color: #1A1F2E !important;
    font-weight: 500 !important;
}

/* Títulos das seções */
.section-title {
    font-size: 0.70rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #8892A4;
    margin: 28px 0 12px 0;
    padding-bottom: 6px;
    border-bottom: 2px solid #E8EAF0;
}

/* Header */
.dash-header {
    background: linear-gradient(135deg, #1A1F2E 0%, #2D3561 100%);
    border-radius: 16px;
    padding: 32px 36px;
    margin-bottom: 28px;
    color: white;
}
.dash-header h1 {
    font-size: 1.6rem;
    font-weight: 700;
    margin: 0 0 6px 0;
    letter-spacing: -0.02em;
}
.dash-header p {
    font-size: 0.85rem;
    color: #A8B4CC;
    margin: 0;
    font-weight: 300;
}

/* Aviso de sensibilidade */
.warning-box {
    background: #FFF8E6;
    border-left: 4px solid #F59E0B;
    border-radius: 0 8px 8px 0;
    padding: 12px 16px;
    font-size: 0.82rem;
    color: #78450A;
    margin-bottom: 20px;
}

/* Plotly charts */
.js-plotly-plot .plotly { border-radius: 12px; }
</style>
""", unsafe_allow_html=True)

# ── Paleta de cores ───────────────────────────────────────────────────────────
COR_PRIMARIA   = "#2D3561"
COR_SECUNDARIA = "#E05263"
COR_ACENTO     = "#F59E0B"
COR_POSITIVO   = "#10B981"
PALETA_SEXO    = {"Masculino": "#2D3561", "Feminino": "#E05263"}
PALETA_REGIAO  = {
    "Sudeste":      "#2D3561",
    "Nordeste":     "#E05263",
    "Sul":          "#10B981",
    "Norte":        "#F59E0B",
    "Centro-Oeste": "#8B5CF6",
}
SEQUENCIAL     = px.colors.sequential.Blues[2:]

LAYOUT_BASE = dict(
    font_family="Sora, sans-serif",
    paper_bgcolor="white",
    plot_bgcolor="white",
    margin=dict(t=40, b=20, l=10, r=10),
)

# ── Conexão BigQuery ──────────────────────────────────────────────────────────
PROJECT_ID = "prjuninter"
TABELA     = f"{PROJECT_ID}.saude_publica.suicidio_escolar"


@st.cache_resource
def get_client():
    """Cria cliente BigQuery.
    - Streamlit Cloud : lê credenciais de st.secrets[gcp_service_account]
    - Local           : usa Application Default Credentials (gcloud auth)
    """
    if "gcp_service_account" in st.secrets:
        from google.oauth2 import service_account
        creds = service_account.Credentials.from_service_account_info(
            dict(st.secrets["gcp_service_account"]),
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        return bigquery.Client(project=PROJECT_ID, credentials=creds)

    # Fallback local — ADC
    import google.auth
    creds, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    return bigquery.Client(project=PROJECT_ID, credentials=creds)


@st.cache_data(ttl=3600, show_spinner="Carregando dados do BigQuery...")
def carregar_dados() -> pd.DataFrame:
    client = get_client()
    query  = f"SELECT * FROM `{TABELA}`"
    df     = client.query(query).to_dataframe()
    df["data_obito"] = pd.to_datetime(df["data_obito"])
    df["ano"]        = df["ano"].astype(int)
    return df

# ── Tela de consentimento ─────────────────────────────────────────────────────
if "consentiu" not in st.session_state:
    st.session_state["consentiu"] = None

if st.session_state["consentiu"] is None:
    st.markdown("""
    <style>
    .consent-wrap {
        max-width: 680px;
        margin: 60px auto 0 auto;
    }
    .consent-box {
        background: #FFFFFF;
        border-radius: 16px;
        border: 1px solid #E8EAF0;
        box-shadow: 0 4px 24px rgba(0,0,0,0.07);
        padding: 48px 48px 40px 48px;
    }
    .consent-icon { font-size: 2.8rem; margin-bottom: 16px; }
    .consent-box h2 {
        font-size: 1.35rem;
        font-weight: 700;
        color: #1A1F2E;
        margin: 0 0 8px 0;
    }
    .consent-box .subtitle {
        font-size: 0.82rem;
        color: #8892A4;
        font-weight: 400;
        margin-bottom: 28px;
    }
    .consent-box p {
        font-size: 0.9rem;
        color: #3D4556;
        line-height: 1.75;
        margin-bottom: 16px;
    }
    .consent-divider {
        border: none;
        border-top: 1px solid #E8EAF0;
        margin: 28px 0;
    }
    .cvv-box {
        background: #FFF8E6;
        border-left: 4px solid #F59E0B;
        border-radius: 0 8px 8px 0;
        padding: 12px 16px;
        font-size: 0.83rem;
        color: #78450A;
        margin-bottom: 28px;
    }
    .consent-question {
        font-size: 0.88rem;
        font-weight: 600;
        color: #1A1F2E;
        margin-bottom: 4px;
    }
    </style>

    <div class="consent-wrap">
        <div class="consent-box">
            <div class="consent-icon">⚠️</div>
            <h2>Aviso de Conteúdo Sensível</h2>
            <p class="subtitle">Leia com atenção antes de continuar</p>
            <p>
                Este dashboard apresenta dados epidemiológicos sobre <strong>suicídio em ambiente
                escolar no Brasil</strong>, coletados pelo Sistema de Informações sobre Mortalidade
                (SIM/DATASUS) no período de <strong>1996 a 2022</strong>.
            </p>
            <p>
                O objetivo é exclusivamente <strong>acadêmico e de saúde pública</strong>,
                visando subsidiar políticas de prevenção e conscientização sobre este grave
                problema de saúde coletiva.
            </p>
            <p>
                As informações aqui apresentadas podem ser <strong>emocionalmente impactantes</strong>.
                Recomendamos que você avalie se está em condições emocionais adequadas para
                visualizar este conteúdo.
            </p>
            <hr class="consent-divider">
            <div class="cvv-box">
                🤝 <strong>Se você ou alguém que conhece precisa de apoio:</strong><br>
                Ligue para o <strong>CVV — Centro de Valorização da Vida: 188</strong><br>
                Atendimento gratuito, 24 horas, todos os dias.
            </div>
            <p class="consent-question">Você confirma que está ciente do conteúdo sensível e deseja continuar?</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    _, c1, c2, _ = st.columns([2.2, 1, 1, 2.2])
    with c1:
        if st.button("✅  Sim, continuar", use_container_width=True, type="primary"):
            st.session_state["consentiu"] = True
            st.rerun()
    with c2:
        if st.button("❌  Não, sair", use_container_width=True):
            st.session_state["consentiu"] = False
            st.rerun()

    st.stop()

# ── Tela de saída ─────────────────────────────────────────────────────────────
if st.session_state["consentiu"] is False:
    st.markdown("""
    <style>
    .exit-wrap {
        max-width: 560px;
        margin: 80px auto 0 auto;
        text-align: center;
    }
    .exit-wrap .icon { font-size: 3rem; margin-bottom: 20px; }
    .exit-wrap h2 { font-size: 1.3rem; font-weight: 700; color: #1A1F2E; margin-bottom: 12px; }
    .exit-wrap p  { font-size: 0.9rem; color: #3D4556; line-height: 1.75; margin-bottom: 12px; }
    .exit-wrap .cvv {
        background: #FFF8E6;
        border-left: 4px solid #F59E0B;
        border-radius: 0 8px 8px 0;
        padding: 14px 18px;
        font-size: 0.85rem;
        color: #78450A;
        text-align: left;
        margin: 24px 0;
    }
    </style>
    <div class="exit-wrap">
        <div class="icon">🤝</div>
        <h2>Entendemos e respeitamos sua decisão.</h2>
        <p>
            Este é um tema delicado e sabemos que nem sempre estamos preparados
            para lidar com ele. Cuidar da sua saúde emocional é o mais importante.
        </p>
        <p>
            Se em algum momento você quiser retornar e visualizar os dados,
            basta recarregar a página.
        </p>
        <div class="cvv">
            💛 <strong>CVV — Centro de Valorização da Vida</strong><br>
            Ligue <strong>188</strong> — gratuito, 24h, todos os dias.<br>
            Ou acesse <strong>cvv.org.br</strong> para chat online.
        </div>
        <p style="color:#8892A4; font-size:0.78rem;">
            Projeto Extensionista · CST Ciência de Dados · UNINTER
        </p>
    </div>
    """, unsafe_allow_html=True)

    if st.button("↩️  Voltar ao início"):
        st.session_state["consentiu"] = None
        st.rerun()

    st.stop()

# ── Carregamento ──────────────────────────────────────────────────────────────
try:
    df_raw = carregar_dados()
except Exception as e:
    st.error(f"Erro ao conectar ao BigQuery: {e}")
    st.info("Verifique se a variável GOOGLE_APPLICATION_CREDENTIALS está configurada.")
    st.stop()

# ── Sidebar — Filtros ─────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🔍 Filtros")

    ano_min, ano_max = int(df_raw["ano"].min()), int(df_raw["ano"].max())
    anos_sel = st.slider("Período", ano_min, ano_max, (ano_min, ano_max))

    regioes_disp = sorted(df_raw["regiao"].dropna().unique().tolist())
    regioes_sel  = st.multiselect("Região", regioes_disp, default=regioes_disp)

    sexos_disp = sorted(df_raw["sexo_desc"].dropna().unique().tolist())
    sexos_sel  = st.multiselect("Sexo", sexos_disp, default=sexos_disp)

    ufs_disp = sorted(df_raw["uf_analise"].dropna().unique().tolist())
    ufs_sel  = st.multiselect("Estado (UF)", ufs_disp, default=ufs_disp)

    st.markdown("---")
    st.markdown(
        "<small style='color:#8892A4'>Fonte: DATASUS / SIM<br>"
        "Período: 1996–2022<br>"
        "Local: Ambiente escolar</small>",
        unsafe_allow_html=True,
    )

# ── Aplicar filtros ───────────────────────────────────────────────────────────
df = df_raw[
    (df_raw["ano"] >= anos_sel[0]) &
    (df_raw["ano"] <= anos_sel[1]) &
    (df_raw["regiao"].isin(regioes_sel)) &
    (df_raw["sexo_desc"].isin(sexos_sel)) &
    (df_raw["uf_analise"].isin(ufs_sel))
].copy()

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="dash-header">
    <h1>📊 Suicídio em Ambiente Escolar · Brasil</h1>
    <p>Análise exploratória de casos registrados pelo Sistema de Informações sobre Mortalidade (SIM/DATASUS) · 1996–2022</p>
</div>
""", unsafe_allow_html=True)

st.markdown("""
<div class="warning-box">
    ⚠️ <strong>Conteúdo sensível.</strong> Este dashboard tem fins exclusivamente acadêmicos e de saúde pública,
    visando subsidiar políticas de prevenção. Se você ou alguém que conhece precisa de apoio,
    ligue para o <strong>CVV: 188</strong> (24h, gratuito).
</div>
""", unsafe_allow_html=True)

if df.empty:
    st.warning("Nenhum registro encontrado para os filtros selecionados.")
    st.stop()

# ── KPIs ──────────────────────────────────────────────────────────────────────
st.markdown('<p class="section-title">Visão Geral</p>', unsafe_allow_html=True)

total        = len(df)
media_anual  = round(df.groupby("ano").size().mean(), 1)
pct_masc     = round(df[df["sexo_desc"] == "Masculino"].shape[0] / total * 100, 1)
uf_top       = df["uf_analise"].value_counts().idxmax()
metodo_top   = df["metodo"].value_counts().idxmax()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total de Casos",    f"{total:,}".replace(",", "."))
k2.metric("Média Anual",       f"{media_anual:.0f}")
k3.metric("Sexo Masculino",    f"{pct_masc}%")
k4.metric("UF com Mais Casos", uf_top)
k5.metric("Método Principal",  metodo_top.split("/")[0])

# ── Linha 1: Evolução + Sexo ──────────────────────────────────────────────────
st.markdown('<p class="section-title">Evolução Temporal</p>', unsafe_allow_html=True)

col1, col2 = st.columns([2, 1])

with col1:
    por_ano = df.groupby("ano").size().reset_index(name="casos")

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=por_ano["ano"], y=por_ano["casos"],
        marker_color=COR_PRIMARIA, opacity=0.25, name="Casos",
        hovertemplate="%{x}: %{y} casos<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=por_ano["ano"], y=por_ano["casos"],
        mode="lines+markers",
        line=dict(color=COR_PRIMARIA, width=2.5),
        marker=dict(size=6, color=COR_PRIMARIA),
        name="Tendência",
        hovertemplate="%{x}: %{y} casos<extra></extra>",
    ))
    fig.update_layout(
        **LAYOUT_BASE,
        title="Casos por Ano",
        showlegend=False,
        xaxis=dict(tickmode="linear", dtick=2, gridcolor="#F0F2F5"),
        yaxis=dict(gridcolor="#F0F2F5"),
        height=320,
    )
    st.plotly_chart(fig, use_container_width=True)

with col2:
    por_sexo = df["sexo_desc"].value_counts().reset_index()
    por_sexo.columns = ["sexo", "casos"]

    fig2 = px.pie(
        por_sexo, values="casos", names="sexo",
        color="sexo", color_discrete_map=PALETA_SEXO,
        hole=0.55,
    )
    fig2.update_traces(
        textposition="outside",
        textinfo="percent+label",
        hovertemplate="%{label}: %{value} casos (%{percent})<extra></extra>",
    )
    fig2.update_layout(
        **LAYOUT_BASE,
        title="Distribuição por Sexo",
        showlegend=False,
        height=320,
    )
    st.plotly_chart(fig2, use_container_width=True)

# ── Linha 2: Evolução por sexo + Região ──────────────────────────────────────
col3, col4 = st.columns(2)

with col3:
    por_ano_sexo = df.groupby(["ano", "sexo_desc"]).size().reset_index(name="casos")

    fig3 = px.line(
        por_ano_sexo, x="ano", y="casos", color="sexo_desc",
        color_discrete_map=PALETA_SEXO,
        markers=True,
        labels={"ano": "Ano", "casos": "Casos", "sexo_desc": "Sexo"},
    )
    fig3.update_traces(marker_size=5, line_width=2.2)
    fig3.update_layout(
        **LAYOUT_BASE,
        title="Evolução Anual por Sexo",
        xaxis=dict(tickmode="linear", dtick=3, gridcolor="#F0F2F5"),
        yaxis=dict(gridcolor="#F0F2F5"),
        legend=dict(title="", orientation="h", y=-0.2),
        height=300,
    )
    st.plotly_chart(fig3, use_container_width=True)

with col4:
    por_regiao = df["regiao"].value_counts().reset_index()
    por_regiao.columns = ["regiao", "casos"]
    por_regiao = por_regiao.sort_values("casos")

    fig4 = px.bar(
        por_regiao, x="casos", y="regiao",
        orientation="h",
        color="regiao",
        color_discrete_map=PALETA_REGIAO,
        text="casos",
        labels={"casos": "Casos", "regiao": ""},
    )
    fig4.update_traces(
        textposition="outside",
        hovertemplate="%{y}: %{x} casos<extra></extra>",
    )
    fig4.update_layout(
        **LAYOUT_BASE,
        title="Casos por Região",
        showlegend=False,
        xaxis=dict(gridcolor="#F0F2F5"),
        height=300,
    )
    st.plotly_chart(fig4, use_container_width=True)

# ── Linha 3: UF + Sazonalidade ────────────────────────────────────────────────
st.markdown('<p class="section-title">Distribuição Geográfica e Sazonalidade</p>', unsafe_allow_html=True)

col5, col6 = st.columns(2)

with col5:
    por_uf = df["uf_analise"].value_counts().reset_index()
    por_uf.columns = ["uf", "casos"]
    por_uf = por_uf.sort_values("casos").tail(15)

    fig5 = px.bar(
        por_uf, x="casos", y="uf",
        orientation="h",
        text="casos",
        color="casos",
        color_continuous_scale=px.colors.sequential.Blues,
        labels={"casos": "Casos", "uf": ""},
    )
    fig5.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{x} casos<extra></extra>",
    )
    fig5.update_layout(
        **{**LAYOUT_BASE, 'margin': dict(t=40, b=20, l=10, r=80)},
        title="Top 15 Estados",
        showlegend=False,
        coloraxis_showscale=False,
        xaxis=dict(gridcolor="#F0F2F5"),
        height=380,
    )
    st.plotly_chart(fig5, use_container_width=True)

with col6:
    ordem_meses = [
        "Janeiro","Fevereiro","Março","Abril","Maio","Junho",
        "Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"
    ]
    por_mes = (
        df["mes_nome"].value_counts()
        .reindex(ordem_meses)
        .reset_index()
    )
    por_mes.columns = ["mes", "casos"]

    fig6 = px.bar(
        por_mes, x="mes", y="casos",
        color="casos",
        color_continuous_scale=px.colors.sequential.Teal,
        text="casos",
        labels={"mes": "", "casos": "Casos"},
    )
    fig6.update_traces(
        textposition="outside",
        hovertemplate="%{x}: %{y} casos<extra></extra>",
    )
    fig6.update_layout(
        **LAYOUT_BASE,
        title="Casos por Mês",
        showlegend=False,
        coloraxis_showscale=False,
        xaxis=dict(tickangle=-35),
        yaxis=dict(gridcolor="#F0F2F5", range=[0, por_mes["casos"].max() * 1.18]),
        height=380,
    )
    st.plotly_chart(fig6, use_container_width=True)

# ── Linha 4: Dia da semana + Período histórico ────────────────────────────────
col7, col8 = st.columns(2)

with col7:
    ordem_dias = ["Segunda","Terça","Quarta","Quinta","Sexta","Sábado","Domingo"]
    por_dia = (
        df["dia_semana_nome"].value_counts()
        .reindex(ordem_dias)
        .reset_index()
    )
    por_dia.columns = ["dia", "casos"]

    fig7 = px.bar(
        por_dia, x="dia", y="casos",
        color="casos",
        color_continuous_scale=px.colors.sequential.Purples,
        text="casos",
        labels={"dia": "", "casos": "Casos"},
    )
    fig7.update_traces(
        textposition="outside",
        hovertemplate="%{x}: %{y} casos<extra></extra>",
    )
    fig7.update_layout(
        **LAYOUT_BASE,
        title="Casos por Dia da Semana",
        showlegend=False,
        coloraxis_showscale=False,
        yaxis=dict(gridcolor="#F0F2F5", range=[0, por_dia["casos"].max() * 1.18]),
        height=300,
    )
    st.plotly_chart(fig7, use_container_width=True)

with col8:
    ordem_periodos = ["1996-2000","2001-2005","2006-2010","2011-2015","2016-2020","2021-2022"]
    por_periodo = (
        df["periodo"].value_counts()
        .reindex(ordem_periodos)
        .reset_index()
    )
    por_periodo.columns = ["periodo", "casos"]

    fig8 = px.bar(
        por_periodo, x="periodo", y="casos",
        color="casos",
        color_continuous_scale=px.colors.sequential.Oranges,
        text="casos",
        labels={"periodo": "", "casos": "Casos"},
    )
    fig8.update_traces(
        textposition="outside",
        hovertemplate="%{x}: %{y} casos<extra></extra>",
    )
    fig8.update_layout(
        **LAYOUT_BASE,
        title="Casos por Período Histórico",
        showlegend=False,
        coloraxis_showscale=False,
        yaxis=dict(gridcolor="#F0F2F5", range=[0, por_periodo["casos"].max() * 1.18]),
        height=300,
    )
    st.plotly_chart(fig8, use_container_width=True)

# ── Linha 5: Perfil demográfico ───────────────────────────────────────────────
st.markdown('<p class="section-title">Perfil Demográfico</p>', unsafe_allow_html=True)

col9, col10, col11 = st.columns(3)

with col9:
    por_raca = df["raca_desc"].value_counts().reset_index()
    por_raca.columns = ["raca", "casos"]
    por_raca = por_raca.sort_values("casos")

    fig9 = px.bar(
        por_raca, x="casos", y="raca",
        orientation="h",
        text="casos",
        color="casos",
        color_continuous_scale=px.colors.sequential.RdPu,
        labels={"casos": "Casos", "raca": ""},
    )
    fig9.update_traces(textposition="outside", cliponaxis=False)
    fig9.update_layout(
        **{**LAYOUT_BASE, 'margin': dict(t=40, b=20, l=10, r=70)},
        title="Por Raça/Cor",
        showlegend=False,
        coloraxis_showscale=False,
        xaxis=dict(gridcolor="#F0F2F5"),
        height=300,
    )
    st.plotly_chart(fig9, use_container_width=True)

with col10:
    ordem_esc = ["Nenhuma","1-3 anos","4-7 anos","8-11 anos","12+ anos","Ignorado"]
    por_esc = (
        df["esc_desc"].value_counts()
        .reindex(ordem_esc)
        .dropna()
        .reset_index()
    )
    por_esc.columns = ["esc", "casos"]

    fig10 = px.bar(
        por_esc, x="esc", y="casos",
        color="casos",
        color_continuous_scale=px.colors.sequential.Greens,
        text="casos",
        labels={"esc": "", "casos": "Casos"},
    )
    fig10.update_traces(textposition="auto", textfont_size=11)
    fig10.update_layout(
        **LAYOUT_BASE,
        title="Por Escolaridade",
        showlegend=False,
        coloraxis_showscale=False,
        xaxis=dict(tickangle=-30),
        yaxis=dict(gridcolor="#F0F2F5", range=[0, por_esc["casos"].max() * 1.18]),
        height=300,
    )
    st.plotly_chart(fig10, use_container_width=True)

with col11:
    por_estciv = df["estciv_desc"].value_counts().reset_index()
    por_estciv.columns = ["estciv", "casos"]
    por_estciv = por_estciv.sort_values("casos")

    fig11 = px.bar(
        por_estciv, x="casos", y="estciv",
        orientation="h",
        text="casos",
        color="casos",
        color_continuous_scale=px.colors.sequential.Sunset,
        labels={"casos": "Casos", "estciv": ""},
    )
    fig11.update_traces(textposition="outside", cliponaxis=False)
    fig11.update_layout(
        **{**LAYOUT_BASE, 'margin': dict(t=40, b=20, l=10, r=80)},
        title="Por Estado Civil",
        showlegend=False,
        coloraxis_showscale=False,
        xaxis=dict(gridcolor="#F0F2F5"),
        height=300,
    )
    st.plotly_chart(fig11, use_container_width=True)

# ── Linha 6: Métodos ──────────────────────────────────────────────────────────
st.markdown('<p class="section-title">Métodos</p>', unsafe_allow_html=True)

col12, col13 = st.columns([3, 2])

with col12:
    por_metodo = df["metodo"].value_counts().head(12).reset_index()
    por_metodo.columns = ["metodo", "casos"]
    por_metodo = por_metodo.sort_values("casos")

    fig12 = px.bar(
        por_metodo, x="casos", y="metodo",
        orientation="h",
        text="casos",
        color="casos",
        color_continuous_scale=px.colors.sequential.Reds,
        labels={"casos": "Casos", "metodo": ""},
    )
    fig12.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{x} casos<extra></extra>",
    )
    fig12.update_layout(
        **{**LAYOUT_BASE, 'margin': dict(t=40, b=20, l=10, r=90)},
        title="Top 12 Métodos (detalhado)",
        showlegend=False,
        coloraxis_showscale=False,
        xaxis=dict(gridcolor="#F0F2F5"),
        height=400,
    )
    st.plotly_chart(fig12, use_container_width=True)

with col13:
    por_grupo = df["metodo_grupo"].value_counts().reset_index()
    por_grupo.columns = ["grupo", "casos"]
    por_grupo = por_grupo.sort_values("casos")
    por_grupo["pct"] = (por_grupo["casos"] / por_grupo["casos"].sum() * 100).round(1)
    por_grupo["label"] = por_grupo["casos"].astype(str) + " (" + por_grupo["pct"].astype(str) + "%)"

    fig13 = px.bar(
        por_grupo, x="casos", y="grupo",
        orientation="h",
        text="label",
        color="casos",
        color_continuous_scale=px.colors.sequential.Teal,
        labels={"casos": "Casos", "grupo": ""},
    )
    fig13.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{x} casos<extra></extra>",
    )
    fig13.update_layout(
        **{**LAYOUT_BASE, 'margin': dict(t=40, b=20, l=10, r=160)},
        title="Grupos de Método",
        showlegend=False,
        coloraxis_showscale=False,
        xaxis=dict(gridcolor="#F0F2F5"),
        height=400,
    )
    st.plotly_chart(fig13, use_container_width=True)

# ── Linha 7: Heatmap UF x Ano ─────────────────────────────────────────────────
st.markdown('<p class="section-title">Mapa de Calor — UF × Ano</p>', unsafe_allow_html=True)

pivot = (
    df.groupby(["uf_analise", "ano"]).size()
    .reset_index(name="casos")
    .pivot(index="uf_analise", columns="ano", values="casos")
    .fillna(0)
)

fig14 = px.imshow(
    pivot,
    color_continuous_scale="Blues",
    aspect="auto",
    labels=dict(x="Ano", y="UF", color="Casos"),
)
fig14.update_layout(
    **LAYOUT_BASE,
    title="Distribuição de Casos por Estado e Ano",
    xaxis=dict(tickmode="linear", dtick=2),
    height=500,
    coloraxis_colorbar=dict(title="Casos"),
)
st.plotly_chart(fig14, use_container_width=True)

# ── Tabela de dados ───────────────────────────────────────────────────────────
with st.expander("📋 Ver dados brutos filtrados"):
    st.dataframe(
        df.drop(columns=["codmunres"], errors="ignore")
        .sort_values(["ano", "mes"])
        .reset_index(drop=True),
        use_container_width=True,
        height=400,
    )
    st.caption(f"{len(df):,} registros exibidos com os filtros aplicados.")

# ── Rodapé ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown(
    "<small style='color:#8892A4'>Dados: DATASUS/SIM · "
    "Projeto Extensionista — CST Ciência de Dados · UNINTER · "
    "Leandro Alves de Souza (RU 2136383)</small>",
    unsafe_allow_html=True,
)