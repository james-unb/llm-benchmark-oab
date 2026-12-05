"""Carregamento e preparo dos dados do painel (Victor de Freitas).

Funções usadas pelas páginas: carregar_respostas(), total_elegiveis(),
elegiveis_para(), cores() e pct().
"""
import json
from pathlib import Path

import pandas as pd
import seaborn as sns
import streamlit as st

# Caminhos a partir do próprio arquivo: funcionam de qualquer pasta,
# inclusive no Streamlit Cloud.
RAIZ = Path(__file__).resolve().parent.parent
PASTA_RESULTADOS = RAIZ / "resultados"
ARQUIVO_BASE = RAIZ / "dados" / "questoes_oab.csv"

COLUNAS_ESPERADAS = [
    "numero_exame", "numero_questao", "materia", "gabarito",
    "fonte_gabarito", "resposta_modelo", "acertou", "segundos",
    "texto_bruto",
]
COLUNAS_ALTERNATIVAS = ["alternativa_a", "alternativa_b",
                        "alternativa_c", "alternativa_d"]
EXAMES_SEM_ALTERNATIVA_E = ["2010.2", "2010.3"]

# Coluna da base com a resposta oficial (onde aparece "ANULADA").
# Se o nome no CSV for outro, é só ajustar aqui.
CANDIDATAS_RESPOSTA = ["resposta_definitiva", "resposta", "resposta_oficial",
                       "gabarito"]


# ---------------------------------------------------------------- Tarefa 5
def ler_rodadas():
    """Encontra os pares CSV + JSON de resultados/ e devolve
    (lista de DataFrames, lista de avisos)."""
    partes, avisos = [], []

    # glob não entra na subpasta historico/, que fica de fora.
    for csv in sorted(PASTA_RESULTADOS.glob("resultados_*.csv")):
        arq_json = csv.with_suffix(".json")
        if not arq_json.exists():
            avisos.append(f"{csv.name}: arquivo JSON da rodada não "
                          "encontrado; arquivo ignorado.")
            continue

        try:
            df = pd.read_csv(csv, dtype={"numero_exame": str})
        except Exception as erro:
            avisos.append(f"{csv.name}: não foi possível ler o CSV "
                          f"({erro}); arquivo ignorado.")
            continue

        faltando = set(COLUNAS_ESPERADAS) - set(df.columns)
        if faltando:
            avisos.append(f"{csv.name}: faltam as colunas "
                          f"{', '.join(sorted(faltando))}; arquivo ignorado.")
            continue

        try:
            config = json.loads(arq_json.read_text(encoding="utf-8"))
            if not isinstance(config, dict):
                raise ValueError("o JSON não é um objeto")
        except Exception as erro:
            avisos.append(f"{arq_json.name}: JSON inválido ({erro}); "
                          "arquivo ignorado.")
            continue

        modelo = str(config.get("modelo", "modelo desconhecido"))
        df["modelo"] = modelo
        df["configuracao"] = (
            f"{modelo} | {config.get('onde', '?')} | "
            f"temp {config.get('temperatura', '?')} | "
            f"max_tokens {config.get('max_tokens', '?')} | "
            f"gabarito {config.get('gabarito', '?')}"
        )
        # Regra de gabarito da rodada: define o denominador da cobertura.
        df["regra_gabarito"] = str(config.get("gabarito") or "definitivo")
        df["arquivo"] = csv.name
        partes.append(df)

    return partes, avisos


# ---------------------------------------------------------------- Tarefa 6
def _para_bool(serie):
    """Converte colunas que podem vir como texto ('True'/'False') em bool."""
    return serie.astype(str).str.strip().str.lower().isin(
        ["true", "1", "sim", "verdadeiro", "1.0"])


def _preenchida(serie):
    return serie.notna() & (serie.astype(str).str.strip() != "")


@st.cache_data(ttl=600)
def carregar_base():
    """Base de questões (dados/questoes_oab.csv), com BOM."""
    return pd.read_csv(ARQUIVO_BASE, encoding="utf-8-sig",
                       dtype={"numero_exame": str})


