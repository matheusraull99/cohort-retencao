"""Saidas: heatmap no terminal, HTML autocontido com SVG e leitura executiva.

O heatmap do terminal usa so caracteres (e cor ANSI quando ha terminal de
verdade); o HTML nao referencia nada externo — abre offline em qualquer
navegador. A leitura executiva e texto gerado a partir dos achados, pronto
para colar na mensagem para a diretoria.
"""

from __future__ import annotations

import dataclasses
import html as html_mod
import sys

from coorte.analise import NRR, Desvio
from coorte.dados import rotulo_mes
from coorte.ltv import FaixaLTV
from coorte.matriz import LinhaCoorte

_RESET = "\x1b[0m"
_VERDE = "\x1b[32m"
_AMARELO = "\x1b[33m"
_VERMELHO = "\x1b[31m"


def _cor_ansi(pct: float) -> str:
    if pct >= 80:
        return _VERDE
    if pct >= 55:
        return _AMARELO
    return _VERMELHO


def heatmap_terminal(
    linhas: list[LinhaCoorte],
    receita: bool = False,
    max_vida: int | None = None,
    cores: bool | None = None,
) -> list[str]:
    """Matriz como texto: linhas de ate 98 colunas, celulas de 3 caracteres.

    `receita=False` mostra retencao de clientes; True, retencao de receita.
    Celula futura (a coorte ainda nao viveu aquele mes) sai como ' .' — nunca
    como zero. Cores ANSI so quando `cores=True` (padrao: detecta o terminal).
    """
    if cores is None:
        cores = sys.stdout.isatty()
    vidas = max(ln.meses_observados for ln in linhas)
    if max_vida is not None:
        vidas = min(vidas, max_vida + 1)
    saida = ["coorte  " + "".join(f"{'m' + str(m):>3}" for m in range(vidas))]
    for ln in linhas:
        celulas = []
        for m in range(vidas):
            if m >= ln.meses_observados:
                celulas.append("  .")
                continue
            valor = ln.retencao_receita(m) if receita else ln.retencao_clientes(m)
            pct = min(valor * 100, 999)
            texto = f"{pct:>3.0f}"
            if cores:
                texto = f"{_cor_ansi(pct)}{texto}{_RESET}"
            celulas.append(texto)
        saida.append(f"{ln.rotulo} " + "".join(celulas))
    return saida


@dataclasses.dataclass
class Achados:
    """Tudo que a analise encontrou, pronto para virar texto e HTML."""

    clientes_antes: int
    clientes_depois: int
    receita_antes: float
    receita_depois: float
    safra: Desvio
    choque: Desvio
    vazamento_mes: int
    vazamento_queda: float
    upsell: NRR
    ltv: FaixaLTV


def _moeda(v: float) -> str:
    return "R$ " + f"{v:,.0f}".replace(",", ".")


def leitura_executiva(a: Achados) -> list[str]:
    """Paragrafos curtos, um achado por linha, sem jargao de notebook."""
    cres_cli = a.clientes_depois / a.clientes_antes - 1
    cres_rec = a.receita_depois / a.receita_antes - 1
    return [
        f"A base ativa cresceu {cres_cli:.1%} em 12 meses; a receita, {cres_rec:.1%}. "
        "O funil enche mais rapido do que o balde fura, mas o balde fura.",
        f"O vazamento concentra no mes {a.vazamento_mes} de vida "
        f"({a.vazamento_queda * 100:.1f} pontos de queda na curva tipica): o problema "
        "esta nesse ponto do ciclo do cliente, nao no calendario.",
        f"A coorte {rotulo_mes(a.safra.chave)} nasceu pior que todas "
        f"({a.safra.desvio * 100:+.1f} pontos por mes vs a curva): safra de campanha, "
        "cliente errado na porta.",
        f"O mes {rotulo_mes(a.choque.chave)} derrubou todas as coortes ao mesmo tempo "
        f"({a.choque.desvio * 100:+.1f} pontos na diagonal): efeito de calendario, "
        "problema nosso naquele mes, nao das safras.",
        f"A coorte {rotulo_mes(a.upsell.coorte)} encolheu para "
        f"{a.upsell.retencao_clientes:.0%} dos clientes e esta com NRR de "
        f"{a.upsell.nrr:.0%} no mes {a.upsell.horizonte}: upsell funcionando — "
        "e o unico motor que nao depende de encher o funil.",
        f"LTV a {a.ltv.horizonte} meses pela curva real: {_moeda(a.ltv.mediana)} por "
        f"cliente adquirido, faixa {_moeda(a.ltv.p25)} a {_moeda(a.ltv.p75)} "
        f"({a.ltv.coortes} coortes completas). Campanha que paga mais que isso por "
        "cliente compra prejuizo.",
    ]


