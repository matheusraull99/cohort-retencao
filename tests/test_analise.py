"""Curva tipica, vazamento, e a separacao entre safra (linha) e calendario (diagonal)."""

import unittest

from coorte.analise import (
    coorte_desviante,
    curva_tipica,
    efeito_calendario,
    efeito_safra,
    mes_vazamento,
)
from coorte.matriz import LinhaCoorte

SOBREVIVENCIA_PADRAO = 0.9
COORTE_RUIM = 3          # a safra plantada
MES_RUIM = 8             # o mes de calendario plantado
N_COORTES = 10
HORIZONTE = 12
TICKET = 100.0


def _sobrevivencia(coorte: int, mes_calendario: int) -> float:
    if coorte == COORTE_RUIM:
        return 0.7
    if mes_calendario == MES_RUIM:
        return 0.5
    return SOBREVIVENCIA_PADRAO


def matriz_sintetica(
    n_coortes: int = N_COORTES, horizonte: int = HORIZONTE
) -> list[LinhaCoorte]:
    """Matriz com uma safra ruim e um mes de calendario ruim, ticket constante.

    Ticket constante de proposito: assim qualquer diferenca entre a retencao de
    clientes e a de receita seria bug, e o teste isola so o efeito de churn.
    """
    linhas = []
    for c in range(n_coortes):
        ativos = [10_000]
        for m in range(1, horizonte - c):
            ativos.append(round(ativos[-1] * _sobrevivencia(c, c + m)))
        linhas.append(LinhaCoorte(c, ativos, [a * TICKET for a in ativos]))
    return linhas


class TestCurvaTipica(unittest.TestCase):
    def test_comeca_em_um(self):
        curva = curva_tipica(matriz_sintetica())
        self.assertEqual(curva[0], 1.0)

    def test_e_monotona_decrescente(self):
        curva = curva_tipica(matriz_sintetica())
        for anterior, atual in zip(curva, curva[1:]):
            self.assertLessEqual(atual, anterior)

    def test_para_quando_falta_amostra(self):
        """Nenhum mes de vida entra na curva com menos de `minimo_coortes` coortes."""
        curva = curva_tipica(matriz_sintetica(), minimo_coortes=3)
        self.assertLessEqual(len(curva), HORIZONTE - 2)
        exigente = curva_tipica(matriz_sintetica(), minimo_coortes=8)
        self.assertLess(len(exigente), len(curva))

    def test_curva_de_receita_existe_e_bate_com_ticket_constante(self):
        linhas = matriz_sintetica()
        self.assertEqual(
            [round(v, 6) for v in curva_tipica(linhas)],
            [round(v, 6) for v in curva_tipica(linhas, receita=True)],
        )


class TestVazamento(unittest.TestCase):
    def test_aponta_o_mes_da_maior_queda_marginal(self):
        curva = [1.0, 0.95, 0.90, 0.60, 0.55]
        mes, queda = mes_vazamento(curva)
        self.assertEqual(mes, 3)
        self.assertAlmostEqual(queda, 0.30)

    def test_empate_nao_estoura(self):
        mes, queda = mes_vazamento([1.0, 0.9, 0.8])
        self.assertIn(mes, (1, 2))
        self.assertAlmostEqual(queda, 0.1)


class TestSafraVersusCalendario(unittest.TestCase):
    """A media junta os dois efeitos; a matriz separa porque cada um tem um eixo."""

    def setUp(self):
        self.linhas = matriz_sintetica()
        self.curva = curva_tipica(self.linhas)

    def test_a_linha_ruim_aparece_como_pior_safra(self):
        pior = coorte_desviante(self.linhas, self.curva)
        self.assertEqual(pior.chave, COORTE_RUIM)
        self.assertLess(pior.desvio, 0)

    def test_a_diagonal_ruim_aparece_como_pior_mes_de_calendario(self):
        pior = efeito_calendario(self.linhas, self.curva)[0]
        self.assertEqual(pior.chave, MES_RUIM)
        self.assertLess(pior.desvio, 0)

    def test_a_safra_ruim_nao_contamina_o_eixo_de_calendario(self):
        """Nenhum outro mes chega perto: o efeito da safra fica preso na linha dela."""
        meses = efeito_calendario(self.linhas, self.curva)
        self.assertEqual(meses[0].chave, MES_RUIM)
        self.assertGreater(abs(meses[0].desvio), 5 * abs(meses[1].desvio))

    def test_o_mes_ruim_nao_e_confundido_com_safra(self):
        piores_safras = [d.chave for d in efeito_safra(self.linhas, self.curva)[:1]]
        self.assertEqual(piores_safras, [COORTE_RUIM])

    def test_coortes_saudaveis_ficam_perto_de_zero(self):
        desvios = {d.chave: d.desvio for d in efeito_safra(self.linhas, self.curva)}
        for coorte, desvio in desvios.items():
            if coorte != COORTE_RUIM:
                self.assertLess(abs(desvio), abs(desvios[COORTE_RUIM]) / 3)

    def test_coorte_com_poucas_celulas_nao_entra_no_ranking(self):
        """A ultima coorte so tem 2 transicoes observadas: nao da para ranquear."""
        chaves = [d.chave for d in efeito_safra(self.linhas, self.curva)]
        self.assertNotIn(N_COORTES - 1, chaves)


class TestPisoDeCelulas(unittest.TestCase):
    """Sem piso, o choque de calendario se disfarca de safra na ponta da matriz.

    Matriz sem nenhuma safra ruim: o unico problema e o mes de calendario 4. A
    coorte 3 nasceu saudavel, mas a UNICA transicao que ela chegou a viver caiu
    justamente naquele mes.
    """

    def setUp(self):
        self.linhas = []
        for c in range(5):
            ativos = [10_000]
            for m in range(1, 5 - c):
                ativos.append(round(ativos[-1] * (0.5 if c + m == 4 else 0.9)))
            self.linhas.append(LinhaCoorte(c, ativos, [a * TICKET for a in ativos]))
        self.curva = curva_tipica(self.linhas)

    def test_sem_piso_uma_coorte_saudavel_e_acusada_de_safra_ruim(self):
        sem_piso = efeito_safra(self.linhas, self.curva, minimo_celulas=1)
        self.assertEqual(sem_piso[0].chave, 3)
        self.assertEqual(sem_piso[0].celulas, 1)

    def test_com_o_piso_padrao_ninguem_e_acusado_a_toa(self):
        self.assertEqual(efeito_safra(self.linhas, self.curva), [])

    def test_o_eixo_de_calendario_continua_acusando_o_mes_certo(self):
        pior = efeito_calendario(self.linhas, self.curva, minimo_celulas=1)[0]
        self.assertEqual(pior.chave, 4)

    def test_toda_celula_com_transicao_e_contada_uma_vez(self):
        total_linhas = sum(d.celulas for d in efeito_safra(self.linhas, self.curva))
        total_diagonais = sum(d.celulas for d in efeito_calendario(self.linhas, self.curva))
        self.assertEqual(total_linhas, total_diagonais)

    def test_sem_anomalia_nenhum_eixo_acusa(self):
        """Matriz perfeitamente regular: os desvios encostam em zero nos dois eixos."""
        linhas = [
            LinhaCoorte(c, [10_000, 9_000, 8_100], [1e6, 9e5, 8.1e5])
            for c in range(4)
        ]
        curva = curva_tipica(linhas)
        for grupo in (efeito_safra(linhas, curva), efeito_calendario(linhas, curva)):
            for desvio in grupo:
                self.assertAlmostEqual(desvio.desvio, 0.0, places=6)


if __name__ == "__main__":
    unittest.main()
