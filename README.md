# PSI3472 – Projeto final, parte 2: malha aérea com algoritmo genético

Hugo dos Reis (12544308) e Wender Souza (13783054) — Escola Politécnica da USP, 2026.

Planeja um dia de voos entre os 14 aeroportos do enunciado (até 400 aeronaves de 200 lugares,
partidas das 6:00 às 21:00, conexão mínima de 1 h) com um algoritmo genético, e aloca os 242 mil
passageiros da TAB_OD nos voos.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `dados.py` | TAB_TV e TAB_OD do enunciado (`python dados.py` confere as somas) |
| `ag.py` | cromossomo, decodificação, simulação de embarque (fitness), operadores e laço do AG |
| `tabelas.py` | gera TAB_AV, TAB_AP, TAB_PV e TAB_MV do melhor indivíduo e confere o plano por fora do AG |
| `graficos.py` | figuras do relatório, a partir de `resultados/*` |
| `relatorio/` | fonte do relatório e dos slides (`montar.py` → HTML, `topdf.py` → PDF) |
| `relatorio/temas/` | três visuais para os mesmos slides (aviação, institucional USP e editorial) |
| `resultados/<rodada>/` | melhor indivíduo, histórico por geração e as tabelas pedidas |

## Como reproduzir

Python 3 com `numpy` e `matplotlib`.

```
python ag.py --pop 100 --geracoes 600 --saida resultados/base
python ag.py --pop 100 --geracoes 600 --aleatoria --saida resultados/aleatoria
python ag.py --pop 100 --geracoes 600 --custo_voo 20 --saida resultados/custo20
python ag.py --pop 100 --geracoes 600 --custo_voo 100 --saida resultados/custo100
python ag.py --pop 100 --geracoes 600 --custo_voo 100 --melhora_min 0 --saida resultados/custo100_longo
python ag.py --pop 100 --geracoes 600 --aleatoria --melhora_min 0 --saida resultados/aleatoria_longo
python ag.py --pop 100 --geracoes 600 --selecao proporcional --saida resultados/proporcional
python tabelas.py resultados/base        # repetir para cada rodada
python graficos.py
```

A solução entregue é a rodada `base`. As tabelas dela estão em `resultados/base/`:
`TAB_AV.csv` (voos), `TAB_AP.csv` (um cartão por passageiro), `TAB_PV.txt` (plano diário por
aeronave) e `TAB_MV.csv` (mapa de voos por trecho e horário).

O código foi escrito com apoio de IA generativa (Claude, da Anthropic), como o enunciado
recomenda. A declaração completa está no relatório.
