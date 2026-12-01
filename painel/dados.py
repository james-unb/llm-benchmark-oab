from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent


@st.cache_data
def carregar_respostas():
    """Versão provisória: lê só a prova 47. O Victor de Freitas troca pela versão completa."""
    df = pd.read_csv(
        RAIZ / "resultados" / "resultados_gemma4_12b-nvfp4_prova47.csv",
        dtype={"numero_exame": str},
    )
    df["modelo"] = "gemma4:12b-nvfp4"
    df["configuracao"] = "gemma4:12b-nvfp4"
    df["rotulo"] = "gemma4:12b-nvfp4"
    df["arquivo"] = "resultados_gemma4_12b-nvfp4_prova47.csv"
    df["exame"] = "XLVII"
    df["data_exame"] = pd.Timestamp("2026-09-06")
    df["materia"] = df["materia"].fillna("Sem matéria")
    df["sem_letra"] = df["resposta_modelo"].isna()
    for coluna in ["enunciado", "alternativa_a", "alternativa_b", "alternativa_c", "alternativa_d"]:
        df[coluna] = "(texto disponível na versão completa do dados.py)"
    return df, []


def total_elegiveis(regra="definitivo"):
    return 1819


def cores():
    return {"gemma4:12b-nvfp4": "#88CCEE"}


def pct(x):
    return f"{x:.1%}".replace(".", ",")
