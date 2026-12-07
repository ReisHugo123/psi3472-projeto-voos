# Graficos do relatorio a partir de resultados/*/historico.json e analise.npz.
# Uso: python graficos.py   (rodar depois do ag.py e do tabelas.py)
import json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from dados import AEROPORTOS, COORD, OD, TV, CAPACIDADE

R = "resultados"
FIG = "figuras"
os.makedirs(FIG, exist_ok=True)
TINTA, CINZA = "#1b1e22", "#8a8f96"
plt.rcParams.update({"font.family": "Bahnschrift", "font.size": 10, "figure.dpi": 150,
                     "axes.grid": True, "grid.color": "#d6d1c6", "grid.linestyle": "--", "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": TINTA,
                     "axes.labelcolor": TINTA, "xtick.color": TINTA, "ytick.color": TINTA, "text.color": TINTA,
                     "axes.titlelocation": "left", "axes.titlesize": 11, "axes.titleweight": "normal",
                     "legend.frameon": False, "savefig.transparent": True})
NOME = {"base": "base (custo 0)", "aleatoria": "pop. inicial aleatória",
        "aleatoria_longo": "pop. inicial aleatória", "custo100_longo": "custo 100 h/voo",
        "custo20": "custo 20 h/voo", "custo100": "custo 100 h/voo",
        "proporcional": "roleta proporcional"}
COR = {"base": TINTA, "aleatoria": "#c8553d", "aleatoria_longo": "#c8553d", "custo100_longo": "#2f6690",
       "custo20": "#5b8c5a", "custo100": "#2f6690", "proporcional": "#d99a00"}
MIN = (OD * TV).sum()


def hist(nome):
    return json.load(open(os.path.join(R, nome, "historico.json")))["historico"]


def longo(r):
    # a rodada sem criterio de parada usa a mesma semente: e a mesma trajetoria, so que continuada
    return r + "_longo" if os.path.exists(os.path.join(R, r + "_longo", "historico.json")) else r


def marca_parada(a, r, embaixo=False):
    if longo(r) != r:
        g = hist(r)[-1]["geracao"]
        a.axvline(g, color=COR[r], ls=":", lw=1)
        y = a.get_ylim()[0] if embaixo else a.get_ylim()[1]
        a.annotate(f"critério de 1% pararia aqui (g{g})", (g, y), xytext=(3, 5 if embaixo else -12),
                   textcoords="offset points", fontsize=7, color=COR[r])


def salva(nome):
    plt.tight_layout()
    plt.savefig(os.path.join(FIG, nome))
    plt.close()


rodadas = [r for r in NOME if os.path.exists(os.path.join(R, r, "historico.json"))]

# 1) evolucao do fitness (melhor e media)
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
for r in ("base", longo("aleatoria")):
    h = hist(r)
    g = [x["geracao"] for x in h]
    for a in ax:
        a.plot(g, [x["fit_melhor"] / 1e3 for x in h], color=COR[r], label=f"{NOME[r]}: melhor")
        a.plot(g, [x["fit_media"] / 1e3 for x in h], color=COR[r], ls="--", alpha=0.6, label=f"{NOME[r]}: média")
for a in ax:
    a.axhline(MIN / 1e3, color=CINZA, ls=":", lw=1.4, label="mínimo teórico")
    a.set_xlabel("geração")
    a.set_ylabel("fitness (mil passageiro·hora)")
ax[0].set_title("Escala completa")
marca_parada(ax[0], "aleatoria")
ax[1].set_title("Zoom na rodada base, perto do mínimo")
ax[1].set_ylim(MIN / 1e3 * 0.995, MIN / 1e3 * 1.10)
ax[1].set_xlim(-1, hist("base")[-1]["geracao"] + 4)
ax[0].legend(fontsize=7)
salva("evolucao_fitness.png")

# 2) passageiros atendidos e diversidade (rodada aleatoria)
h = hist(longo("aleatoria"))
g = [x["geracao"] for x in h]
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
ax[0].plot(g, [x["atendidos"] / 1e3 for x in h], color=COR["aleatoria"])
ax[0].axhline(OD.sum() / 1e3, color=CINZA, ls=":", lw=1.4, label="demanda total (242 mil)")
ax[0].set_xlabel("geração"); ax[0].set_ylabel("passageiros atendidos (mil)")
ax[0].set_title("Melhor indivíduo de cada geração"); ax[0].legend(fontsize=8, loc="center right")
marca_parada(ax[0], "aleatoria", embaixo=True)
for r in [longo("aleatoria"), "base"] + (["proporcional"] if "proporcional" in rodadas else []):
    hh = hist(r)
    ax[1].plot([x["geracao"] for x in hh], [100 * x["diversidade"] for x in hh], color=COR[r], label=NOME[r])
