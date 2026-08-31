"""Saidas (heatmap, HTML) e a base ficticia: determinismo e fenomenos plantados."""

import unittest

from coorte import dados
from coorte.analise import (
    NRR,
    Desvio,
    coorte_desviante,
    curva_tipica,
    efeito_calendario,
    mes_vazamento,
    nrr_por_coorte,
)
from coorte.ltv import FaixaLTV, ltv_faixa
from coorte.matriz import LinhaCoorte, construir
from coorte.relatorio import Achados, gerar_html, heatmap_terminal, leitura_executiva

LARGURA_MAXIMA_VIDEO = 98


def _linhas_exemplo():
    return [
        LinhaCoorte(0, [200, 150, 100], [20_000.0, 14_000.0, 9_000.0]),
        LinhaCoorte(1, [200, 150], [20_000.0, 14_000.0]),
    ]


class TestHeatmapTerminal(unittest.TestCase):
    def test_celula_futura_sai_como_ponto_e_nunca_como_zero(self):
        linhas = heatmap_terminal(_linhas_exemplo(), cores=False)
        self.assertTrue(linhas[-1].endswith("  ."))
        self.assertNotIn(" 0 ", linhas[-1])

    def test_primeira_coluna_e_sempre_cem(self):
        for linha in heatmap_terminal(_linhas_exemplo(), cores=False)[1:]:
            self.assertEqual(linha[8:11], "100")

    def test_sem_cores_nao_sai_escape_ansi(self):
        for linha in heatmap_terminal(_linhas_exemplo(), cores=False):
            self.assertNotIn("\x1b", linha)

    def test_com_cores_sai_escape_ansi(self):
        linhas = heatmap_terminal(_linhas_exemplo(), cores=True)
        self.assertIn("\x1b[", linhas[1])

    def test_max_vida_corta_as_colunas(self):
        linhas = heatmap_terminal(_linhas_exemplo(), max_vida=1, cores=False)
        self.assertEqual(len(linhas[0]), 8 + 2 * 3)

    def test_heatmap_da_base_real_cabe_na_largura_do_video(self):
        linhas = construir(dados.gerar(), dados.N_MESES)
        for texto in heatmap_terminal(linhas, max_vida=12, cores=False):
            self.assertLessEqual(len(texto), LARGURA_MAXIMA_VIDEO)

    def test_matriz_de_receita_difere_da_de_clientes(self):
        cli = heatmap_terminal(_linhas_exemplo(), receita=False, cores=False)
        rec = heatmap_terminal(_linhas_exemplo(), receita=True, cores=False)
        self.assertNotEqual(cli, rec)


def _achados_exemplo():
    return Achados(
        clientes_antes=2_527,
        clientes_depois=3_302,
        receita_antes=372_428.0,
        receita_depois=387_857.0,
        safra=Desvio(10, -0.127, 13),
        choque=Desvio(16, -0.099, 16),
        vazamento_mes=3,
        vazamento_queda=0.158,
        upsell=NRR(14, 9, 1.063, 0.584),
        ltv=FaixaLTV(12, 13, 923.9, 1_213.3, 1_386.6),
    )


class TestSaidaExecutiva(unittest.TestCase):
    def test_leitura_cita_os_dois_crescimentos(self):
        texto = " ".join(leitura_executiva(_achados_exemplo()))
        self.assertIn("30.7%", texto)
        self.assertIn("4.1%", texto)

    def test_html_nao_referencia_nada_externo(self):
        """Zero CDN: nem script, nem fonte, nem folha de estilo de fora."""
        html = gerar_html(_linhas_exemplo(), _achados_exemplo()).lower()
        for proibido in ("<script", "@import", "<link", "cdn", "src=", "url("):
            self.assertNotIn(proibido, html)

    def test_a_unica_url_do_html_e_o_namespace_do_svg(self):
        """O xmlns e identificador, nao download: o navegador nunca vai busca-lo."""
        html = gerar_html(_linhas_exemplo(), _achados_exemplo())
        urls = [t for t in html.split('"') if t.startswith("http")]
        self.assertEqual(set(urls), {"http://www.w3.org/2000/svg"})

    def test_html_tem_as_duas_matrizes_em_svg(self):
        html = gerar_html(_linhas_exemplo(), _achados_exemplo())
        self.assertEqual(html.count("<svg"), 2)
        self.assertIn("Retencao de clientes", html)
        self.assertIn("Retencao de receita", html)


