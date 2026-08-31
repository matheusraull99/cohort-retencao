"""LTV pela curva REAL de retencao, com faixa — nunca um numero unico.

Nada de "LTV = ticket / churn" com churn de um mes bom: aqui o valor de vida e
a receita acumulada por cliente ADQUIRIDO (nao por sobrevivente), somada mes a
mes pela curva observada de cada coorte. A faixa vem da variacao entre coortes
reais (quartis), e o horizonte e explicito — projetar alem do observado e chute.
"""

from __future__ import annotations

import dataclasses
import statistics

from coorte.matriz import LinhaCoorte


def ltv_coorte(linha: LinhaCoorte, horizonte: int) -> float:
    """Receita acumulada por cliente adquirido nos primeiros `horizonte` meses.

    Exige que a coorte tenha vivido o horizonte inteiro: coorte jovem nao entra
    (completar com projecao aqui viraria o chute que este modulo evita).
    """
    if linha.meses_observados < horizonte:
        raise ValueError(
            f"coorte {linha.rotulo} tem {linha.meses_observados} meses observados, "
            f"menos que o horizonte {horizonte}"
        )
    return sum(linha.receita[m] for m in range(horizonte)) / linha.tamanho


@dataclasses.dataclass
class FaixaLTV:
    """LTV mediano e a faixa entre quartis das coortes observadas."""

    horizonte: int
    coortes: int
    p25: float
    mediana: float
    p75: float


def ltv_faixa(linhas: list[LinhaCoorte], horizonte: int) -> FaixaLTV:
    """Faixa de LTV (p25, mediana, p75) das coortes com o horizonte completo."""
    valores = sorted(
        ltv_coorte(ln, horizonte) for ln in linhas if ln.meses_observados >= horizonte
    )
    if len(valores) < 4:
        raise ValueError(f"so {len(valores)} coortes com {horizonte} meses: faixa sem sentido")
    quartis = statistics.quantiles(valores, n=4)
    return FaixaLTV(horizonte, len(valores), quartis[0], quartis[1], quartis[2])
