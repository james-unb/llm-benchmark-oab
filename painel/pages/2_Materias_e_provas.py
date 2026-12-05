import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import streamlit as st

from dados import cores, pct

df = st.session_state["dados"]
mapa_cores = cores()

st.title("Matérias e provas")

if df is None or df.empty:
    st.info("Nenhum dado encontrado para a combinação de filtros selecionada.")
    st.stop()

df = df.copy()
df["materia"] = df["materia"].fillna("Sem matéria").replace("", "Sem matéria")

# 1. Acurácia por matéria
st.subheader("Acurácia por matéria")
# Uma barra por modelo (hue="rotulo"): modelos diferentes não são somados.
resumo_mat = (
    df.groupby(["rotulo", "materia"], as_index=False)
    .agg(acertos=("acertou", "sum"), total=("acertou", "count"))
)
resumo_mat["acuracia_pct"] = (resumo_mat["acertos"] / resumo_mat["total"]) * 100

# Ordem das matérias: piores em cima (acurácia da matéria na seleção atual).
geral_mat = (
    df.groupby("materia")
    .agg(acuracia=("acertou", "mean"), total=("acertou", "count"))
    .sort_values(["acuracia", "total"])
)
ordem_materias = list(geral_mat.index)
ordem_modelos = sorted(resumo_mat["rotulo"].unique())

# Com muitos modelos, as barras agrupadas ficariam ilegíveis; a comparação
# por matéria passa a ser feita pelo mapa de calor no fim da página.
MAX_MODELOS_BARRAS = 3
if len(ordem_modelos) > MAX_MODELOS_BARRAS:
    st.info(f"Com {len(ordem_modelos)} modelos/configurações, as barras por matéria "
            "ficariam ilegíveis. A comparação por matéria está no mapa de calor "
            "no fim da página; filtre até 3 modelos para ver as barras.")
else:
    altura_mat = max(4.5, len(ordem_materias) * 0.38 * len(ordem_modelos))
    fig_mat, ax_mat = plt.subplots(figsize=(9, altura_mat))
    sns.barplot(
        data=resumo_mat,
        x="acuracia_pct",
        y="materia",
        hue="rotulo",
        order=ordem_materias,
        hue_order=ordem_modelos,
        palette=mapa_cores,
        ax=ax_mat,
    )

    # Cada container tem as barras de um modelo, na ordem de ordem_materias
    # (matéria que o modelo não respondeu não ganha barra).
    for container, modelo in zip(ax_mat.containers, ordem_modelos):
        linhas = (
            resumo_mat[resumo_mat["rotulo"] == modelo]
            .set_index("materia")
            .reindex(ordem_materias)
            .dropna(subset=["total"])
        )
        labels = [
            f" {pct(r.acertos / r.total)} ({int(r.acertos)}/{int(r.total)})"
            for r in linhas.itertuples()
        ]
        if len(labels) == len(container):
            ax_mat.bar_label(container, labels=labels, fontsize=8.5, fontweight="bold")

    ax_mat.axvline(50, color="#CC3311", linestyle="--", linewidth=1.2, label="Corte 50%")
    ax_mat.set_title("Acurácia por matéria (%)")
    ax_mat.set_xlabel("Acurácia (%)")
    ax_mat.set_ylabel("Matéria")
    ax_mat.set_xlim(0, 118)
    ax_mat.legend(title="Modelo", loc="lower right")
    sns.despine()
    st.pyplot(fig_mat)
    plt.close(fig_mat)

# 2. Acurácia por prova ao longo do tempo
st.subheader("Acurácia por prova ao longo do tempo")
resumo_tempo = (
    df.groupby(["data_exame", "exame", "rotulo"], as_index=False)
    .agg(acertos=("acertou", "sum"), total=("acertou", "count"))
    .sort_values("data_exame")
)
resumo_tempo["data_exame"] = pd.to_datetime(resumo_tempo["data_exame"])
resumo_tempo["acuracia_pct"] = (resumo_tempo["acertos"] / resumo_tempo["total"]) * 100

