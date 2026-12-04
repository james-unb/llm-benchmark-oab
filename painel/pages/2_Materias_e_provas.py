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
resumo_mat = (
    df.groupby("materia", as_index=False)
    .agg(acertos=("acertou", "sum"), total=("acertou", "count"))
)
resumo_mat["acuracia_pct"] = (resumo_mat["acertos"] / resumo_mat["total"]) * 100
resumo_mat = resumo_mat.sort_values(["acuracia_pct", "total"], ascending=[True, True]).reset_index(drop=True)

altura_mat = max(4.5, len(resumo_mat) * 0.38)
fig_mat, ax_mat = plt.subplots(figsize=(9, altura_mat))
sns.barplot(
    data=resumo_mat,
    x="acuracia_pct",
    y="materia",
    color="#4E79A7",
    ax=ax_mat,
)

for i, row in resumo_mat.iterrows():
    texto_barra = f" {pct(row['acertos'] / row['total'])} ({int(row['acertos'])}/{int(row['total'])})"
    ax_mat.text(row["acuracia_pct"] + 1.0, i, texto_barra, va="center", fontsize=8.5, fontweight="bold")

ax_mat.axvline(50, color="#CC3311", linestyle="--", linewidth=1.2, label="Corte 50%")
ax_mat.set_title("Acurácia por matéria (%)")
ax_mat.set_xlabel("Acurácia (%)")
ax_mat.set_ylabel("Matéria")
ax_mat.set_xlim(0, 118)
ax_mat.legend(loc="lower right")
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

fig_tmp, ax_tmp = plt.subplots(figsize=(9, 4))
sns.lineplot(
    data=resumo_tempo,
    x="data_exame",
    y="acuracia_pct",
    hue="rotulo",
    palette=mapa_cores,
    marker="o",
    linewidth=2,
    ax=ax_tmp,
)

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
ax_tmp.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m/%Y"))
fig_tmp.autofmt_xdate()
ax_tmp.set_title("Evolução da acurácia por data do exame (%)")
ax_tmp.set_xlabel("Data do exame")
ax_tmp.set_ylabel("Acurácia (%)")
ax_tmp.set_ylim(0, 112)
ax_tmp.legend(title="Modelo / Configuração", loc="lower right")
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

    fig_hm, ax_hm = plt.subplots(figsize=(9, max(4.5, len(pivot_acuracia) * 0.38)))
    sns.heatmap(
        pivot_acuracia,
        annot=anotacoes,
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
    st.pyplot(fig_hm)
    plt.close(fig_hm)
    