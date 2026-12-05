# Gera as tabelas pedidas no enunciado a partir do melhor individuo e confere o plano por fora do AG.
# Uso: python tabelas.py resultados/base
import csv, json, os, sys
import numpy as np
from dados import AEROPORTOS, OD, TV, CAPACIDADE, PRIMEIRA_PARTIDA, ULTIMA_PARTIDA, CONEXAO_MIN
from ag import decodifica, embarca

pasta = sys.argv[1] if len(sys.argv) > 1 else "resultados/base"
z = np.load(os.path.join(pasta, "melhor.npz"))
ind = [z[f"arr_{i}"] for i in range(5)]
voos = decodifica(ind)
res, ocup, resta, rotas = embarca(voos, guarda_rotas=True)
AP = AEROPORTOS


def hh(h):
    return f"{h:02d}:00" if h < 24 else f"{h - 24:02d}:00(+1)"


# ---- conferencia independente ----
erros = []
for a in np.unique(voos[:, 0]):
    v = voos[voos[:, 0] == a]
    v = v[np.argsort(v[:, 3])]
    for i, (_, o, d, p, c) in enumerate(v):
        if not PRIMEIRA_PARTIDA <= p <= ULTIMA_PARTIDA:
            erros.append(f"aviao {a}: partida fora da janela")
        if c - p != TV[o, d]:
            erros.append(f"aviao {a}: duracao errada")
        if i and (o != v[i - 1, 2] or p < v[i - 1, 4] + CONEXAO_MIN):
            erros.append(f"aviao {a}: sequencia inconsistente")
carga = np.zeros(len(voos), int)
servidos = np.zeros_like(OD)
for o, d, q, trechos in rotas:
    servidos[o, d] += q
    for t in trechos:
        carga[t] += q
    if voos[trechos[0], 1] != o or voos[trechos[-1], 2] != d:
        erros.append("rota com origem/destino errados")
    if len(trechos) == 2 and voos[trechos[1], 3] < voos[trechos[0], 4] + CONEXAO_MIN:
        erros.append("conexao menor que 1 h")
if (carga > CAPACIDADE).any():
    erros.append("voo acima da capacidade")
if not (servidos + resta == OD).all():
    erros.append("contagem de passageiros nao fecha")
print("conferencia:", "OK" if not erros else erros[:10])

# ---- TAB_AV: alocacao de voos ----
ordem = np.lexsort((voos[:, 3], voos[:, 0]))
nome_voo = {}
with open(os.path.join(pasta, "TAB_AV.csv"), "w", newline="") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["voo", "aeronave", "origem", "destino", "partida", "chegada", "passageiros"])
    cont = {}
    for i in ordem:
        a, o, d, p, c = voos[i]
        cont[a] = cont.get(a, 0) + 1
        nome_voo[i] = f"A{a + 1:03d}V{cont[a]}"
        w.writerow([nome_voo[i], f"aeronave{a + 1:03d}", AP[o], AP[d], hh(p), hh(c), ocup[i]])

# ---- TAB_AP: um cartao de embarque por passageiro ----
n = 0
with open(os.path.join(pasta, "TAB_AP.csv"), "w", newline="") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["passageiro", "origem", "destino", "voos", "partida", "chegada", "horas"])
    for o, d, q, trechos in sorted(rotas, key=lambda r: (r[0], r[1], voos[r[3][0], 3])):
        nomes = " | ".join(nome_voo[t] for t in trechos)
        p, c = voos[trechos[0], 3], voos[trechos[-1], 4]
        for _ in range(q):
            n += 1
            w.writerow([f"passageiro{n:06d}", AP[o], AP[d], nomes, hh(p), hh(c), c - p])
    for o, d in zip(*np.nonzero(resta)):
        for _ in range(resta[o, d]):
            n += 1
            w.writerow([f"passageiro{n:06d}", AP[o], AP[d], "SEM VOO", "", "", ""])

# ---- TAB_PV: plano diario por aeronave ----
with open(os.path.join(pasta, "TAB_PV.txt"), "w") as f:
    f.write("PlanoDiario: {\n")
    for a in np.unique(voos[:, 0]):
        lista = [nome_voo[i] for i in ordem if voos[i, 0] == a]
        f.write(f"  aeronave{a + 1:03d}{{{', '.join(lista)}}}\n")
    f.write("}\n")

# ---- TAB_MV: mapa de voos (trecho x horario de partida), celula = voos naquele slot ----
with open(os.path.join(pasta, "TAB_MV.csv"), "w", newline="") as f:
    w = csv.writer(f, delimiter=";")
    horas = list(range(PRIMEIRA_PARTIDA, ULTIMA_PARTIDA + 1))
    w.writerow(["origem", "destino"] + [hh(h) for h in horas])
    for o in range(len(AP)):
        for d in range(len(AP)):
            if o == d:
                continue
            linha = []
            for h in horas:
                sel = [nome_voo[i] for i in ordem if voos[i, 1] == o and voos[i, 2] == d and voos[i, 3] == h]
                linha.append(" ".join(sel))
            w.writerow([AP[o], AP[d]] + linha)

# ---- resumo final ----
esc = sum(q for _, _, q, t in rotas if len(t) == 2)
voo_por_aviao = np.bincount(voos[:, 0], minlength=400)
horas_por_aviao = np.bincount(voos[:, 0], weights=voos[:, 4] - voos[:, 3], minlength=400)
resumo = {**res,
          "tempo_medio": res["tempo_total"] / res["atendidos"],
          "minimo_teorico": int((OD * TV).sum()),
          "com_escala": int(esc), "diretos": int(res["atendidos"] - esc),
          "voos_vazios": int((ocup == 0).sum()),
          "horas_de_voo_frota": int((voos[:, 4] - voos[:, 3]).sum()),
          "voos_por_aviao_media": float(voo_por_aviao.mean()),
          "conferencia": "OK" if not erros else erros[:10]}
with open(os.path.join(pasta, "resumo.json"), "w") as f:
    json.dump(resumo, f, indent=1)
np.savez(os.path.join(pasta, "analise.npz"), voos=voos, ocup=ocup, resta=resta, servidos=servidos,
         voo_por_aviao=voo_por_aviao, horas_por_aviao=horas_por_aviao)
print(json.dumps(resumo, indent=1))
