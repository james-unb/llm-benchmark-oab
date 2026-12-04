"""Compara duas versões Git da base OAB sem restaurar arquivos ou executar LLMs."""
import argparse
import csv
import io
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

CAMINHO_BASE = 'dados/questoes_oab.csv'
TEXTO = ('enunciado', 'alternativa_a', 'alternativa_b', 'alternativa_c', 'alternativa_d')
MODOS = ('definitivo', 'preliminar')
CAMPOS = ('numero_exame', 'numero_questao', 'campos_textuais', 'campos_apos_normalizar_espacos',
          'elegivel_antes', 'elegivel_depois', 'gabarito_antes', 'gabarito_depois',
          'fonte_antes', 'fonte_depois', 'acao')


def ler_base(bruto):
    leitor = csv.DictReader(io.StringIO(bruto.decode('utf-8-sig'), newline=''))
    obrigatorios = {'numero_exame', 'numero_questao', 'questao_extraida',
                    'resposta_definitiva', 'resposta_preliminar', *TEXTO}
    if not obrigatorios <= set(leitor.fieldnames or []):
        raise ValueError('Colunas obrigatórias ausentes na base.')
    dados = {}
    for linha in leitor:
        if None in linha or any(linha[k] is None for k in obrigatorios):
            raise ValueError('Registro CSV malformado.')
        chave = (linha['numero_exame'], linha['numero_questao'])
        if not all(chave) or chave in dados:
            raise ValueError(f'Chave vazia ou duplicada: {chave}')
        dados[chave] = linha
    return dados


def ler_ref(ref):
    sha = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options',
                                   ref + '^{commit}'], text=True).strip()
    bruto = subprocess.check_output(['git', 'show', f'{sha}:{CAMINHO_BASE}'])
    return sha, bruto


def normalizar(texto):
    return re.sub(r'\s+', ' ', texto).strip()


def gabarito(linha, modo):
    if linha is None:
        return '', ''
    if linha['resposta_definitiva']:
        return linha['resposta_definitiva'], 'definitivo'
    if modo == 'preliminar' and linha['resposta_preliminar']:
        return linha['resposta_preliminar'], 'preliminar'
    return '', ''


def elegivel(linha, modo):
    # Mesma regra de carregar_questoes do avaliador no commit fa69c80.
    return bool(linha and linha['questao_extraida'] == 'True'
                and linha['numero_exame'] not in ('2010.2', '2010.3')
                and gabarito(linha, modo)[0] in ('A', 'B', 'C', 'D'))


def comparar(antes, depois, modo):
    if modo not in MODOS:
        raise ValueError('Modo de gabarito inválido.')
    linhas = []
    resumo = Counter(total_antes=len(antes), total_depois=len(depois),
                     elegiveis_antes=sum(elegivel(x, modo) for x in antes.values()),
                     elegiveis_depois=sum(elegivel(x, modo) for x in depois.values()))
    for chave in sorted(antes.keys() | depois.keys(), key=lambda k: (tuple(map(int, k[0].split('.'))), int(k[1]))):
        a, d = antes.get(chave), depois.get(chave)
        ea, ed = elegivel(a, modo), elegivel(d, modo)
        ga, fa = gabarito(a, modo)
        gd, fd = gabarito(d, modo)
        campos = [k for k in TEXTO if (a or {}).get(k) != (d or {}).get(k)]
        norm = [k for k in campos if normalizar((a or {}).get(k, '')) != normalizar((d or {}).get(k, ''))]
        resumo['texto_alterado'] += bool(campos)
        resumo['texto_alterado_apos_normalizar'] += bool(norm)
        resumo['novas_elegiveis'] += ed and not ea
        resumo['deixaram_de_ser_elegiveis'] += ea and not ed
        resumo['gabarito_alterado'] += ga != gd
        resumo['fonte_alterada'] += fa != fd
        if ed and not ea:
            acao = 'avaliar_nova_elegivel'
        elif ea and not ed:
            acao = 'excluir_da_nova_selecao'
        elif ed and campos:
            # Até diferenças de espaços podem alterar a entrada exata do modelo.
            acao = 'reavaliar_texto' if norm else 'reavaliar_apenas_espacos'
        elif ed and (ga, fa) != (gd, fd):
            acao = 'recalcular_gabarito'
        elif campos or (ga, fa) != (gd, fd) or (a is None) != (d is None):
            acao = 'registrar_sem_reavaliar'
        else:
            continue
        resumo[acao] += 1
        linhas.append(dict(zip(CAMPOS, (*chave, '|'.join(campos), '|'.join(norm),
                                        ea, ed, ga, gd, fa, fd, acao))))
    return linhas, dict(resumo)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--antes', required=True, help='Commit ou tag da base anterior')
    p.add_argument('--depois', required=True, help='Commit ou tag da base posterior')
    p.add_argument('--gabarito', choices=MODOS, default='preliminar')
    p.add_argument('--saida', type=Path, required=True, help='CSV detalhado de mudanças')
    a = p.parse_args(argv)
    try:
        sha_a, bruto_a = ler_ref(a.antes)
        sha_d, bruto_d = ler_ref(a.depois)
        linhas, resumo = comparar(ler_base(bruto_a), ler_base(bruto_d), a.gabarito)
    except (ValueError, subprocess.CalledProcessError) as exc:
        p.error(str(exc))
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    with a.saida.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(linhas)
    print(json.dumps({'antes': sha_a, 'depois': sha_d, 'modo': a.gabarito, **resumo},
                     ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
