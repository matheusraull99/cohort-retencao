"""Base ficticia de clientes com seed fixa.

Gera ~8.000 clientes ao longo de 24 meses com tres fenomenos plantados de
proposito, para a analise ter o que encontrar:

1. uma safra ruim (2025-11): campanha que trouxe cliente errado — entrada
   grande, ticket baixo e churn muito acima do normal em todos os meses de vida;
2. um mes de calendario ruim (2026-05): choque que aumenta o churn de TODAS as
   coortes ao mesmo tempo, independente da idade de cada uma;
3. upsell na linha Pro: parte dos sobreviventes expande o ticket com o tempo,
   entao existe coorte que encolhe em clientes e cresce em receita.

Dois mecanismos fazem a retencao de RECEITA descolar da de CLIENTES:
cliente Base de ticket alto cancela mais (sensibilidade a preco) e cliente
Base que fica costuma negociar desconto (contracao). Ou seja: a coorte pode
reter 80% dos clientes segurando bem menos que 80% da receita.

Nenhum dado e real. Tudo sai de random.Random(SEED).
"""

from __future__ import annotations

import dataclasses
import random

SEED = 20261216
N_MESES = 24
ANO_INICIO, MES_INICIO = 2025, 1

# crescimento da base: entradas novas crescem mes a mes (a "boa noticia" do slide)
ENTRADAS_BASE = 310
CRESCIMENTO_ENTRADAS = 1.009

# a "ma noticia": as coortes novas entram com ticket cada vez menor
# (crescimento puxado por plano de entrada e promocao)
DECLINIO_TICKET = 0.943

# probabilidade de churn na transicao para o mes de vida m (clientes Base)
HAZARD = {1: 0.09, 2: 0.07, 3: 0.17, 4: 0.08, 5: 0.075}
HAZARD_TARDIO = 0.079
FATOR_PRO = 0.35           # Pro cancela pouco
PRO_PADRAO = 0.06          # fatia Pro numa coorte comum

# contracao: cliente Base que fica pode negociar desconto
CONTRACAO_PROB = 0.11
CONTRACAO_FATOR = 0.80

# fenomenos plantados
IDX_CAMPANHA = 10          # 2025-11: a safra ruim
CAMPANHA_ENTRADAS = 1.9
CAMPANHA_CHURN = 2.3
CAMPANHA_TICKET = 0.62
CAMPANHA_PRO = 0.04

IDX_CHOQUE = 16            # 2026-05: o mes de calendario ruim
CHOQUE_CHURN = 2.2

IDX_PRO = 14               # 2026-03: coorte do lancamento Pro (upsell aparece)
PRO_LANCAMENTO = 0.55

UPSELL_PROB = 0.06         # Pro: chance mensal de expandir o ticket (m >= 3)
UPSELL_FATOR = 1.25
UPSELL_PROB_LANCAMENTO = 0.33   # na coorte do lancamento a expansao e agressiva


def rotulo_mes(idx: int) -> str:
    """Indice 0..N_MESES-1 -> rotulo 'AAAA-MM'."""
    total = (ANO_INICIO * 12 + MES_INICIO - 1) + idx
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


MESES = [rotulo_mes(i) for i in range(N_MESES)]


@dataclasses.dataclass
class Cliente:
    """Um cliente: coorte de entrada e a receita mes a mes enquanto viveu."""

    id: str
    coorte: int                 # indice do mes de entrada (0..N_MESES-1)
    produto: str                # "Base" ou "Pro"
    receitas: list[float]       # indice = mes de vida; para no churn ou no horizonte

    @property
    def coorte_rotulo(self) -> str:
        return rotulo_mes(self.coorte)


def _ticket_cheio(rng: random.Random, produto: str) -> float:
    """Ticket de tabela do plano, antes de promocao/declinio da epoca de entrada."""
    if produto == "Pro":
        return rng.triangular(380.0, 1100.0, 560.0)
    return rng.triangular(80.0, 420.0, 150.0)


def _hazard(m: int, produto: str, posicao: float, coorte: int, mes_calendario: int) -> float:
    """Probabilidade de churn na transicao m-1 -> m.

    `posicao` e onde o cliente esta na regua de ticket do plano (0 = mais
    barato, 1 = mais caro). Cliente Base caro cancela mais (sensibilidade a
    preco): e por isso que reter X% dos clientes nao e reter X% da receita.
    """
    h = HAZARD.get(m, HAZARD_TARDIO)
    if produto == "Pro":
        h *= FATOR_PRO
    else:
        h *= 0.35 + 1.9 * posicao
    if coorte == IDX_CAMPANHA:
        h *= CAMPANHA_CHURN
    if mes_calendario == IDX_CHOQUE:
        h *= CHOQUE_CHURN
    return min(h, 0.95)


def gerar(seed: int = SEED) -> list[Cliente]:
    """Gera a base inteira, deterministica para a mesma seed."""
    rng = random.Random(seed)
    clientes: list[Cliente] = []
    for c in range(N_MESES):
        n = int(ENTRADAS_BASE * CRESCIMENTO_ENTRADAS**c)
        fatia_pro = PRO_PADRAO
        fator_ticket = DECLINIO_TICKET**c
        upsell_prob = UPSELL_PROB
        if c == IDX_CAMPANHA:
            n = int(n * CAMPANHA_ENTRADAS)
            fatia_pro = CAMPANHA_PRO
            fator_ticket *= CAMPANHA_TICKET
        if c == IDX_PRO:
            fatia_pro = PRO_LANCAMENTO
            upsell_prob = UPSELL_PROB_LANCAMENTO
        for i in range(n):
            produto = "Pro" if rng.random() < fatia_pro else "Base"
            cheio = _ticket_cheio(rng, produto)
            posicao = min(max((cheio - 60.0) / 360.0, 0.0), 1.0)
            ticket = cheio * fator_ticket
            receitas = [round(ticket, 2)]
            for m in range(1, N_MESES - c):
                if rng.random() < _hazard(m, produto, posicao, c, c + m):
                    break
                if produto == "Pro" and m >= 3 and rng.random() < upsell_prob:
                    ticket *= UPSELL_FATOR
                elif produto == "Base" and rng.random() < CONTRACAO_PROB:
                    ticket *= CONTRACAO_FATOR
                receitas.append(round(ticket, 2))
            clientes.append(Cliente(f"C{c:02d}-{i:04d}", c, produto, receitas))
    return clientes


def ativos_no_mes(clientes: list[Cliente], mes: int) -> int:
    """Quantos clientes tinham receita no mes de calendario `mes`."""
    return sum(1 for cli in clientes if 0 <= mes - cli.coorte < len(cli.receitas))


def receita_no_mes(clientes: list[Cliente], mes: int) -> float:
    """Receita total do mes de calendario `mes`."""
    total = 0.0
    for cli in clientes:
        vida = mes - cli.coorte
        if 0 <= vida < len(cli.receitas):
            total += cli.receitas[vida]
    return total