def _romano(valor):
    """'47' -> 'XLVII'. '2010.2' e '2010.3' ficam como estão."""
    texto = str(valor).strip()
    try:
        n = int(texto)
    except ValueError:
        return texto
    simbolos = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
                (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    resultado = ""
    for valor_s, letras in simbolos:
        while n >= valor_s:
            resultado += letras
            n -= valor_s
    return resultado


@st.cache_data(ttl=600)
def carregar_respostas():
    """Um DataFrame com uma linha por questão respondida em cada rodada,
    já ligado à base. Devolve (df, avisos)."""
    partes, avisos = ler_rodadas()
    if not partes:
        avisos.append("Nenhuma rodada válida encontrada em resultados/.")
        return pd.DataFrame(), avisos

    df = pd.concat(partes, ignore_index=True)
    df["numero_questao"] = pd.to_numeric(df["numero_questao"],
                                         errors="coerce").astype("Int64")
    df["acertou"] = pd.to_numeric(df["acertou"], errors="coerce")
    df["segundos"] = pd.to_numeric(df["segundos"], errors="coerce")

    # Junção com a base (esquerda: nenhuma resposta é perdida).
    base = carregar_base().copy()
    base["numero_questao"] = pd.to_numeric(base["numero_questao"],
                                           errors="coerce").astype("Int64")
    colunas_base = (["numero_exame", "numero_questao", "data_exame",
                     "enunciado"] + COLUNAS_ALTERNATIVAS)
    base = (base[colunas_base]
            .drop_duplicates(["numero_exame", "numero_questao"]))
    df = df.merge(base, on=["numero_exame", "numero_questao"], how="left")

    df["data_exame"] = pd.to_datetime(df["data_exame"], errors="coerce")
    df["exame"] = df["numero_exame"].map(_romano)
    df["materia"] = df["materia"].fillna("Sem matéria")
    df.loc[df["materia"].astype(str).str.strip() == "", "materia"] = \
        "Sem matéria"
    df["sem_letra"] = ~_preenchida(df["resposta_modelo"])

    # rotulo: nome do modelo; se o mesmo modelo tiver mais de uma
    # configuração, entra entre parênteses só o que muda entre elas
    # (ex.: "gemma4:12b-nvfp4 (gabarito preliminar)").
    df["rotulo"] = df["modelo"]
    for modelo, grupo in df.groupby("modelo"):
        configs = grupo["configuracao"].unique()
        if len(configs) < 2:
            continue
        partes = {c: c.split(" | ")[1:] for c in configs}
        comuns = set.intersection(*(set(p) for p in partes.values()))
        for config, campos in partes.items():
            diferenca = ", ".join(c for c in campos if c not in comuns)
            df.loc[df["configuracao"] == config, "rotulo"] = \
                f"{modelo} ({diferenca})"

    return df, avisos


def elegiveis_para(df):
    """Denominador da cobertura para as rodadas de df: com alguma rodada
    de gabarito preliminar, valem as questões com gabarito preliminar;
    senão, só as de gabarito definitivo."""
    if not df.empty and (df["regra_gabarito"] == "preliminar").any():
        return total_elegiveis("preliminar")
    return total_elegiveis("definitivo")


@st.cache_data(ttl=600)
def total_elegiveis(regra="definitivo"):
    """Questões da base que podem entrar no painel (denominador da
    cobertura)."""
    base = carregar_base()
    ok = _para_bool(base["questao_extraida"])
    for coluna in COLUNAS_ALTERNATIVAS:
        ok &= _preenchida(base[coluna])
    ok &= ~base["numero_exame"].astype(str).isin(EXAMES_SEM_ALTERNATIVA_E)

    if regra == "definitivo":
        ok &= _para_bool(base["gabarito_definitivo"])

    coluna_resposta = next(
        (c for c in CANDIDATAS_RESPOSTA if c in base.columns), None)
    if coluna_resposta:
        ok &= (base[coluna_resposta].astype(str).str.strip().str.upper()
               != "ANULADA")
    return int(ok.sum())


def cores():
    """Dicionário rótulo -> cor, calculado sobre os dados sem filtro para a
    cor de cada modelo não mudar quando alguém filtra."""
    df, _ = carregar_respostas()
    if df.empty:
        return {}
    rotulos = sorted(df["rotulo"].unique())
    paleta = sns.color_palette("colorblind").as_hex()
    return {r: paleta[i % len(paleta)] for i, r in enumerate(rotulos)}


def pct(x):
    return f"{x:.1%}".replace(".", ",")
