"""Demo ponta a ponta: base ficticia -> matriz -> leituras -> HTML.

Roda offline, sem dependencia externa e sem escrever nada fora de `saidas/`.
Toda a saida do terminal sai dos mesmos calculos que os testes cobrem.

    python demo.py
"""

from __future__ import annotations

import pathlib
import textwrap

from coorte import analise, dados, ltv, matriz, relatorio

HORIZONTE_LTV = 12
HORIZONTE_NRR = 9
MESES_JANELA = 12
SAIDAS = pathlib.Path(__file__).parent / "saidas"


def _pct(v: float) -> str:
    return f"{v * 100:.0f}%"


def _moeda(v: float) -> str:
    return "R$ " + f"{v:,.0f}".replace(",", ".")


def _secao(titulo: str) -> None:
    print(f"\n--- {titulo} ---")


def main() -> None:
    print("cohort-retencao — a media mensal esconde em que mes de vida o cliente some")

    _secao("1. base ficticia (seed fixa, nenhum dado real)")
    clientes = dados.gerar()
    linhas = matriz.construir(clientes, dados.N_MESES)
    ini, fim = MESES_JANELA - 1, dados.N_MESES - 1
    cli_ini, cli_fim = dados.ativos_no_mes(clientes, ini), dados.ativos_no_mes(clientes, fim)
    rec_ini, rec_fim = dados.receita_no_mes(clientes, ini), dados.receita_no_mes(clientes, fim)
    print(
        f"[OK] {len(clientes)} clientes, {dados.N_MESES} meses "
        f"({dados.MESES[0]} a {dados.MESES[-1]}), seed {dados.SEED}"
    )
    print(f"[OK] {dados.rotulo_mes(ini)}: {cli_ini} ativos, {_moeda(rec_ini)} no mes")
    print(f"[OK] {dados.rotulo_mes(fim)}: {cli_fim} ativos, {_moeda(rec_fim)} no mes")
    cres_cli = cli_fim / cli_ini - 1
    cres_rec = rec_fim / rec_ini - 1
    print(
        f"[WARN] em 12 meses a base cresceu {cres_cli * 100:+.1f}% e a receita "
        f"{cres_rec * 100:+.1f}%: o slide de crescimento conta metade"
    )

    _secao("2. matriz de coortes — retencao de CLIENTES (%), m0 = mes de entrada")
    for linha in relatorio.heatmap_terminal(linhas, receita=False, max_vida=12):
        print(linha)

    _secao("3. a MESMA matriz em RECEITA (%) — celula = receita do mes / receita do m0")
    for linha in relatorio.heatmap_terminal(linhas, receita=True, max_vida=12):
        print(linha)

    _secao("4. as duas retencoes nao contam a mesma historia")
    curva_cli = analise.curva_tipica(linhas)
    curva_rec = analise.curva_tipica(linhas, receita=True)
    marcos = (1, 3, 6, 9, 12)
    print("     mes de vida     " + "".join(f"{'m' + str(m):>5}" for m in marcos))
    print("     clientes (%)    " + "".join(f"{curva_cli[m] * 100:5.0f}" for m in marcos))
    print("     receita  (%)    " + "".join(f"{curva_rec[m] * 100:5.0f}" for m in marcos))
    print("     receita/cliente " + "".join(f"{curva_rec[m] / curva_cli[m]:5.2f}" for m in marcos))
    pior = max(
        (
            (ln.retencao_clientes(m) - ln.retencao_receita(m), ln, m)
            for ln in linhas
            for m in range(1, ln.meses_observados)
            if ln.tamanho >= 200
        ),
        key=lambda t: t[0],
    )
    _gap, ln_pior, m_pior = pior
    perda = 1 - ln_pior.retencao_receita(m_pior) / ln_pior.retencao_clientes(m_pior)
    print(
        f"[ERRO] pior celula: coorte {ln_pior.rotulo} no m{m_pior} retem "
        f"{_pct(ln_pior.retencao_clientes(m_pior))} dos clientes e "
        f"{_pct(ln_pior.retencao_receita(m_pior))} da receita"
    )
    print(
        f"       {perda * 100:.0f}% menos receita do que a contagem de clientes promete — "
        "cancela quem paga mais"
    )

    _secao("5. onde o vazamento concentra")
    mes_vaz, queda = analise.mes_vazamento(curva_cli)
    print("     curva tipica de clientes: " + " ".join(f"m{m}={curva_cli[m] * 100:.0f}" for m in range(7)))
    print(
        f"[ERRO] maior queda marginal no mes {mes_vaz} de vida: "
        f"-{queda * 100:.1f} pontos numa unica transicao"
    )
    print(f"       {_pct(curva_cli[mes_vaz - 1])} -> {_pct(curva_cli[mes_vaz])} entre "
          f"m{mes_vaz - 1} e m{mes_vaz}: e ai que o onboarding falha")

    _secao("6. safra (linha) x calendario (diagonal) — a media junta os dois")
    safra = analise.coorte_desviante(linhas, curva_cli)
    choque = analise.efeito_calendario(linhas, curva_cli)[0]
    print(
        f"[ERRO] SAFRA: coorte {dados.rotulo_mes(safra.chave)} sobrevive "
        f"{safra.desvio * 100:+.1f} pontos/mes abaixo da curva ({safra.celulas} celulas)"
    )
    print("       linha inteira ruim = a coorte nasceu errada; nao adianta culpar o mes")
    print(
        f"[ERRO] CALENDARIO: {dados.rotulo_mes(choque.chave)} derrubou "
        f"{choque.celulas} coortes ao mesmo tempo ({choque.desvio * 100:+.1f} pontos)"
    )
    print("       diagonal inteira ruim = choque naquele mes; as safras estavam ok")
    s2 = analise.efeito_safra(linhas, curva_cli)[1]
    c2 = analise.efeito_calendario(linhas, curva_cli)[1]
    print(
        f"[OK] o 2o lugar de cada eixo fica em {s2.desvio * 100:+.1f} e "
        f"{c2.desvio * 100:+.1f}: os dois achados sao pontuais, nao tendencia"
    )

    _secao(f"7. net revenue retention por coorte no mes {HORIZONTE_NRR}")
    nrrs = analise.nrr_por_coorte(linhas, HORIZONTE_NRR)
    print("     coorte    clientes   receita   leitura")
    for n in nrrs[-6:]:
        marca = "upsell cobre o churn" if n.upsell else "receita cai junto"
        print(
            f"     {dados.rotulo_mes(n.coorte)}   {n.retencao_clientes * 100:7.0f}% "
            f"{n.nrr * 100:8.0f}%   {marca}"
        )
    expansao = [n for n in nrrs if n.upsell]
    for n in expansao:
        print(
            f"[OK] coorte {dados.rotulo_mes(n.coorte)} caiu para "
            f"{_pct(n.retencao_clientes)} dos clientes com NRR de "
            f"{_pct(n.nrr)}: perdeu gente e ganhou receita"
        )

    _secao(f"8. LTV a {HORIZONTE_LTV} meses pela curva real (faixa, nunca ponto)")
    faixa = ltv.ltv_faixa(linhas, HORIZONTE_LTV)
    print(
        f"[OK] mediana {_moeda(faixa.mediana)} por cliente adquirido "
        f"({faixa.coortes} coortes com o horizonte completo)"
    )
    print(
        f"[WARN] faixa entre coortes: {_moeda(faixa.p25)} a {_moeda(faixa.p75)} "
        f"— {(faixa.p75 / faixa.p25 - 1) * 100:.0f}% de distancia entre p25 e p75"
    )
    print("       CAC acima do p25 ja compra prejuizo em metade das safras")

    _secao("9. relatorio HTML autocontido (SVG por codigo, zero CDN)")
    achados = relatorio.Achados(
        clientes_antes=cli_ini,
        clientes_depois=cli_fim,
        receita_antes=rec_ini,
        receita_depois=rec_fim,
        safra=safra,
        choque=choque,
        vazamento_mes=mes_vaz,
        vazamento_queda=queda,
        upsell=expansao[0],
        ltv=faixa,
    )
    SAIDAS.mkdir(exist_ok=True)
    destino = SAIDAS / "retencao-coortes.html"
    html = relatorio.gerar_html(linhas, achados)
    destino.write_text(html, encoding="utf-8")
    print(f"[OK] saidas/retencao-coortes.html gerado ({len(html)} bytes, abre offline)")

    _secao("leitura executiva (mesmo texto que vai no HTML)")
    for paragrafo in relatorio.leitura_executiva(achados):
        for pedaco in textwrap.wrap(paragrafo, width=86):
            print("     " + pedaco)
        print()

    _secao("resumo")
    print(
        f"[OK] {len(linhas)} coortes, {len(clientes)} clientes, matriz de clientes e de receita"
    )
    print(
        f"[ERRO] base {cres_cli * 100:+.1f}% e receita {cres_rec * 100:+.1f}%: o vazamento "
        f"esta no mes {mes_vaz} de vida, nao no mes do calendario"
    )


if __name__ == "__main__":
    main()
