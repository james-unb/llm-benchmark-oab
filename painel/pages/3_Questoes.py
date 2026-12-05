import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import streamlit as st

from dados import cores

df = st.session_state["dados"]
st.title("Questões")


def _md(texto):
    """Texto da base pronto para st.markdown, sem formatação acidental
    (por exemplo, dois "R$" na mesma frase viram fórmula no Streamlit)."""
    if texto is None or pd.isna(texto):
        return "—"
    texto = str(texto)
    for caractere in "\\`*_[]#$<>":
        texto = texto.replace(caractere, "\\" + caractere)
    return texto.replace("\n", "  \n")


# Tarefa 10, parte 1: tabela de questões --------------------------------
st.subheader("Tabela de questões")
opcao = st.radio("Mostrar", ["Todas", "Só erros", "Só acertos"], horizontal=True)

selecao = df.sort_values(["data_exame", "numero_questao", "rotulo"])
if opcao == "Só erros":
    selecao = selecao[selecao["acertou"] == 0]
elif opcao == "Só acertos":
    selecao = selecao[selecao["acertou"] == 1]

tabela = selecao[[
    "rotulo", "exame", "numero_questao", "materia", "gabarito",
    "resposta_modelo", "acertou", "segundos",
]].rename(columns={
    "rotulo": "Modelo",
    "exame": "Prova",
    "numero_questao": "Questão",
    "materia": "Matéria",
    "gabarito": "Gabarito",
    "resposta_modelo": "Resposta",
    "acertou": "Acertou",
    "segundos": "Segundos",
})
tabela["Acertou"] = tabela["Acertou"] == 1

st.caption(f"{len(tabela)} linhas")
st.dataframe(
    tabela,
    hide_index=True,
    column_config={"Acertou": st.column_config.CheckboxColumn("Acertou")},
)

# Tarefa 10, parte 2: detalhe da questão --------------------------------
st.subheader("Detalhe da questão")

if selecao.empty:
    st.info("Nenhuma questão nesta seleção. Escolha outra opção acima "
            "ou mude os filtros da barra lateral.")
else:
    escolhida = st.selectbox(
        "Questão",
        selecao.index,
        format_func=lambda i: (f"{selecao.at[i, 'exame']} · questão "
                               f"{selecao.at[i, 'numero_questao']} · "
                               f"{selecao.at[i, 'rotulo']}"),
    )
    q = selecao.loc[escolhida]

    st.markdown(f"**Prova:** {q['exame']} · **Questão:** {q['numero_questao']} "
                f"· **Matéria:** {_md(q['materia'])}")
    st.markdown(_md(q["enunciado"]))

    gabarito = str(q["gabarito"]).strip().upper()
    resposta = "" if q["sem_letra"] else str(q["resposta_modelo"]).strip().upper()
    for letra in "ABCD":
        marcas = []
        if letra == gabarito:
            marcas.append("✅ gabarito")
        if letra == resposta:
            marcas.append("🤖 resposta do modelo")
        sufixo = f" — **{' · '.join(marcas)}**" if marcas else ""
        st.markdown(f"**{letra})** {_md(q[f'alternativa_{letra.lower()}'])}{sufixo}")

    if q["sem_letra"]:
        st.warning("O modelo não respondeu com uma letra válida (A a D). "
                   "Essa resposta conta como erro.")

    with st.expander("Resposta completa do modelo"):
        st.text(q["texto_bruto"] if pd.notna(q["texto_bruto"]) else "(vazia)")

# Tarefa 11: tempo de resposta -------------------------------------------
# Os dois gráficos usam df (filtros da barra lateral), e não a seleção
# Todas / Só erros / Só acertos.
st.subheader("Tempo de resposta")
mapa_cores = cores()

varios_modelos = df["rotulo"].nunique() > 1
# Eixo cortado no percentil 99: poucas respostas muito lentas achatariam
# o resto do gráfico.
limite = df["segundos"].quantile(0.99)
limite_txt = f"{limite:.1f}".replace(".", ",")
st.caption(f"Eixo do tempo cortado em {limite_txt} s (99% das respostas); "
           "o boxplot não mostra os pontos extremos.")

fig, ax = plt.subplots(figsize=(8, 4))
sns.histplot(data=df[df["segundos"] <= limite], x="segundos", hue="rotulo",
             bins=30, palette=mapa_cores,
             # Com vários modelos, só o contorno: barras cheias se escondem.
             element="step" if varios_modelos else "bars",
             fill=not varios_modelos, ax=ax)
ax.set_title("Distribuição do tempo de resposta")
ax.set_xlabel("Segundos")
ax.set_ylabel("Questões")
legenda = ax.get_legend()
if legenda is not None:
    legenda.set_title("Modelo")
st.pyplot(fig)
plt.close(fig)

tempos = df.assign(resultado=df["acertou"].map({1: "Acertou", 0: "Errou"}))
fig, ax = plt.subplots(figsize=(8, 4))
sns.boxplot(data=tempos, x="resultado", y="segundos",
            order=["Acertou", "Errou"], color="#88CCEE",
            showfliers=False, ax=ax)
ax.set_title("Tempo nas questões acertadas e erradas")
ax.set_xlabel("")
ax.set_ylabel("Segundos")
st.pyplot(fig)
plt.close(fig)