ax[1].set_xlabel("geração"); ax[1].set_ylabel("genes de destino diferentes do melhor (%)")
ax[1].set_title("Diversidade da população"); ax[1].legend(fontsize=8)
salva("atendidos_diversidade.png")

# 3) voos e avioes ao longo das geracoes, com custo por voo
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
for r in ("base", "custo20", longo("custo100")):
    hh = hist(r)
    gg = [x["geracao"] for x in hh]
    ax[0].plot(gg, [x["voos"] for x in hh], color=COR[r], label=NOME[r])
    ax[1].plot(gg, [x["tempo_total"] / x["atendidos"] for x in hh], color=COR[r], label=NOME[r])
ax[0].set_xlabel("geração"); ax[0].set_ylabel("voos no plano"); ax[0].legend(fontsize=8)
marca_parada(ax[0], "custo100")
ax[1].axhline(MIN / OD.sum(), color=CINZA, ls=":", lw=1.4, label="mínimo teórico")
ax[1].set_xlabel("geração"); ax[1].set_ylabel("tempo médio por passageiro (h)"); ax[1].legend(fontsize=8)
salva("custo_voo.png")

# 4) analise do melhor plano de cada rodada
resumos = {r: json.load(open(os.path.join(R, r, "resumo.json"))) for r in rodadas
           if os.path.exists(os.path.join(R, r, "resumo.json"))}
a = np.load(os.path.join(R, "base", "analise.npz"))
voos, ocup = a["voos"], a["ocup"]
vpa = a["voo_por_aviao"]; hpa = a["horas_por_aviao"]
fig, ax = plt.subplots(1, 3, figsize=(11, 3.3))
ax[0].hist(vpa, bins=np.arange(-0.5, vpa.max() + 1.5), color="#2f6690", edgecolor="#f5f2ec")
ax[0].set_xlabel("voos por aeronave"); ax[0].set_ylabel("aeronaves")
ax[1].hist(hpa, bins=np.arange(-0.5, hpa.max() + 1.5), color="#2f6690", edgecolor="#f5f2ec")
ax[1].set_xlabel("horas de voo por aeronave")
ax[2].hist(100 * ocup / CAPACIDADE, bins=np.arange(0, 105, 5), color="#2f6690", edgecolor="#f5f2ec")
ax[2].set_xlabel("ocupação do voo (%)"); ax[2].set_ylabel("voos")
salva("frota_base.png")

# 5) mapa da malha do melhor plano (espessura = numero de voos no trecho)
n = np.zeros((14, 14), int)
for _, o, d, _, _ in voos:
    n[min(o, d), max(o, d)] += 1
fig, ax = plt.subplots(figsize=(5.2, 5.6))
for o in range(14):
    for d in range(o + 1, 14):
        if n[o, d]:
            ax.plot([COORD[o][0], COORD[d][0]], [COORD[o][1], COORD[d][1]], color="#2f6690",
                    lw=0.3 + n[o, d] / 12, alpha=0.5, zorder=1)
x, y = zip(*COORD)
ax.scatter(x, y, s=OD.sum(1) / 150, color="#ffc20e", zorder=2, edgecolor=TINTA, lw=1.2)
for i, s in enumerate(AEROPORTOS):
    ax.annotate(s, COORD[i], xytext=(4, 4), textcoords="offset points", fontsize=9, weight="bold")
ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
for lado in ax.spines.values():
    lado.set_visible(False)
plt.tight_layout(); plt.savefig(os.path.join(FIG, "mapa_capa.png"))   # sem titulo, para a capa dos slides
ax.set_title("Melhor plano (base): voos por trecho")
salva("mapa_malha.png")

# 6) voos decolando por hora no melhor plano
fig, ax = plt.subplots(figsize=(6, 3))
ax.bar(range(6, 22), np.bincount(voos[:, 3], minlength=22)[6:22], color="#2f6690")
ax.set_xlabel("hora de partida"); ax.set_ylabel("voos")
salva("partidas_por_hora.png")

print("figuras:", sorted(os.listdir(FIG)))
print(json.dumps({r: {k: resumos[r][k] for k in ("atendidos", "tempo_total", "tempo_medio", "voos",
                                                   "voos_vazios", "avioes_usados", "ocupacao_media", "com_escala")}
                  for r in resumos}, indent=1))
