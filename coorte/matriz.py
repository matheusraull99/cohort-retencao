"""Matriz de coortes: mes de entrada (linha) x mes de vida (coluna).

Cada celula guarda quantos clientes da coorte ainda estavam ativos naquele mes
de vida e quanta receita geraram. Dai saem as duas retencoes — de clientes e de
receita — que contam historias diferentes: perder os clientes que gastam mais
derruba a receita muito antes de derrubar a contagem.
"""

from __future__ import annotations

import dataclasses

from coorte.dados import Cliente, rotulo_mes


@dataclasses.dataclass
class LinhaCoorte:
    """Uma linha da matriz: a vida inteira observada de uma coorte."""

    coorte: int
    ativos: list[int]           # indice = mes de vida
    receita: list[float]

    @property
    def rotulo(self) -> str:
        return rotulo_mes(self.coorte)

    @property
    def tamanho(self) -> int:
        return self.ativos[0]

    def retencao_clientes(self, m: int) -> float:
        """Fracao da coorte ainda ativa no mes de vida m (m0 = 1.0)."""
        return self.ativos[m] / self.ativos[0] if self.ativos[0] else 0.0

    def retencao_receita(self, m: int) -> float:
        """Receita do mes de vida m sobre a receita do mes 0 (o NRR da coorte)."""
        return self.receita[m] / self.receita[0] if self.receita[0] else 0.0

    @property
    def meses_observados(self) -> int:
        return len(self.ativos)


def construir(clientes: list[Cliente], horizonte: int) -> list[LinhaCoorte]:
    """Monta a matriz a partir da base. `horizonte` = total de meses observados.

    Uma coorte nascida no mes c so tem celulas ate o mes de vida horizonte-1-c:
    o resto ainda nao aconteceu e NAO entra como zero (zero seria mentira).
    """
    por_coorte: dict[int, list[Cliente]] = {}
    for cli in clientes:
        por_coorte.setdefault(cli.coorte, []).append(cli)

    linhas = []
    for c in sorted(por_coorte):
        grupo = por_coorte[c]
        vida_max = horizonte - c
        ativos, receita = [], []
        for m in range(vida_max):
            vivos = [cli for cli in grupo if m < len(cli.receitas)]
            ativos.append(len(vivos))
            receita.append(round(sum(cli.receitas[m] for cli in vivos), 2))
        linhas.append(LinhaCoorte(c, ativos, receita))
    return linhas
