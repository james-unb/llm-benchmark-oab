import matplotlib.pyplot as plt
import seaborn as sns
import streamlit as st

from dados import carregar_respostas, cores, pct, total_elegiveis
from filtros import aplicar_filtros

st.set_page_config(page_title="Benchmark OAB", layout="wide")


def visao_geral():
    """Página 1 (Fred): o código desta página fica dentro desta função."""
    df = st.session_state["dados"]
    st.title("Visão geral")
    st.info("Em construção: aviso de limitação")
    st.info("Em construção: cartões de indicadores")
    st.info("Em construção: acurácia por prova, com linha de aprovação")
    st.info("Em construção: tabela 'Passaria na 1ª fase?'")
    st.info("Em construção: ranking de modelos")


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
