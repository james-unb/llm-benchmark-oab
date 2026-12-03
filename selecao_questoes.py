"""Contrato provisório de seleção por lista, sem acessar o CSV original."""
import hashlib
import json
import re


def normalizar_chaves(chaves):
    """Retorna pares de strings únicos, em ordem lexicográfica."""
    if not isinstance(chaves, (list, tuple)) or not chaves:
        raise ValueError("questoes_selecionadas deve ser uma lista não vazia.")
    pares = []
    for par in chaves:
        if (not isinstance(par, (list, tuple)) or len(par) != 2
                or any(not isinstance(v, str) for v in par)):
            raise ValueError("Chave de questão inválida: esperado par de strings.")
        exame, questao = (v.strip() for v in par)
        if (not re.fullmatch(r"[1-9][0-9]*(?:\.[1-9][0-9]*)?", exame)
                or not re.fullmatch(r"[1-9][0-9]*", questao)):
            raise ValueError("Chave de questão inválida: exame ou questão.")
        pares.append((exame, questao))
    if len(set(pares)) != len(pares):
        raise ValueError("Lista de questões contém chave duplicada.")
    return sorted(pares)


def hash_selecao(chaves):
    """SHA-256 do JSON compacto UTF-8 dos pares normalizados e ordenados."""
    canonico = json.dumps(normalizar_chaves(chaves), ensure_ascii=False,
                          separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def ler_selecao(config):
    """Retorna o conjunto de chaves solicitadas, ou None para rodadas sem lista."""
    caminho = config.get("questoes")
    chaves = config.get("questoes_selecionadas")
    esperado = config.get("sha256_selecao")
    if caminho is None and chaves is None and esperado is None:
        return None
    if not isinstance(caminho, str) or not caminho.strip():
        raise ValueError("Seleção por lista requer o campo questoes (caminho informativo).")
    if chaves is None or esperado is None:
        raise ValueError("Seleção por lista sem questoes_selecionadas ou sha256_selecao.")
    if not isinstance(esperado, str) or not re.fullmatch(r"[0-9a-f]{64}", esperado):
        raise ValueError("sha256_selecao inválido.")
    pares = normalizar_chaves(chaves)
    if hash_selecao(pares) != esperado:
        raise ValueError("Hash da seleção incompatível (sha256_selecao).")
    return set(pares)


def filtrar_lista(questoes, pedidas):
    """Preserva a ordem do avaliador e conta chaves ausentes antes do limite."""
    if pedidas is None:
        return questoes, 0
    selecionadas = [q for q in questoes
                    if (q["numero_exame"], q["numero_questao"]) in pedidas]
    encontradas = {(q["numero_exame"], q["numero_questao"]) for q in selecionadas}
    return selecionadas, len(pedidas - encontradas)
