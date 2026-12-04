"""Filtros da barra lateral (Gustavo): Modelo, Prova e Matéria.

O app.py chama aplicar_filtros(df) uma vez e guarda o resultado em
st.session_state["dados"], então os filtros valem para todas as páginas.
Nada escolhido num filtro quer dizer "sem filtro".
"""
import streamlit as st


def aplicar_filtros(df):
    """Mostra os três filtros na barra lateral e devolve o DataFrame filtrado."""
    if df.empty:
        st.warning("Nenhuma rodada encontrada em resultados/. Veja os avisos na página Metodologia.")
        st.stop()

    modelos = sorted(df["rotulo"].dropna().unique())
    provas = list(
        df[["exame", "data_exame"]]
        .drop_duplicates("exame")
        .sort_values(["data_exame", "exame"])["exame"]
    )
    materias = sorted(df["materia"].dropna().unique())

    st.sidebar.subheader("Filtros")
    escolha_modelos = st.sidebar.multiselect(
        "Modelo", modelos, placeholder="Todos", key="filtro_modelo")
    escolha_provas = st.sidebar.multiselect(
        "Prova", provas, placeholder="Todas", key="filtro_prova")
    escolha_materias = st.sidebar.multiselect(
        "Matéria", materias, placeholder="Todas", key="filtro_materia")

    filtrado = df
    if escolha_modelos:
        filtrado = filtrado[filtrado["rotulo"].isin(escolha_modelos)]
    if escolha_provas:
        filtrado = filtrado[filtrado["exame"].isin(escolha_provas)]
    if escolha_materias:
        filtrado = filtrado[filtrado["materia"].isin(escolha_materias)]

    if filtrado.empty:
        st.warning("Nenhuma questão para essa combinação de filtros. "
                   "Tire alguma escolha na barra lateral.")
        st.stop()

    return filtrado
