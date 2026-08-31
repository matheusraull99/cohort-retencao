"""A matriz num caso pequeno conhecido, calculado a mao."""

import unittest

from coorte.dados import Cliente
from coorte.matriz import construir


def cliente(id_, coorte, receitas, produto="Base"):
    return Cliente(id_, coorte, produto, receitas)


class TestMatrizCasoConhecido(unittest.TestCase):
    """Base de 5 clientes com a resposta certa escrita na mao.

    Coorte 0 (3 clientes):
      A vive 3 meses: 100, 100, 100
      B vive 2 meses: 100, 100
      C vive 1 mes:   200
    Coorte 1 (2 clientes):
      D vive 2 meses:  50,  50
      E vive 1 mes:    50
    Horizonte = 3 meses de calendario (0, 1, 2).
    """

    def setUp(self):
        self.base = [
            cliente("A", 0, [100.0, 100.0, 100.0]),
            cliente("B", 0, [100.0, 100.0]),
            cliente("C", 0, [200.0]),
            cliente("D", 1, [50.0, 50.0]),
            cliente("E", 1, [50.0]),
        ]
        self.linhas = construir(self.base, horizonte=3)

    def test_uma_linha_por_coorte_em_ordem(self):
        self.assertEqual([ln.coorte for ln in self.linhas], [0, 1])

    def test_ativos_por_mes_de_vida(self):
        self.assertEqual(self.linhas[0].ativos, [3, 2, 1])
        self.assertEqual(self.linhas[1].ativos, [2, 1])

    def test_receita_por_mes_de_vida(self):
        self.assertEqual(self.linhas[0].receita, [400.0, 200.0, 100.0])
        self.assertEqual(self.linhas[1].receita, [100.0, 50.0])

    def test_coorte_jovem_nao_ganha_celula_de_futuro(self):
        """A coorte 1 so pode ter 2 meses de vida num horizonte de 3 meses."""
        self.assertEqual(self.linhas[1].meses_observados, 2)
        self.assertEqual(self.linhas[0].meses_observados, 3)

    def test_mes_zero_e_sempre_cem_por_cento(self):
        for linha in self.linhas:
            self.assertEqual(linha.retencao_clientes(0), 1.0)
            self.assertEqual(linha.retencao_receita(0), 1.0)

    def test_tamanho_e_o_mes_zero(self):
        self.assertEqual(self.linhas[0].tamanho, 3)
        self.assertEqual(self.linhas[1].tamanho, 2)


class TestRetencaoClientesDiferenteDeReceita(unittest.TestCase):
    """O ponto do projeto: as duas retencoes divergem, e para os dois lados."""

    def test_perder_o_caro_derruba_receita_alem_dos_clientes(self):
        """2 de 3 clientes ficam (67%), mas o que saiu levava metade da receita."""
        base = [
            cliente("caro", 0, [200.0]),
            cliente("barato1", 0, [100.0, 100.0]),
            cliente("barato2", 0, [100.0, 100.0]),
        ]
        linha = construir(base, horizonte=2)[0]
        self.assertAlmostEqual(linha.retencao_clientes(1), 2 / 3)
        self.assertAlmostEqual(linha.retencao_receita(1), 200.0 / 400.0)
        self.assertLess(linha.retencao_receita(1), linha.retencao_clientes(1))

    def test_perder_o_barato_segura_mais_receita_que_clientes(self):
        """A divergencia nao tem sinal fixo: quem sai barato preserva receita."""
        base = [
            cliente("caro", 0, [300.0, 300.0]),
            cliente("barato1", 0, [50.0]),
            cliente("barato2", 0, [50.0]),
        ]
        linha = construir(base, horizonte=2)[0]
        self.assertAlmostEqual(linha.retencao_clientes(1), 1 / 3)
        self.assertAlmostEqual(linha.retencao_receita(1), 300.0 / 400.0)
        self.assertGreater(linha.retencao_receita(1), linha.retencao_clientes(1))

    def test_reter_oitenta_por_cento_dos_clientes_nao_e_reter_oitenta_da_receita(self):
        """8 de 10 ficam; a receita retida e 65%, nao 80%."""
        base = [cliente(f"c{i}", 0, [100.0, 100.0]) for i in range(7)]
        base.append(cliente("c7", 0, [50.0, 50.0]))
        base.append(cliente("caro1", 0, [200.0]))
        base.append(cliente("caro2", 0, [200.0]))
        linha = construir(base, horizonte=2)[0]
        self.assertAlmostEqual(linha.retencao_clientes(1), 0.8)
        self.assertAlmostEqual(linha.retencao_receita(1), 750.0 / 1150.0, places=6)
        self.assertLess(linha.retencao_receita(1), 0.66)

    def test_coorte_vazia_nao_estoura(self):
        from coorte.matriz import LinhaCoorte

        vazia = LinhaCoorte(0, [0, 0], [0.0, 0.0])
        self.assertEqual(vazia.retencao_clientes(1), 0.0)
        self.assertEqual(vazia.retencao_receita(1), 0.0)


if __name__ == "__main__":
    unittest.main()
