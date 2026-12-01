import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[1]
ESPEC = importlib.util.spec_from_file_location(
    "extrator_oab", RAIZ / "src" / "extensao" / "extractor.py"
)
E = importlib.util.module_from_spec(ESPEC)
ESPEC.loader.exec_module(E)


def bloco_questao(numero, cabecalho=None):
    cabecalho = cabecalho or f"Questão {numero}"
    return "\n".join(
        [cabecalho, f"Enunciado {numero}.", "A) opção A", "B) opção B", "C) opção C", "D) opção D"]
    )


class ExtratorQuestoes(unittest.TestCase):
    def test_delimita_questoes_consecutivas_sem_vazar_marcador(self):
        texto = bloco_questao(1) + "\n" + bloco_questao(2)

        questoes = E._questoes(texto)

        self.assertEqual([q["numero_questao"] for q in questoes], [1, 2])
        self.assertNotIn("Questão 2", questoes[0]["alternativa_d"])
        self.assertEqual(questoes[1]["enunciado"], "Enunciado 2.")
        self.assertTrue(all(q["questao_extraida"] for q in questoes))

    def test_reconhece_marcadores_asterisco_e_sem_espaco(self):
        blocos = []
        for numero in range(1, 30):
            if numero == 22:
                cabecalho = "Questão 22*"
            elif numero == 29:
                cabecalho = "Questão29"
            else:
                cabecalho = f"Questão {numero}"
            blocos.append(bloco_questao(numero, cabecalho))

        questoes = E._questoes("\n".join(blocos), limite_questao=80)

        self.assertEqual(len(questoes), 29)
        self.assertEqual([q["numero_questao"] for q in questoes], list(range(1, 30)))
        self.assertTrue(all(q["questao_extraida"] for q in questoes))

    def test_remove_cabecalhos_sem_apagar_mencao_legitima(self):
        texto = (
            "Depois da aprovação no Exame de Ordem Unificado e da inscrição.\n"
            "X EXAME DE ORDEM UNIFICADO – TIPO 01 – BRANCA Página 4\n"
            "XXX Exame de Ordem Unificado\n"
            "40º EXAME DO ORDEM UNIFICADO \uf020\n"
            "Texto final."
        )

        limpo = E._remover_cabecalhos_pagina(texto)

        self.assertIn("aprovação no Exame de Ordem Unificado", limpo)
        self.assertNotIn("TIPO 01", limpo)
        self.assertNotIn("XXX Exame de Ordem Unificado", limpo)
        self.assertNotIn("40º EXAME", limpo)
        self.assertIn("Texto final.", limpo)


class ExtratorOCR(unittest.TestCase):
    def test_ocr_por_colunas_apenas_nos_cadernos_confirmados(self):
        casos = {
            "15_2014_T4/15_2014_T4 - Caderno de Prova 01.pdf": True,
            "16_2015_T1/16_2015_T1 - Caderno de Prova 01.pdf": True,
            "35_2022_T3/35_2022_T3 - PROVA - Caderno de Prova - Tipo 1.pdf": True,
            "15_2014_T4/15_2014_T4 - gabarito_preliminar.pdf": False,
            "27_2018_T4/27_2018_T4 - prova_tipo_1.pdf": False,
        }

        for caminho, esperado in casos.items():
            with self.subTest(caminho=caminho):
                self.assertEqual(E._usa_ocr_por_colunas(Path(caminho)), esperado)

    def test_ocr_proativo_restrito_a_xv_e_xvi(self):
        xv = Path("15_2014_T4/Caderno de Prova 01.pdf")
        xvi = Path("16_2015_T1/Caderno de Prova 01.pdf")
        xxxv = Path("35_2022_T3/Caderno de Prova - Tipo 1.pdf")

        self.assertTrue(E._usa_ocr_proativo_por_colunas(xv))
        self.assertTrue(E._usa_ocr_proativo_por_colunas(xvi))
        self.assertFalse(E._usa_ocr_proativo_por_colunas(xxxv))

    def test_seleciona_ocr_de_coluna_ou_pagina_inteira(self):
        pagina = object()
        motor = object()
        numpy = object()
        with (
            patch.object(E, "_ocr_caderno_em_colunas", return_value="colunas") as colunas,
            patch.object(E, "_ocr_pagina_inteira", return_value="pagina") as inteira,
        ):
            self.assertEqual(E._ocr_pagina(pagina, motor, numpy, duas_colunas=True), "colunas")
            colunas.assert_called_once_with(pagina, motor, numpy)
            inteira.assert_not_called()

            self.assertEqual(E._ocr_pagina(pagina, motor, numpy, duas_colunas=False), "pagina")
            inteira.assert_called_once_with(pagina, motor, numpy)

    def test_ocr_vazio_preserva_texto_do_pdf(self):
        self.assertEqual(E._usar_texto_ocr("texto original", "  \n"), "texto original")
        self.assertEqual(E._usar_texto_ocr("texto original", "texto OCR"), "texto OCR")


if __name__ == "__main__":
    unittest.main()
