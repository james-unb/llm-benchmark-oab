"""Testes de integracao entre o avaliador e a validacao por lista."""

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import avaliar_oab as A
import cobertura_resultados as C
import selecao_questoes as S
import validar_resultados as V


RAIZ = Path(__file__).resolve().parents[1]


class IntegracaoLista(unittest.TestCase):

    def test_protocolo_compativel_com_avaliador(self):
        campos_selecao = {"sha256_selecao"}

        self.assertEqual(
            set(V.CONFIG_PROTOCOLO),
            set(A.CONFIG_QUE_TRAVA) - campos_selecao,
        )

    def test_fluxo_completo_por_lista(self):
        base = RAIZ / "dados/questoes_oab.csv"
        origem = RAIZ / "reavaliar/questoes_a_reavaliar.csv"

        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "resultados"
            pasta.mkdir()

            esperadas = {}

            for modo in ("definitivo", "preliminar"):
                with self.subTest(gabarito=modo):
                    lista = Path(tmp) / f"lista_{modo}.csv"
                    shutil.copyfile(origem, lista)

                    pedidas = A.ler_lista_de_questoes(lista)

                    elegiveis = A.carregar_questoes(
                        base.read_bytes(), modo
                    )

                    chaves = {
                        V.chave(q) for q in elegiveis
                    }

                    total = len(chaves & set(pedidas))
                    esperadas[modo] = (total, len(chaves))

                    saida = pasta / f"simulado_{modo}.csv"

                    with patch.object(
                        A, "perguntar", return_value="A"
                    ) as modelo:
                        with contextlib.redirect_stdout(
                            io.StringIO()
                        ):
                            A.main([
                                "--modelo", "simulado",
                                "--onde", "ollama",
                                "--dados", str(base),
                                "--gabarito", modo,
                                "--questoes", str(lista),
                                "--saida", str(saida),
                            ])

                    self.assertEqual(modelo.call_count, total)

                    config = json.loads(
                        saida.with_suffix(".json").read_text(
                            encoding="utf-8"
                        )
                    )

                    self.assertEqual(
                        config["sha256_selecao"],
                        S.hash_selecao(pedidas),
                    )

                    self.assertEqual(
                        S.ler_selecao(config), set(pedidas)
                    )

                    # O validador nao depende da lista original.
                    lista.unlink()

                    resultado = V.validar(saida, base)

                    self.assertEqual(
                        resultado["respondidas"], total
                    )
                    self.assertEqual(
                        resultado["esperadas"], total
                    )
                    self.assertEqual(
                        resultado["questoes_puladas"],
                        len(pedidas) - total,
                    )
                    self.assertFalse(resultado["parcial"])
                    self.assertTrue(
                        resultado["selecao_por_lista"]
                    )

            grupos, excluidos = C.consolidar(pasta, base)

            self.assertFalse(excluidos)
            self.assertEqual(len(grupos), 2)

            for grupo in grupos:
                modo = grupo["config"]["gabarito"]
                total, base_total = esperadas[modo]
                indicadores = C.indicadores(grupo)

                self.assertEqual(
                    indicadores["cobertas"], total
                )
                self.assertEqual(
                    indicadores["total"], base_total
                )
                self.assertFalse(indicadores["repetidas"])


if __name__ == "__main__":
    unittest.main()