poucos_pontos = len(resumo_tempo) <= 12
fig_tmp, ax_tmp = plt.subplots(figsize=(9, 4) if poucos_pontos else (11, 5))
sns.lineplot(
    data=resumo_tempo,
    x="data_exame",
    y="acuracia_pct",
    hue="rotulo",
    palette=mapa_cores,
    marker="o",
    markersize=4 if not poucos_pontos else 6,
    linewidth=2 if poucos_pontos else 1.2,
    ax=ax_tmp,
)

# Rótulos em cada ponto só quando são poucos; com muitos, eles se
# sobrepõem (os números exatos ficam no detalhe por prova da Visão geral).
if poucos_pontos:
    for _, row in resumo_tempo.iterrows():
        ax_tmp.annotate(
            f"{pct(row['acertos'] / row['total'])} ({int(row['acertos'])}/{int(row['total'])})\n[{row['exame']}]",
            (row["data_exame"], row["acuracia_pct"]),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8.5,
            fontweight="bold",
        )

ax_tmp.axhline(50, color="#CC3311", linestyle="--", linewidth=1.2, label="Corte 50%")
ax_tmp.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m/%Y" if poucos_pontos else "%Y"))
fig_tmp.autofmt_xdate()
ax_tmp.set_title("Evolução da acurácia por data do exame (%)")
ax_tmp.set_xlabel("Data do exame")
ax_tmp.set_ylabel("Acurácia (%)")
ax_tmp.set_ylim(0, 112 if poucos_pontos else 105)
if poucos_pontos:
    ax_tmp.legend(title="Modelo / Configuração", loc="lower right")
else:
    ax_tmp.legend(title="Modelo / Configuração", loc="upper left",
                  bbox_to_anchor=(1.01, 1), fontsize=8)
if not poucos_pontos:
    st.caption("Os números exatos de cada prova estão em \"Detalhe por prova\", na Visão geral.")
sns.despine()
st.pyplot(fig_tmp)
plt.close(fig_tmp)

# 3. Mapa de calor modelo × matéria (só quando há 2 ou mais modelos/configurações)
st.subheader("Mapa de calor modelo × matéria")
n_configs = df["configuracao"].nunique()
if n_configs < 2:
    st.info("O mapa de calor modelo × matéria será exibido automaticamente quando houver 2 ou mais modelos/configurações avaliados.")
else:
    pivot_acuracia = (
        df.pivot_table(index="materia", columns="rotulo", values="acertou", aggfunc="mean") * 100
    )
    pivot_contagem = df.pivot_table(index="materia", columns="rotulo", values="acertou", aggfunc="count")
    anotacoes = pivot_acuracia.copy().astype(str)
    for col in pivot_acuracia.columns:
        for idx in pivot_acuracia.index:
            val = pivot_acuracia.loc[idx, col]
            qtd_q = pivot_contagem.loc[idx, col]
            anotacoes.loc[idx, col] = "" if pd.isna(val) else f"{val:.1f}%\n(n={int(qtd_q)})"

    n_colunas = len(pivot_acuracia.columns)
    fig_hm, ax_hm = plt.subplots(
        figsize=(max(9, 1.2 * n_colunas + 4), max(4.5, len(pivot_acuracia) * 0.5))
    )
    sns.heatmap(
        pivot_acuracia,
        annot=anotacoes,
        annot_kws={"fontsize": 8 if n_colunas > 4 else 10},
        fmt="",
        cmap="YlGnBu",
        vmin=0,
        vmax=100,
        cbar_kws={"label": "Acurácia (%)"},
        ax=ax_hm,
    )
    ax_hm.set_title("Acurácia por modelo e matéria (%)")
    ax_hm.set_xlabel("Modelo / Configuração")
    ax_hm.set_ylabel("Matéria")
    ax_hm.tick_params(axis="x", labelrotation=30)
    for rotulo_x in ax_hm.get_xticklabels():
        rotulo_x.set_horizontalalignment("right")
    st.pyplot(fig_hm)
    plt.close(fig_hm)
    