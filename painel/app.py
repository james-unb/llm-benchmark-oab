import matplotlib.pyplot as plt
import seaborn as sns
import streamlit as st

from dados import carregar_respostas, cores, elegiveis_para, pct, total_elegiveis
from filtros import aplicar_filtros

st.set_page_config(page_title="Benchmark OAB", layout="wide")

# Acima disso, o gráfico de barras por prova fica ilegível e vira um
# gráfico de acurácia geral por modelo.
MAX_BARRAS_POR_PROVA = 24


def visao_geral():
    """Página 1 (Fred): o código desta página fica dentro desta função."""
    df = st.session_state["dados"]
    avisos = st.session_state.get("avisos", [])
    # Denominador da cobertura segue a regra de gabarito das rodadas
    # (definitivo ou preliminar).
    elegiveis = elegiveis_para(df)
    mapa_cores = cores()

    st.title("Visão geral")

    # 1. Aviso de limitação (dados sem filtro: não muda quando se usa o filtro)
    todos, _ = carregar_respostas()
    n_configs_total = todos["rotulo"].nunique() if not todos.empty else 0
    n_provas_total = todos["exame"].nunique() if not todos.empty else 0
    n_questoes_total = len(todos.drop_duplicates(["numero_exame", "numero_questao"])) if not todos.empty else 0
    elegiveis_total = elegiveis_para(todos)
    st.warning(
        f"Escopo atual: {n_configs_total} modelo(s)/configuração(ões) avaliado(s) em {n_provas_total} prova(s) "
        f"({n_questoes_total:,} de {elegiveis_total:,} questões elegíveis). "
        "Rodadas com configurações diferentes não são somadas.".replace(",", ".")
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
    c2.metric("Questões respondidas", f"{qtd:,}".replace(",", "."),
              help="Uma linha por questão respondida por cada modelo/configuração.")
    c3.metric("Cobertura", pct(cobertura),
              help=f"{questoes_distintas} questões distintas de {elegiveis:,} elegíveis.".replace(",", "."))
    c4, c5, c6 = st.columns(3)
    c4.metric("Acurácia", pct(taxa_acerto),
              help=f"{acertos:,} acertos em {qtd:,} questões respondidas.".replace(",", "."))
    c5.metric("Tempo médio", f"{tempo_medio:.1f} s".replace(".", ","),
              help="Média do tempo de resposta por questão.")
    c6.metric("Sem letra válida", sem_letra,
              help=f"{pct(sem_letra / qtd)} das respostas. Resposta sem letra de A a D conta como erro.")

    resumo_prova = (
        df.groupby(["exame", "data_exame", "rotulo", "configuracao"], as_index=False)
        .agg(acertos=("acertou", "sum"), total=("acertou", "count"))
        .sort_values("data_exame")
    )
    resumo_prova["acuracia_pct"] = (resumo_prova["acertos"] / resumo_prova["total"]) * 100

    # 3. Gráfico com linha de aprovação (50%). Com poucas barras: acurácia
    # por prova e modelo. Com muitas: acurácia geral de cada modelo (a
    # evolução por prova fica na página Matérias e provas).
    if len(resumo_prova) <= MAX_BARRAS_POR_PROVA:
        st.subheader("Acurácia por prova e modelo")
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
    else:
        st.subheader("Acurácia geral por modelo")
        st.caption("Com muitas provas, o gráfico por prova ficaria ilegível. "
                   "A evolução prova a prova está na página Matérias e provas.")
        resumo_modelo = (
            df.groupby("rotulo", as_index=False)
            .agg(acertos=("acertou", "sum"), total=("acertou", "count"),
                 provas=("exame", "nunique"))
        )
        resumo_modelo["acuracia_pct"] = resumo_modelo["acertos"] / resumo_modelo["total"] * 100
        resumo_modelo = resumo_modelo.sort_values("acuracia_pct", ascending=False)

        fig, ax = plt.subplots(figsize=(9, max(3, 0.45 * len(resumo_modelo) + 1)))
        sns.barplot(
            data=resumo_modelo,
            x="acuracia_pct",
            y="rotulo",
            hue="rotulo",
            palette=mapa_cores,
            legend=False,
            ax=ax,
        )
        ax.axvline(50, color="#CC3311", linestyle="--", linewidth=1.5, label="Corte de aprovação (50% = 40/80)")
        for container, r in zip(ax.containers, resumo_modelo.itertuples()):
            ax.bar_label(
                container,
                labels=[f" {pct(r.acertos / r.total)} ({int(r.acertos):,}/{int(r.total):,} · {r.provas} provas)".replace(",", ".")],
                fontsize=9, fontweight="bold",
            )
        ax.set_title("Acurácia geral (%)")
        ax.set_xlabel("Acurácia (%)")
        ax.set_ylabel("")
        ax.set_xlim(0, 125)
        ax.legend(loc="lower right")
    sns.despine()
    st.pyplot(fig)
    plt.close(fig)

    # 4. Tabela: Passaria na 1ª fase?
    st.subheader("Passaria na 1ª fase?")
    df_aprov = resumo_prova.copy()
    df_aprov["passaria"] = df_aprov["acuracia_pct"] >= 50
    df_aprov["Desempenho"] = df_aprov.apply(
        lambda r: f"{pct(r['acertos'] / r['total'])} ({int(r['acertos'])}/{int(r['total'])})", axis=1
    )
    df_aprov["Situação (corte 50%)"] = df_aprov["passaria"].map(
        {True: "Passaria (>= 50%)", False: "Não passaria (< 50%)"}
    )
    # Resumo por modelo: em quantas das provas avaliadas ele passaria.
    resumo_aprov = (
        df_aprov.groupby("rotulo", as_index=False)
        .agg(passou=("passaria", "sum"), provas=("exame", "nunique"),
             pior=("acuracia_pct", "min"))
        .sort_values(["passou", "pior"], ascending=False)
    )
    resumo_aprov["Passaria em"] = resumo_aprov.apply(
        lambda r: f"{int(r['passou'])} de {int(r['provas'])} provas", axis=1
    )
    resumo_aprov["Pior prova"] = resumo_aprov["pior"].map(lambda v: pct(v / 100))
    st.dataframe(
        resumo_aprov[["rotulo", "Passaria em", "Pior prova"]].rename(
            columns={"rotulo": "Modelo / Configuração"}
        ),
        width="stretch",
        hide_index=True,
    )
    with st.expander("Detalhe por prova"):
        st.dataframe(
            df_aprov[["rotulo", "exame", "Desempenho", "Situação (corte 50%)"]].rename(
                columns={"rotulo": "Modelo / Configuração", "exame": "Prova"}
            ),
            width="stretch",
            hide_index=True,
        )

    # 5. Ranking de modelos
    st.subheader("Ranking de modelos")
    ranking = (
        df.groupby("configuracao", as_index=False)
        .agg(
            rotulo=("rotulo", "first"),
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
    # Cada configuração usa o denominador da sua regra de gabarito.
    elegiveis_por_config = (df.groupby("configuracao")["regra_gabarito"].first()
                            .map(lambda regra: total_elegiveis(regra)))
    ranking["cobertura"] = (ranking["configuracao"].map(questoes_por_config)
                            / ranking["configuracao"].map(elegiveis_por_config))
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
        ranking[["Posição", "rotulo", "provas", "total", "Acurácia", "Tempo médio (s)",
                 "sem_letra", "Cobertura", "configuracao"]].rename(
            columns={"rotulo": "Modelo", "configuracao": "Configuração completa", "provas": "Provas",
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
