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

    # 1. Aviso de limitação (dados sem filtro: não muda quando se usa o filtro)
    todos, _ = carregar_respostas()
    n_configs_total = todos["rotulo"].nunique() if not todos.empty else 0
    n_provas_total = todos["exame"].nunique() if not todos.empty else 0
    n_questoes_total = len(todos.drop_duplicates(["numero_exame", "numero_questao"])) if not todos.empty else 0
    st.warning(
        f"Limitação atual: {n_configs_total} modelo/configuração avaliado em {n_provas_total} prova(s) "
        f"({n_questoes_total} de {elegiveis:,} questões elegíveis). Rodadas com configurações diferentes não são somadas.".replace(",", ".")
    )
    n_configs = df["configuracao"].nunique() if not df.empty else 0
    for av in avisos:
        st.caption(f"Aviso de dados: {av}")

    if df.empty:
        st.info("Nenhum dado encontrado para a combinação de filtros selecionada.")
        return

    # 2. Cartões de indicadores
    qtd = len(df)
    acertos = int(df["acertou"].sum())
    taxa_acerto = acertos / qtd
    # Cobertura: questões distintas (prova + número), não linhas; com dois
    # modelos na mesma prova, cada questão conta uma vez só.
    questoes_distintas = len(df.drop_duplicates(["numero_exame", "numero_questao"]))
    cobertura = questoes_distintas / elegiveis
    tempo_medio = df["segundos"].mean()
    sem_letra = int(df["sem_letra"].sum())

    # Duas linhas de três cartões, com o valor curto para não ser cortado;
    # os detalhes aparecem ao passar o mouse (help).
    c1, c2, c3 = st.columns(3)
    c1.metric("Modelos / Configs", n_configs)
    c2.metric("Questões respondidas", qtd,
              help="Uma linha por questão respondida por cada modelo/configuração.")
    c3.metric("Cobertura", pct(cobertura),
              help=f"{questoes_distintas} questões distintas de {elegiveis:,} elegíveis.".replace(",", "."))
    c4, c5, c6 = st.columns(3)
    c4.metric("Acurácia", pct(taxa_acerto),
              help=f"{acertos} acertos em {qtd} questões respondidas.")
    c5.metric("Tempo médio", f"{tempo_medio:.1f} s".replace(".", ","),
              help="Média do tempo de resposta por questão.")
    c6.metric("Sem letra válida", sem_letra,
              help=f"{pct(sem_letra / qtd)} das respostas. Resposta sem letra de A a D conta como erro.")

    # 3. Gráfico: acurácia por prova e modelo, com linha de aprovação (50%)
    st.subheader("Acurácia por prova e modelo")
    resumo_prova = (
        df.groupby(["exame", "data_exame", "rotulo", "configuracao"], as_index=False)
        .agg(acertos=("acertou", "sum"), total=("acertou", "count"))
        .sort_values("data_exame")
    )
    resumo_prova["acuracia_pct"] = (resumo_prova["acertos"] / resumo_prova["total"]) * 100

    fig, ax = plt.subplots(figsize=(9, 4))
    sns.barplot(
        data=resumo_prova,
        x="exame",
        y="acuracia_pct",
        hue="rotulo",
        palette=mapa_cores,
        ax=ax,
    )
    ax.axhline(50, color="#CC3311", linestyle="--", linewidth=1.5, label="Corte de aprovação (50% = 40/80)")

    for container, (_, grp) in zip(ax.containers, resumo_prova.groupby("rotulo", sort=False)):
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
        width="stretch",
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
            sem_letra=("sem_letra", "sum"),
        )
    )
    questoes_por_config = (
        df.drop_duplicates(["configuracao", "numero_exame", "numero_questao"])
        .groupby("configuracao")
        .size()
    )
    ranking["cobertura"] = ranking["configuracao"].map(questoes_por_config) / elegiveis
    ranking["taxa"] = ranking["acertos"] / ranking["total"]
    ranking = ranking.sort_values("taxa", ascending=False).reset_index(drop=True)
    ranking.insert(0, "Posição", ranking.index + 1)
    ranking["Acurácia"] = ranking.apply(
        lambda r: f"{pct(r['taxa'])} ({int(r['acertos'])}/{int(r['total'])})", axis=1
    )
    ranking["Tempo médio (s)"] = ranking["tempo_medio"].map(lambda s: f"{s:.1f}".replace(".", ","))
    ranking["Cobertura"] = ranking["cobertura"].map(pct)
    ranking["sem_letra"] = ranking["sem_letra"].astype(int)
    st.dataframe(
        ranking[["Posição", "configuracao", "provas", "total", "Acurácia", "Tempo médio (s)",
                 "sem_letra", "Cobertura"]].rename(
            columns={"configuracao": "Modelo / Configuração", "provas": "Provas",
                     "total": "Questões", "sem_letra": "Sem letra válida"}
        ),
        width="stretch",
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
