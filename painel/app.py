import matplotlib.pyplot as plt
import seaborn as sns
import streamlit as st

from dados import carregar_respostas, cores, pct, total_elegiveis
from filtros import aplicar_filtros

st.set_page_config(page_title="Benchmark OAB", layout="wide")


def visao_geral():
    """Página 1 (Fred): o código desta página fica dentro desta função."""
    df = st.session_state["dados"]
    avisos = st.session_state.get("avisos", [])
    elegiveis = total_elegiveis()
    mapa_cores = cores()

    st.title("Visão geral")

    # 1. Aviso de limitação
    n_configs = df["configuracao"].nunique() if not df.empty else 0
    n_provas = df["exame"].nunique() if not df.empty else 0
    st.warning(
        f"Limitação atual: {n_configs} modelo/configuração avaliado em {n_provas} prova(s) "
        f"({len(df)} de {elegiveis:,} questões elegíveis). Rodadas com configurações diferentes não são somadas.".replace(",", ".")
    )
    for av in avisos:
        st.caption(f"Aviso de dados: {av}")

    if df.empty:
        st.info("Nenhum dado encontrado para a combinação de filtros selecionada.")
        return

    # 2. Cartões de indicadores
    qtd = len(df)
    acertos = int(df["acertou"].sum())
    taxa_acerto = acertos / qtd
    cobertura = qtd / elegiveis
    tempo_medio = df["segundos"].mean()
    sem_letra = int(df["sem_letra"].sum())

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Modelos / Configs", n_configs)
    c2.metric("Questões respondidas", f"{qtd} / {elegiveis:,}".replace(",", "."))
    c3.metric("Cobertura", pct(cobertura))
    c4.metric("Acurácia", f"{pct(taxa_acerto)} ({acertos}/{qtd})")
    c5.metric("Tempo médio", f"{tempo_medio:.1f} s".replace(".", ","))
    c6.metric("Sem letra válida", f"{sem_letra} ({pct(sem_letra / qtd)})")

    # 3. Gráfico: acurácia por prova e modelo, com linha de aprovação (50%)
    st.subheader("Acurácia por prova e modelo")
    resumo_prova = (
        df.groupby(["exame", "data_exame", "configuracao"], as_index=False)
        .agg(acertos=("acertou", "sum"), total=("acertou", "count"))
        .sort_values("data_exame")
    )
    resumo_prova["acuracia_pct"] = (resumo_prova["acertos"] / resumo_prova["total"]) * 100

    fig, ax = plt.subplots(figsize=(9, 4))
    sns.barplot(
        data=resumo_prova,
        x="exame",
        y="acuracia_pct",
        hue="configuracao",
        palette=mapa_cores,
        ax=ax,
    )
    ax.axhline(50, color="#CC3311", linestyle="--", linewidth=1.5, label="Corte de aprovação (50% = 40/80)")

    for container, (_, grp) in zip(ax.containers, resumo_prova.groupby("configuracao", sort=False)):
        labels = [
            f"{pct(r.acertos / r.total)} ({int(r.acertos)}/{int(r.total)})"
            for _, r in grp.iterrows()
        ]
        ax.bar_label(container, labels=labels, padding=3, fontsize=9, fontweight="bold")

    ax.set_title("Acurácia por prova (%)")
    ax.set_xlabel("Prova")
    ax.set_ylabel("Acurácia (%)")
    ax.set_ylim(0, 108)
    ax.legend(title="Modelo / Configuração", loc="lower right")
    sns.despine()
    st.pyplot(fig)
    plt.close(fig)

    # 4. Tabela: Passaria na 1ª fase?
    st.subheader("Passaria na 1ª fase?")
    df_aprov = resumo_prova.copy()
    df_aprov["Desempenho"] = df_aprov.apply(
        lambda r: f"{pct(r['acertos'] / r['total'])} ({int(r['acertos'])}/{int(r['total'])})", axis=1
    )
    df_aprov["Situação (corte 50%)"] = df_aprov["acuracia_pct"].apply(
        lambda v: "Passaria (>= 50%)" if v >= 50 else "Não passaria (< 50%)"
    )
    st.dataframe(
        df_aprov[["configuracao", "exame", "Desempenho", "Situação (corte 50%)"]].rename(
            columns={"configuracao": "Modelo / Configuração", "exame": "Prova"}
        ),
        use_container_width=True,
        hide_index=True,
    )

    # 5. Ranking de modelos
    st.subheader("Ranking de modelos")
    ranking = (
        df.groupby("configuracao", as_index=False)
        .agg(
            provas=("exame", "nunique"),
            acertos=("acertou", "sum"),
            total=("acertou", "count"),
            tempo_medio=("segundos", "mean"),
        )
    )
    ranking["taxa"] = ranking["acertos"] / ranking["total"]
    ranking = ranking.sort_values("taxa", ascending=False).reset_index(drop=True)
    ranking.insert(0, "Posição", ranking.index + 1)
    ranking["Acurácia"] = ranking.apply(
        lambda r: f"{pct(r['taxa'])} ({int(r['acertos'])}/{int(r['total'])})", axis=1
    )
    ranking["Tempo médio (s)"] = ranking["tempo_medio"].map(lambda s: f"{s:.1f}".replace(".", ","))
    st.dataframe(
        ranking[["Posição", "configuracao", "provas", "Acurácia", "Tempo médio (s)"]].rename(
            columns={"configuracao": "Modelo / Configuração", "provas": "Provas"}
        ),
        use_container_width=True,
        hide_index=True,
    )

pagina = st.navigation([
    st.Page(visao_geral, title="Visão geral", default=True),
    st.Page("pages/2_Materias_e_provas.py", title="Matérias e provas", url_path="materias"),
    st.Page("pages/3_Questoes.py", title="Questões", url_path="questoes"),
    st.Page("pages/4_Metodologia.py", title="Metodologia", url_path="metodologia"),
])

df, avisos = carregar_respostas()
st.session_state["dados"] = aplicar_filtros(df)
st.session_state["avisos"] = avisos

pagina.run()
