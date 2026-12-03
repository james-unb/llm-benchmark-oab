"""Testes da validação por lista, sem chamadas a modelos."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import avaliar_oab as A
import cobertura_resultados as C
import selecao_questoes as S
import validar_resultados as V


class ContratoLista(unittest.TestCase):
    def test_hash_canonico(self):
        import hashlib
        esperado = hashlib.sha256(b'[["46","1"],["47","2"]]').hexdigest()
        self.assertEqual(S.hash_selecao([["47", "2"], [" 46 ", "1"]]), esperado)

    def test_chaves_invalidas(self):
        for chaves in ([], [["47", "1"], ["47", " 1 "]], [[47, "1"]],
                       [["47", "0"]], [["47"]], [["x", "1"]]):
            with self.subTest(chaves=chaves), self.assertRaises(ValueError):
                S.hash_selecao(chaves)

    def test_config_sem_lista(self):
        self.assertIsNone(S.ler_selecao({}))
        self.assertIsNone(S.ler_selecao(dict(questoes=None, questoes_selecionadas=None,
                                             sha256_selecao=None)))

    def test_config_incompleta(self):
        for c in ({"questoes": "lista.csv"}, {"questoes_selecionadas": [["47", "1"]]},
                  {"sha256_selecao": "0" * 64}):
            with self.subTest(config=c), self.assertRaises(ValueError):
                S.ler_selecao(c)

    def test_hash_adulterado(self):
        with self.assertRaisesRegex(ValueError, "Hash da seleção"):
            S.ler_selecao(dict(questoes="lista.csv", questoes_selecionadas=[["47", "2"]],
                               sha256_selecao=S.hash_selecao([["47", "1"]])))

    def test_ordem_e_puladas(self):
        q = [dict(numero_exame="47", numero_questao=n) for n in ("2", "1", "3")]
        r, puladas = S.filtrar_lista(q, {("47", "1"), ("47", "2"), ("46", "1")})
        self.assertEqual([x["numero_questao"] for x in r], ["2", "1"])
        self.assertEqual(puladas, 1)


class ValidacaoLista(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.pasta = self.raiz / "resultados"
        self.pasta.mkdir()
        self.base = self.raiz / "base.csv"
        campos = ["numero_exame", "numero_questao", "materia", "enunciado",
                  "alternativa_a", "alternativa_b", "alternativa_c", "alternativa_d",
                  "resposta_preliminar", "resposta_definitiva", "questao_extraida"]
        with self.base.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(campos)
            for e, q, g in [("46", "1", "A"), ("47", "1", "A"),
                            ("47", "2", "B"), ("47", "3", "ANULADA")]:
                w.writerow([e, q, "Civil", "Enunciado", "a", "b", "c", "d", "A", g, True])
        self.config = dict(modelo="simulado", onde="ollama", temperatura=0.0,
                           max_tokens=1024, gabarito="definitivo", prova=None, limite=None,
                           dados=str(self.base), semente=A.SEMENTE,
                           sha256_dados=V.sha256(self.base.read_bytes()),
                           sha256_script=V.sha256(Path(A.__file__).read_bytes()),
                           sha256_prompt=V.sha256(A.PROMPT.encode()))

    def gravar(self, nome, pedidas, respondidas, **extras):
        c = self.config.copy()
        if pedidas is not None:
            c.update(questoes=str(self.raiz / "inexistente.csv"),
                     questoes_selecionadas=pedidas, sha256_selecao=S.hash_selecao(pedidas))
        c.update(extras)
        p = self.pasta / (nome + ".csv")
        p.with_suffix(".json").write_text(json.dumps(c), encoding="utf-8")
        with p.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(A.CAMPOS)
            for e, q in respondidas:
                g = "B" if q == "2" else "A"
                w.writerow([e, q, "Civil", g, "definitivo", "A", int(g == "A"), 1, "A"])
        return p

    def test_lista_completa_sem_csv_original(self):
        p = self.gravar("a", [["47", "2"]], [["47", "2"]])
        r = V.validar(p, self.base)
        self.assertEqual((r["respondidas"], r["esperadas"], r["parcial"]), (1, 1, False))
        self.assertTrue(r["selecao_por_lista"])
        self.assertIn("lista", V.gerar_resumo([{"arquivo": str(p), "resultado": r}]))

    def test_lista_incompleta(self):
        p = self.gravar("a", [["47", "1"], ["47", "2"]], [["47", "1"]])
        with self.assertRaisesRegex(ValueError, "ausentes"):
            V.validar(p, self.base)
        self.assertTrue(V.validar(p, self.base, permitir_parcial=True)["parcial"])

    def test_fora_da_lista(self):
        p = self.gravar("a", [["47", "1"]], [["47", "2"]])
        with self.assertRaisesRegex(ValueError, "fora da seleção"):
            V.validar(p, self.base, permitir_parcial=True)

    def test_prova_elegibilidade_e_limite(self):
        pedidas = [["46", "1"], ["47", "1"], ["47", "2"], ["47", "3"], ["99", "1"]]
        primeira = next(q for q in A.carregar_questoes(self.base.read_bytes(), "definitivo")
                        if q["numero_exame"] == "47")
        p = self.gravar("a", pedidas, [V.chave(primeira)], prova=["47"], limite=1)
        r = V.validar(p, self.base)
        self.assertEqual((r["questoes_solicitadas"], r["questoes_puladas"], r["esperadas"]), (5, 3, 1))

    def test_lista_sem_elegiveis(self):
        p = self.gravar("a", [["47", "3"]], [])
        with self.assertRaisesRegex(ValueError, "Seleção vazia"):
            V.validar(p, self.base)

    def test_so_caminho_rejeitado(self):
        p = self.gravar("a", None, [["47", "1"]], questoes="lista.csv")
        with self.assertRaisesRegex(ValueError, "sem questoes_selecionadas"):
            V.validar(p, self.base, permitir_parcial=True)

    def test_cobertura_complementar(self):
        self.gravar("a", [["47", "1"]], [["47", "1"]])
        self.gravar("b", [["47", "2"]], [["47", "2"]])
        self.gravar("c", None, [["46", "1"]], prova=["46"])
        grupos, excluidos = C.consolidar(self.pasta, self.base)
        self.assertFalse(excluidos)
        self.assertEqual(len(grupos), 1)
        i = C.indicadores(grupos[0])
        self.assertEqual((i["cobertas"], i["total"], i["acertos"]), (3, 3, 2))
        self.assertIn("Rodadas por lista: 2", C.gerar_relatorio(grupos, excluidos))

    def test_cobertura_sobreposicao(self):
        self.gravar("a", [["47", "1"]], [["47", "1"]])
        self.gravar("b", [["47", "1"], ["47", "2"]], [["47", "1"], ["47", "2"]])
        grupos, excluidos = C.consolidar(self.pasta, self.base)
        self.assertFalse(excluidos)
        i = C.indicadores(grupos[0])
        self.assertEqual(i["cobertas"], 2)
        self.assertEqual(len(i["repetidas"]), 1)
        self.assertIsNone(i["acertos"])

    def test_campos_retomada_nao_mudam_protocolo(self):
        p = self.gravar("a", None, [["46", "1"]], prova=["46"])
        with patch.object(A, "CONFIG_QUE_TRAVA", A.CONFIG_QUE_TRAVA + ["sha256_selecao"]):
            self.assertEqual(V.validar(p, self.base)["esperadas"], 1)
            grupos, excluidos = C.consolidar(self.pasta, self.base)
            self.assertFalse(excluidos)
            self.assertEqual(len(grupos), 1)


if __name__ == "__main__":
    unittest.main()
