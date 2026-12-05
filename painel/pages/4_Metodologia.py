import streamlit as st

from dados import carregar_respostas, total_elegiveis

st.title("Metodologia")

elegiveis = f"{total_elegiveis():,}".replace(",", ".")
elegiveis_preliminar = f"{total_elegiveis('preliminar'):,}".replace(",", ".")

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
Uma questão é elegível quando:

- o texto da questão foi extraído da prova;
- as alternativas **A a D** estão preenchidas;
- a questão **não foi anulada**;
- ela não pertence às provas **2010.2 e 2010.3**, que ficam de fora porque
  tinham uma alternativa E e o painel trabalha com quatro alternativas.

O total depende da **regra de gabarito** da rodada (campo `gabarito` do JSON):
são **{elegiveis} questões** com gabarito definitivo e **{elegiveis_preliminar}**
quando a rodada aceita também o gabarito preliminar. A cobertura de cada
rodada usa o total da sua regra.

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
- As comparações valem só para os **modelos já avaliados** (lista em
  "Rodadas carregadas", abaixo).
- As rodadas completas usam **gabarito preliminar** quando não há definitivo;
  por isso não são somadas às rodadas de gabarito definitivo.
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