def _cor_svg(valor: float, teto: float = 1.0) -> str:
    """Interpola vermelho -> amarelo -> verde para a celula do SVG."""
    x = max(0.0, min(valor / teto, 1.0))
    if x < 0.5:
        f = x / 0.5
        r = int(214 + (210 - 214) * f)
        g = int(69 + (153 - 69) * f)
        b = int(69 + (34 - 69) * f)
    else:
        f = (x - 0.5) / 0.5
        r = int(210 + (63 - 210) * f)
        g = int(153 + (185 - 153) * f)
        b = int(34 + (80 - 34) * f)
    return f"#{r:02x}{g:02x}{b:02x}"


def _svg_matriz(linhas: list[LinhaCoorte], receita: bool, titulo: str) -> str:
    cel, rot = 34, 66
    vidas = max(ln.meses_observados for ln in linhas)
    largura = rot + vidas * cel + 10
    altura = 30 + len(linhas) * cel + 10
    partes = [
        f'<svg viewBox="0 0 {largura} {altura}" width="{largura}" '
        f'xmlns="http://www.w3.org/2000/svg" font-family="monospace" font-size="11">',
        f'<text x="4" y="14" font-size="13" fill="#c9d1d9">{html_mod.escape(titulo)}</text>',
    ]
    for m in range(vidas):
        partes.append(
            f'<text x="{rot + m * cel + cel // 2}" y="28" fill="#8b949e" '
            f'text-anchor="middle">m{m}</text>'
        )
    for i, ln in enumerate(linhas):
        y = 30 + i * cel
        partes.append(
            f'<text x="4" y="{y + 22}" fill="#8b949e">{ln.rotulo}</text>'
        )
        for m in range(ln.meses_observados):
            if m >= vidas:
                break
            valor = ln.retencao_receita(m) if receita else ln.retencao_clientes(m)
            cor = _cor_svg(valor)
            texto = f"{min(valor * 100, 999):.0f}"
            partes.append(
                f'<rect x="{rot + m * cel}" y="{y}" width="{cel - 2}" height="{cel - 2}" '
                f'rx="3" fill="{cor}"/>'
                f'<text x="{rot + m * cel + (cel - 2) / 2}" y="{y + 21}" fill="#0d1117" '
                f'text-anchor="middle">{texto}</text>'
            )
    partes.append("</svg>")
    return "".join(partes)


def gerar_html(
    linhas: list[LinhaCoorte], achados: Achados, titulo: str = "Retencao por coorte"
) -> str:
    """Pagina unica, sem CSS/JS/fonte externos: abre offline do jeito que esta."""
    paragrafos = "".join(f"<p>{html_mod.escape(p)}</p>" for p in leitura_executiva(achados))
    return (
        "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'>"
        f"<title>{html_mod.escape(titulo)}</title>"
        "<style>body{background:#0d1117;color:#c9d1d9;font-family:system-ui,sans-serif;"
        "max-width:1180px;margin:24px auto;padding:0 16px}h1{font-size:22px}"
        "h2{font-size:16px;color:#8b949e;margin-top:28px}p{line-height:1.5}"
        ".mat{overflow-x:auto;background:#161b22;padding:12px;border-radius:8px}</style>"
        f"</head><body><h1>{html_mod.escape(titulo)}</h1>"
        "<h2>Leitura executiva</h2>" + paragrafos +
        "<h2>Retencao de clientes (%)</h2><div class='mat'>"
        + _svg_matriz(linhas, receita=False, titulo="clientes ativos / tamanho da coorte")
        + "</div><h2>Retencao de receita (%)</h2><div class='mat'>"
        + _svg_matriz(linhas, receita=True, titulo="receita do mes / receita do mes 0 (NRR)")
        + "</div></body></html>"
    )
