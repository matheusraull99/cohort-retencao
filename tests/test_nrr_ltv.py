"""NRR por coorte e LTV com faixa — os dois numeros que a media estraga."""

import unittest

from coorte.analise import NRR, nrr_por_coorte
from coorte.ltv import ltv_coorte, ltv_faixa
from coorte.matriz import LinhaCoorte


class TestNRR(unittest.TestCase):
    def test_nrr_e_receita_do_horizonte_sobre_a_do_mes_zero(self):
        linha = LinhaCoorte(0, [100, 80, 60], [10_000.0, 9_000.0, 11_000.0])
        resultado = nrr_por_coorte([linha], horizonte=2)[0]
        self.assertAlmostEqual(resultado.nrr, 1.1)
        self.assertAlmostEqual(resultado.retencao_clientes, 0.6)

    def test_coorte_que_encolhe_e_cresce_receita_e_marcada_como_upsell(self):
        expansao = NRR(coorte=3, horizonte=9, nrr=1.06, retencao_clientes=0.58)
        self.assertTrue(expansao.upsell)

    def test_coorte_que_encolhe_nas_duas_pontas_nao_e_upsell(self):
        encolhendo = NRR(coorte=1, horizonte=9, nrr=0.34, retencao_clientes=0.36)
        self.assertFalse(encolhendo.upsell)

    def test_coorte_que_cresce_nas_duas_pontas_nao_e_upsell(self):
        """NRR > 1 com base crescendo nao prova expansao; so prova que entrou gente."""
        crescendo = NRR(coorte=1, horizonte=6, nrr=1.20, retencao_clientes=1.05)
        self.assertFalse(crescendo.upsell)

    def test_coorte_jovem_demais_fica_de_fora(self):
        """Coorte com 3 meses observados nao pode responder por um horizonte de 5."""
        jovem = LinhaCoorte(5, [100, 90, 80], [1_000.0, 900.0, 800.0])
        velha = LinhaCoorte(0, [100] * 6, [1_000.0] * 6)
        resultado = nrr_por_coorte([jovem, velha], horizonte=5)
        self.assertEqual([r.coorte for r in resultado], [0])

    def test_horizonte_e_guardado_no_resultado(self):
        linha = LinhaCoorte(0, [10, 9, 8, 7], [100.0, 90.0, 80.0, 70.0])
        self.assertEqual(nrr_por_coorte([linha], horizonte=3)[0].horizonte, 3)


class TestLTV(unittest.TestCase):
    def test_ltv_e_receita_acumulada_por_cliente_adquirido(self):
        """400 + 300 + 200 = 900 em 3 meses, dividido pelos 100 que ENTRARAM."""
        linha = LinhaCoorte(0, [100, 70, 40], [400.0, 300.0, 200.0])
        self.assertAlmostEqual(ltv_coorte(linha, horizonte=3), 9.0)

    def test_denominador_e_quem_entrou_nao_quem_sobreviveu(self):
        linha = LinhaCoorte(0, [100, 50], [1_000.0, 1_000.0])
        self.assertAlmostEqual(ltv_coorte(linha, horizonte=2), 20.0)

    def test_horizonte_maior_que_o_observado_e_erro_e_nao_chute(self):
        linha = LinhaCoorte(7, [100, 80], [1_000.0, 800.0])
        with self.assertRaises(ValueError):
            ltv_coorte(linha, horizonte=12)

    def test_horizonte_menor_corta_a_soma(self):
        linha = LinhaCoorte(0, [10, 10, 10], [100.0, 100.0, 100.0])
        self.assertAlmostEqual(ltv_coorte(linha, horizonte=1), 10.0)
        self.assertAlmostEqual(ltv_coorte(linha, horizonte=3), 30.0)

    def _coortes(self, valores_m0):
        return [
            LinhaCoorte(i, [100, 60], [v, v * 0.6])
            for i, v in enumerate(valores_m0)
        ]

    def test_faixa_vem_ordenada_e_com_a_mediana_no_meio(self):
        faixa = ltv_faixa(self._coortes([100.0, 200.0, 300.0, 400.0, 500.0]), horizonte=2)
        self.assertLess(faixa.p25, faixa.mediana)
        self.assertLess(faixa.mediana, faixa.p75)
        self.assertEqual(faixa.coortes, 5)
        self.assertEqual(faixa.horizonte, 2)

    def test_faixa_com_poucas_coortes_e_recusada(self):
        with self.assertRaises(ValueError):
            ltv_faixa(self._coortes([100.0, 200.0, 300.0]), horizonte=2)

    def test_coortes_jovens_nao_entram_na_faixa(self):
        linhas = self._coortes([100.0, 200.0, 300.0, 400.0])
        linhas.append(LinhaCoorte(9, [100], [999_999.0]))
        faixa = ltv_faixa(linhas, horizonte=2)
        self.assertEqual(faixa.coortes, 4)

    def test_faixa_nunca_e_um_ponto_so_quando_as_coortes_variam(self):
        """O motivo do modulo existir: coorte boa e coorte ruim nao tem o mesmo LTV."""
        faixa = ltv_faixa(self._coortes([80.0, 100.0, 150.0, 400.0, 900.0]), horizonte=2)
        self.assertGreater(faixa.p75 / faixa.p25, 1.5)


if __name__ == "__main__":
    unittest.main()
