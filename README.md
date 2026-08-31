# cohort-retencao

Análise de coortes e retenção em Python puro: matriz de mês de entrada × mês de vida,
com retenção medida em **clientes** e em **receita**, separação entre efeito de safra e
efeito de calendário, NRR por coorte, LTV com faixa e relatório HTML autocontido.

Sem dependência externa. Sem rede. Nenhum dado real — a base é fictícia, gerada com
seed fixa.

---

## O problema de negócio

A reunião mensal olha um número: "a base ativa cresceu 30% no ano". Todo mundo aplaude.
Ninguém pergunta o que a receita fez no mesmo período — e nesta base ela cresceu 4,1%.
São 26 pontos de diferença que a média mensal não tem como mostrar, porque a média
mistura clientes que entraram ontem com clientes que estão há dois anos.

Pior: quando a retenção cai num mês, a discussão trava numa pergunta que a média não
responde. A culpa é da **safra** (uma coorte que entrou errada, por causa de uma
campanha que trouxe o cliente errado) ou do **calendário** (um mês em que alguma coisa
quebrou e derrubou todas as coortes ao mesmo tempo, independente da idade)? As duas
coisas aparecem iguais no gráfico de linha mensal, e a ação é oposta: no primeiro caso
você conserta a aquisição, no segundo você conserta o produto naquele mês.

A matriz de coortes separa os dois porque cada efeito desenha num eixo diferente: a
safra ruim é uma **linha** inteira ruim; o mês ruim é uma **diagonal** inteira ruim.
E medir a mesma matriz em receita, e não só em contagem de clientes, mostra a terceira
história: reter 80% dos clientes não é reter 80% da receita, porque quem cancela
primeiro raramente é o cliente médio.

## O que o projeto faz

- **Matriz de coortes** (`coorte/matriz.py`): mês de entrada na linha, mês de vida na
  coluna. Cada célula guarda clientes ativos e receita. Célula que ainda não aconteceu
  fica vazia, nunca zero — zero seria mentira e derrubaria todas as médias.
- **Duas retenções** (clientes e receita) sobre a mesma matriz, com a curva típica de
  cada uma lado a lado.
- **Safra × calendário** (`coorte/analise.py`): desvio médio de sobrevivência marginal
  contra a curva típica, agregado por linha (safra) e por diagonal (calendário).
- **Vazamento**: o mês de vida com a maior queda marginal da curva típica — onde o
  cliente some, não em que mês do ano.
- **NRR por coorte**: coorte que encolhe em clientes mas cresce em receita é upsell
  funcionando, e é o único motor que não depende de encher o funil.
- **LTV com faixa** (`coorte/ltv.py`): receita acumulada por cliente **adquirido**
  (não por sobrevivente), pela curva real, com p25/mediana/p75 entre coortes. Nunca um
  número único, nunca `ticket / churn`.
- **Saídas** (`coorte/relatorio.py`): heatmap no terminal (caracteres + cor ANSI),
  HTML autocontido com as duas matrizes em SVG gerado por código (zero CDN) e uma
  leitura executiva em texto corrido.

## Como rodar

```bash
python demo.py                              # demo completo, ~1 s, offline
python -m unittest discover -s tests -v     # 64 testes
```

O demo escreve um único arquivo: `saidas/retencao-coortes.html`. Abre offline, direto
do disco, em qualquer navegador.

## Decisões de projeto

- **Célula futura é vazia, não zero.** Uma coorte de 3 meses não tem retenção no m12.
  Preencher com zero é o erro clássico que faz a matriz "melhorar" quando você adiciona
  coortes novas.
- **Piso de células para acusar um efeito** (`MINIMO_CELULAS = 3`). Foi o detalhe que
  mais atrapalhou: na ponta direita da matriz existem coortes com uma ou duas transições
  observadas, e se uma delas cai num mês de choque, a média da linha inteira despenca —
  o efeito de calendário se disfarça de safra ruim exatamente nas coortes mais novas.
  Há um teste que demonstra o bug com o piso desligado.
- **LTV divide pelo tamanho da coorte, não pelos sobreviventes.** Dividir pelos
  sobreviventes infla o LTV justamente nas coortes ruins, que é onde ele mais engana.
- **Coorte que não viveu o horizonte inteiro não entra no LTV.** Projetar o resto da
  curva é chute; aqui isso levanta `ValueError`.
- **Nada de dependência externa e nada de rede.** Biblioteca padrão, SVG escrito à mão.
  O relatório precisa abrir num notebook sem internet.

## Limitações

- A base é fictícia e os fenômenos (safra ruim, mês de choque, upsell) foram plantados
  de propósito para a análise ter o que encontrar. Em base real o sinal é mais sujo.
- A separação safra × calendário é uma decomposição simples de desvio médio contra a
  curva típica, não um modelo age-period-cohort completo — que, aliás, é
  matematicamente indeterminado sem uma restrição extra (idade + período = coorte).
- Não há projeção de curva: tudo que o projeto reporta é observado.
- Retenção é medida por mês-calendário; contrato anual ou cobrança irregular precisaria
  de outra granularidade.

## Por que isso importa numa vaga de RPA

Automação de dados que só move arquivo não vale muito. O que vale é o robô que entrega
o número já lido: em qual mês de vida o cliente some, qual safra nasceu errada, qual
mês quebrou para todo mundo, e qual é a faixa de LTV que o time de aquisição não pode
ultrapassar. Este projeto é o formato que um relatório recorrente deveria ter — rodar
sozinho, ser determinístico, gerar um HTML que abre offline e vir com a leitura
executiva pronta, em vez de despejar uma planilha para alguém interpretar na sexta.

## Licença

MIT — veja `LICENSE`.
