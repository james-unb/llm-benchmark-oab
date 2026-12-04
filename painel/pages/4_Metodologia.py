import streamlit as st

from dados import carregar_respostas, total_elegiveis

st.title("Metodologia")

elegiveis = f"{total_elegiveis():,}".replace(",", ".")

# 1 ---------------------------------------------------------------------
st.header("De onde vêm os dados")
st.markdown(
    """
Os dados são as **provas objetivas (tipo 1) da 1ª fase da OAB**, coletadas
pelo time de dados do projeto, com enunciados, alternativas e gabaritos.

As **respostas das IAs** vêm dos arquivos da pasta `resultados/`. Cada rodada
(um modelo respondendo a uma prova) gera um par de arquivos: um **CSV** com
uma linha por questão respondida e um **JSON** com a configuração usada
(modelo, temperatura, regra de gabarito etc.). Quando uma rodada nova é
adicionada à pasta, ela aparece no painel sem nenhuma mudança no código.
"""
)

# 2 ---------------------------------------------------------------------
st.header("Quais questões entram")
st.markdown(
    f"""
O painel considera **{elegiveis} questões elegíveis**. Uma questão é elegível
quando:

- o texto da questão foi extraído da prova;
- as alternativas **A a D** estão preenchidas;
- o **gabarito é o definitivo** (não o preliminar);
- a questão **não foi anulada**;
- ela não pertence às provas **2010.2 e 2010.3**, que ficam de fora porque
  tinham uma alternativa E e o painel trabalha com quatro alternativas.

Rodadas com configurações diferentes (temperatura, regra de gabarito) **nunca
são somadas**: cada configuração aparece separada nos gráficos.
"""
)

# 3 ---------------------------------------------------------------------
st.header("Como ler os números")
st.markdown(
    """
- **Acurácia:** percentual de questões respondidas corretamente.
- **Cobertura:** quantas questões distintas já foram respondidas, dividido
  pelo total de questões elegíveis. Mostra o quanto da base já foi avaliado.
- **Aprovação:** a 1ª fase da OAB exige **50% de acertos (40 de 80
  questões)**. A linha tracejada dos gráficos marca esse limite.
- **Sem letra válida:** quando o modelo não responde com uma letra de A a D,
  a resposta conta como **erro** e aparece em separado.
- **Número de questões:** toda acurácia deve ser lida junto de quantas
  questões ela representa; com poucas questões, o percentual oscila muito.
"""
)

# 4 ---------------------------------------------------------------------
st.header("Limitações")
st.markdown(
    """
- Por enquanto há **poucos modelos e poucas provas** avaliados, então as
  comparações ainda são limitadas.
- A **matéria está vazia** nas questões anteriores ao exame XVI; elas
  aparecem como "Sem matéria".
- Cada matéria tem de **2 a 8 questões por prova**, o que torna a acurácia
  por matéria pouco estável.
- A rodada antiga da pasta `resultados/historico/` foi feita antes das
  correções da base e **não é pontuação validada**, por isso fica fora do
  painel.
"""
)

# 5 ---------------------------------------------------------------------
st.header("Rodadas carregadas")
df, avisos = carregar_respostas()

if df.empty:
    st.info("Nenhuma rodada carregada.")
else:
    rodadas = (
        df.sort_values("data_exame")
        .groupby("arquivo")
        .agg(
            Configuração=("configuracao", "first"),
            Provas=("exame", lambda s: ", ".join(dict.fromkeys(s))),
            Questões=("numero_questao", "count"),
        )
        .reset_index()
        .rename(columns={"arquivo": "Arquivo"})
    )
    st.dataframe(rodadas, hide_index=True)

for aviso in avisos:
    st.warning(aviso)
