import csv
import io
import unittest

import comparar_bases as C


def linha(**kwargs):
    q = dict(numero_exame='35', numero_questao='77', questao_extraida='True',
             resposta_definitiva='', resposta_preliminar='A',
             enunciado='Texto da questão', alternativa_a='ABC', alternativa_b='B',
             alternativa_c='C', alternativa_d='D')
    q.update(kwargs)
    return q


def comparar(a, d, modo='preliminar'):
    return C.comparar({('35', '77'): a}, {('35', '77'): d}, modo)


class CompararBases(unittest.TestCase):
    def test_troca_mesmo_comprimento(self):
        r, s = comparar(linha(), linha(alternativa_a='XYZ'))
        self.assertEqual(r[0]['acao'], 'reavaliar_texto')
        self.assertEqual(r[0]['campos_textuais'], 'alternativa_a')
        self.assertEqual(s['texto_alterado'], 1)

    def test_apenas_espacos(self):
        r, s = comparar(linha(), linha(enunciado='Texto  da questão'))
        self.assertEqual(r[0]['acao'], 'reavaliar_apenas_espacos')
        self.assertEqual(s['texto_alterado_apos_normalizar'], 0)

    def test_nova_elegivel_sem_mudar_texto(self):
        r, s = comparar(linha(questao_extraida='False'), linha())
        self.assertEqual(r[0]['acao'], 'avaliar_nova_elegivel')
        self.assertEqual(s['novas_elegiveis'], 1)

    def test_gabarito_mudou_sem_mudar_texto(self):
        r, _ = comparar(linha(), linha(resposta_preliminar='B'))
        self.assertEqual(r[0]['acao'], 'recalcular_gabarito')

    def test_fonte_mudou_sem_mudar_letra(self):
        r, _ = comparar(linha(), linha(resposta_definitiva='A'))
        self.assertEqual(r[0]['acao'], 'recalcular_gabarito')

    def test_anulada(self):
        r, _ = comparar(linha(), linha(resposta_definitiva='ANULADA'))
        self.assertEqual(r[0]['acao'], 'excluir_da_nova_selecao')

    def test_definitivo_exclui_preliminar(self):
        r, s = comparar(linha(), linha(alternativa_a='XYZ'), 'definitivo')
        self.assertEqual(r[0]['acao'], 'registrar_sem_reavaliar')
        self.assertEqual(s['elegiveis_depois'], 0)

    def test_exames_antigos_excluidos(self):
        self.assertFalse(C.elegivel(linha(numero_exame='2010.2'), 'preliminar'))

    def test_inalterada(self):
        r, _ = comparar(linha(), linha())
        self.assertEqual(r, [])

    def test_chave_duplicada_rejeitada(self):
        f = io.StringIO(newline='')
        w = csv.DictWriter(f, fieldnames=list(linha()))
        w.writeheader()
        w.writerows([linha(), linha()])
        with self.assertRaises(ValueError):
            C.ler_base(f.getvalue().encode())


if __name__ == '__main__':
    unittest.main()