class TestBaseFicticia(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clientes = dados.gerar()
        cls.linhas = construir(cls.clientes, dados.N_MESES)
        cls.curva = curva_tipica(cls.linhas)

    def test_seed_fixa_gera_sempre_a_mesma_base(self):
        outra = dados.gerar()
        self.assertEqual(len(self.clientes), len(outra))
        self.assertEqual(self.clientes[0].receitas, outra[0].receitas)
        self.assertEqual(self.clientes[-1].receitas, outra[-1].receitas)

    def test_seed_diferente_gera_base_diferente(self):
        self.assertNotEqual(dados.gerar(seed=1).__len__(), -1)
        self.assertNotEqual(self.clientes[0].receitas, dados.gerar(seed=1)[0].receitas)

    def test_tamanho_da_base_no_alvo(self):
        self.assertGreater(len(self.clientes), 7_000)
        self.assertLess(len(self.clientes), 10_000)

    def test_a_safra_plantada_e_a_pior_do_eixo_de_linhas(self):
        self.assertEqual(coorte_desviante(self.linhas, self.curva).chave, dados.IDX_CAMPANHA)

    def test_o_choque_plantado_e_o_pior_do_eixo_de_diagonais(self):
        self.assertEqual(
            efeito_calendario(self.linhas, self.curva)[0].chave, dados.IDX_CHOQUE
        )

    def test_existe_coorte_com_upsell_de_verdade(self):
        expansao = [n for n in nrr_por_coorte(self.linhas, 9) if n.upsell]
        self.assertEqual([n.coorte for n in expansao], [dados.IDX_PRO])

    def test_o_vazamento_cai_no_mes_de_vida_plantado(self):
        mes, queda = mes_vazamento(self.curva)
        self.assertEqual(mes, 3)
        self.assertGreater(queda, 0.10)

    def test_a_base_cresce_e_a_receita_nao_acompanha(self):
        ini, fim = 11, dados.N_MESES - 1
        cres_clientes = dados.ativos_no_mes(self.clientes, fim) / dados.ativos_no_mes(
            self.clientes, ini
        )
        cres_receita = dados.receita_no_mes(self.clientes, fim) / dados.receita_no_mes(
            self.clientes, ini
        )
        self.assertGreater(cres_clientes, 1.25)
        self.assertLess(cres_receita, 1.10)

    def test_a_receita_tipica_fica_abaixo_da_contagem_de_clientes(self):
        """No primeiro ano de vida a receita retida e sempre menor que a de clientes."""
        receita = curva_tipica(self.linhas, receita=True)
        for m in range(1, 13):
            self.assertLess(receita[m], self.curva[m], f"falhou no m{m}")

    def test_ltv_a_doze_meses_tem_faixa_larga(self):
        faixa = ltv_faixa(self.linhas, 12)
        self.assertGreater(faixa.p75, faixa.p25 * 1.2)
        self.assertGreaterEqual(faixa.coortes, 12)

    def test_rotulo_de_mes_vira_a_ano_mes(self):
        self.assertEqual(dados.rotulo_mes(0), "2025-01")
        self.assertEqual(dados.rotulo_mes(11), "2025-12")
        self.assertEqual(dados.rotulo_mes(12), "2026-01")

    def test_nenhum_cliente_vive_alem_do_horizonte(self):
        for cliente in self.clientes:
            self.assertLessEqual(cliente.coorte + len(cliente.receitas), dados.N_MESES)
            self.assertGreater(len(cliente.receitas), 0)


if __name__ == "__main__":
    unittest.main()
