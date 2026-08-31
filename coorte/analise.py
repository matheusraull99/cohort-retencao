"""Leituras da matriz: curva tipica, safra x calendario, vazamento e NRR.

A pergunta central: quando uma celula esta ruim, a culpa e da COORTE (linha —
uma safra que nasceu pior) ou do MES DE CALENDARIO (diagonal — um choque que
pegou todas as coortes ao mesmo tempo)? A media mensal nao separa os dois; a
matriz separa, porque cada efeito desenha num eixo diferente.
"""

from __future__ import annotations

import dataclasses
import statistics

from coorte.matriz import LinhaCoorte


def curva_tipica(
    linhas: list[LinhaCoorte], minimo_coortes: int = 3, receita: bool = False
) -> list[float]:
    """Retencao mediana por mes de vida (so meses com amostra suficiente).

    `receita=False` devolve a curva de CLIENTES; `True`, a de RECEITA. As duas
    contam historias diferentes e a distancia entre elas e o achado do projeto.
    """
    curva = []
    m = 0
    while True:
        valores = [
            ln.retencao_receita(m) if receita else ln.retencao_clientes(m)
            for ln in linhas
            if m < ln.meses_observados
        ]
        if len(valores) < minimo_coortes:
            break
        curva.append(statistics.median(valores))
        m += 1
    return curva


def mes_vazamento(curva: list[float]) -> tuple[int, float]:
    """Mes de vida com a maior queda marginal da curva tipica."""
    quedas = [(curva[m - 1] - curva[m], m) for m in range(1, len(curva))]
    queda, mes = max(quedas)
    return mes, queda


@dataclasses.dataclass
class Desvio:
    """Desvio medio de sobrevivencia marginal em relacao ao esperado pela curva."""

    chave: int          # indice da coorte (linha) ou do mes de calendario (diagonal)
    desvio: float       # media de (sobrevivencia observada - esperada), em fracao
    celulas: int


def _sobrevivencias(linhas: list[LinhaCoorte], curva: list[float]):
    """Gera (coorte, mes_vida, mes_calendario, observado - esperado) por celula."""
    for ln in linhas:
        for m in range(1, min(ln.meses_observados, len(curva))):
            if ln.ativos[m - 1] == 0 or curva[m - 1] == 0:
                continue
            observada = ln.ativos[m] / ln.ativos[m - 1]
            esperada = curva[m] / curva[m - 1]
            yield ln.coorte, m, ln.coorte + m, observada - esperada


MINIMO_CELULAS = 3
"""Menos que isso nao e um efeito, e uma celula com sorte.

Foi o detalhe que mais atrapalhou: o canto direito da matriz tem coortes com
uma ou duas transicoes observadas, e uma delas cair num mes de choque puxa a
media da LINHA inteira para baixo. Sem esse piso, o efeito de calendario se
disfarca de safra ruim exatamente nas coortes mais novas.
"""


def _agrupar(pares, minimo_celulas: int) -> list[Desvio]:
    agrupado: dict[int, list[float]] = {}
    for chave, d in pares:
        agrupado.setdefault(chave, []).append(d)
    return sorted(
        (
            Desvio(c, statistics.fmean(ds), len(ds))
            for c, ds in agrupado.items()
            if len(ds) >= minimo_celulas
        ),
        key=lambda x: x.desvio,
    )


def efeito_safra(
    linhas: list[LinhaCoorte], curva: list[float], minimo_celulas: int = MINIMO_CELULAS
) -> list[Desvio]:
    """Desvio medio por LINHA: coorte que nasceu pior (ou melhor) que a curva."""
    return _agrupar(
        ((coorte, d) for coorte, _m, _cal, d in _sobrevivencias(linhas, curva)),
        minimo_celulas,
    )


def efeito_calendario(
    linhas: list[LinhaCoorte], curva: list[float], minimo_celulas: int = MINIMO_CELULAS
) -> list[Desvio]:
    """Desvio medio por DIAGONAL: mes de calendario que pegou todas as coortes."""
    return _agrupar(
        ((cal, d) for _coorte, _m, cal, d in _sobrevivencias(linhas, curva)),
        minimo_celulas,
    )


def coorte_desviante(linhas: list[LinhaCoorte], curva: list[float]) -> Desvio:
    """A coorte que mais desvia para baixo da curva tipica."""
    return efeito_safra(linhas, curva)[0]


@dataclasses.dataclass
class NRR:
    """Net revenue retention da coorte num horizonte de meses de vida."""

    coorte: int
    horizonte: int
    nrr: float                  # receita[h] / receita[0]
    retencao_clientes: float    # ativos[h] / ativos[0]

    @property
    def upsell(self) -> bool:
        """Encolheu em clientes mas segurou/cresceu a receita: expansao real."""
        return self.nrr > 1.0 and self.retencao_clientes < 1.0


def nrr_por_coorte(linhas: list[LinhaCoorte], horizonte: int) -> list[NRR]:
    """NRR de cada coorte que ja viveu `horizonte` meses."""
    resultado = []
    for ln in linhas:
        if ln.meses_observados > horizonte:
            resultado.append(
                NRR(
                    ln.coorte,
                    horizonte,
                    ln.retencao_receita(horizonte),
                    ln.retencao_clientes(horizonte),
                )
            )
    return resultado
