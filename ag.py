# Algoritmo genetico para o plano diario de voos (PSI3472, projeto final).
# Uso: python ag.py --pop 60 --geracoes 400 --saida resultados/base
import argparse, json, os, time
import numpy as np
from multiprocessing import Pool
from dados import (TV, OD, N_AP, N_AVIOES, CAPACIDADE, PRIMEIRA_PARTIDA, ULTIMA_PARTIDA, CONEXAO_MIN)

K = 8                  # trechos por aeronave no cromossomo
ESPERA_MAX = 2         # horas extras de solo que o gene de espera pode pedir
CONEXAO_MAX = 6        # espera maxima de um passageiro numa escala (condicao de contorno nossa)
PENALIDADE = 24        # horas cobradas por passageiro nao atendido


# ---------- genotipo -> fenotipo ----------
def decodifica(ind):
    """Transforma o cromossomo de um individuo na lista de voos (TAB_AV).
    Qualquer cromossomo gera um plano valido: o aviao sempre sai de onde esta."""
    base, ini, dest, esp, ativo = ind
    voos = []
    for a in np.where(ativo)[0]:
        local, t = base[a], ini[a]
        for k in range(K):
            d = dest[a, k]
            if d == local:          # destino igual ao local = fica parado uma hora
                t += 1
                continue
            if t > ULTIMA_PARTIDA:
                break
            cheg = t + TV[local, d]
            voos.append((a, local, d, t, cheg))
            local, t = d, cheg + CONEXAO_MIN + esp[a, k]
    return np.array(voos, dtype=np.int32).reshape(-1, 5)


# ---------- avaliacao (simulacao do embarque) ----------
def embarca(voos, guarda_rotas=False):
    """Aloca os passageiros da TAB_OD nos voos: primeiro voos diretos, depois uma escala,
    sempre o itinerario mais curto antes. Devolve as metricas e os assentos usados."""
    n = len(voos)
    livres = np.full(n, CAPACIDADE)
    resta = OD.copy()
    tempo_total = 0
    rotas = []
    o, d, dep, cheg = voos[:, 1], voos[:, 2], voos[:, 3], voos[:, 4]

    # 1) voos diretos, do mais cedo para o mais tarde
    for i in np.lexsort((dep, d, o)):
        q = min(resta[o[i], d[i]], livres[i])
        if q:
            resta[o[i], d[i]] -= q
            livres[i] -= q
            tempo_total += q * (cheg[i] - dep[i])
            if guarda_rotas:
                rotas.append((o[i], d[i], q, (i,)))

    # 2) uma escala: pares (chega em x) -> (sai de x) com conexao entre 1 h e CONEXAO_MAX
    if resta.sum():
        pa, pb = [], []
        for x in range(N_AP):
            A = np.where((d == x) & (livres > 0))[0]
            B = np.where((o == x) & (livres > 0))[0]
            if len(A) == 0 or len(B) == 0:
                continue
            aa, bb = np.meshgrid(A, B, indexing="ij")
            aa, bb = aa.ravel(), bb.ravel()
            folga = dep[bb] - cheg[aa]
            ok = (folga >= CONEXAO_MIN) & (folga <= CONEXAO_MAX) & (o[aa] != d[bb])
            ok &= resta[o[aa], d[bb]] > 0
            pa.append(aa[ok]); pb.append(bb[ok])
        if pa:
            pa, pb = np.concatenate(pa), np.concatenate(pb)
            dur = cheg[pb] - dep[pa]
            ordem = np.argsort(dur, kind="stable")
            for i, j, h in zip(pa[ordem].tolist(), pb[ordem].tolist(), dur[ordem].tolist()):
                oo, dd = o[i], d[j]
                q = min(resta[oo, dd], livres[i], livres[j])
                if q:
                    resta[oo, dd] -= q
                    livres[i] -= q
                    livres[j] -= q
                    tempo_total += q * h
                    if guarda_rotas:
                        rotas.append((oo, dd, q, (i, j)))

    nao_atendidos = int(resta.sum())
    ocup = CAPACIDADE - livres
    res = {
        "tempo_total": int(tempo_total),
        "nao_atendidos": nao_atendidos,
        "atendidos": int(OD.sum() - nao_atendidos),
        "voos": int(n),
        "voos_usados": int((ocup > 0).sum()),
        "avioes_usados": int(len(np.unique(voos[ocup > 0, 0]))) if n else 0,
        "ocupacao_media": float(ocup.sum() / max(1, n) / CAPACIDADE),
    }
    return res, ocup, resta, rotas


def fitness(res, custo_voo=0.0):
    # menor e melhor: horas de viagem + penalidade por quem ficou + custo opcional por voo
    return res["tempo_total"] + PENALIDADE * res["nao_atendidos"] + custo_voo * res["voos"]


def avalia(args):
    ind, custo_voo = args
    res, _, _, _ = embarca(decodifica(ind))
    return fitness(res, custo_voo), res


# ---------- populacao inicial ----------
def individuo_aleatorio(rng, guiado):
    """guiado=True sorteia bases e destinos proporcionais a demanda (inicializacao por criterio)."""
    saida = OD.sum(1) / OD.sum()
    base = rng.choice(N_AP, N_AVIOES, p=saida) if guiado else rng.integers(0, N_AP, N_AVIOES)
    ini = rng.integers(PRIMEIRA_PARTIDA, PRIMEIRA_PARTIDA + 3, N_AVIOES)
    esp = rng.integers(0, ESPERA_MAX + 1, (N_AVIOES, K)) * (rng.random((N_AVIOES, K)) < 0.3)
    dest = np.empty((N_AVIOES, K), dtype=np.int64)
    for a in range(N_AVIOES):
        local = base[a]
        for k in range(K):
            if guiado:
                p = OD[local] / OD[local].sum()
                dest[a, k] = rng.choice(N_AP, p=p)
            else:
                dest[a, k] = rng.integers(0, N_AP)
            local = dest[a, k] if dest[a, k] != local else local
    return [base, ini, dest, esp, np.ones(N_AVIOES, dtype=bool)]


# ---------- operadores geneticos ----------
def seleciona(rng, n_pop, n, fit=None):
    # roleta pelo ranking: o 1o tem peso n_pop, o ultimo peso 1 (ninguem fica de fora)
    # com fit (so para comparar): roleta proporcional ao fitness, peso 1/F porque F e minimizado
    peso = np.arange(n_pop, 0, -1, dtype=float) if fit is None else 1.0 / np.asarray(fit)
    return rng.choice(n_pop, n, p=peso / peso.sum())


def cruza(rng, pai, mae):
    """Corte de um ponto, sempre na fronteira entre aeronaves: cada aviao herda o plano inteiro
    de um dos pais, entao nenhum plano e cortado no meio."""
    c = rng.integers(1, N_AVIOES)
    f1 = [np.concatenate([p[:c], m[c:]]) for p, m in zip(pai, mae)]
    f2 = [np.concatenate([m[:c], p[c:]]) for p, m in zip(pai, mae)]
    return f1, f2


def muta(rng, ind, taxa):
    base, ini, dest, esp, ativo = [g.copy() for g in ind]
    for a in np.where(rng.random(N_AVIOES) < taxa)[0]:
        r, k = rng.random(), rng.integers(K)
        if r < 0.55:
            dest[a, k] = rng.integers(0, N_AP)          # troca o destino de um trecho
        elif r < 0.8:
            esp[a, k] = rng.integers(0, ESPERA_MAX + 1)  # muda o tempo de solo
        elif r < 0.9:
            ini[a] = rng.integers(PRIMEIRA_PARTIDA, PRIMEIRA_PARTIDA + 4)
        elif r < 0.95:
            base[a] = rng.integers(0, N_AP)
        else:
            ativo[a] = not ativo[a]                     # liga ou desliga a aeronave
    return [base, ini, dest, esp, ativo]


# ---------- laco principal ----------
def roda(pop=60, geracoes=400, guiada=True, elite=3, p_cruz=0.9, taxa_mut=0.05, custo_voo=0.0,
         janela=30, melhora_min=0.01, semente=1, saida="resultados/base", procs=10, selecao="ranking"):
    rng = np.random.default_rng(semente)
    populacao = [individuo_aleatorio(rng, guiado=guiada and i % 2 == 0) for i in range(pop)]
    hist = []
    t0 = time.time()
    with Pool(procs) as pool:
        for g in range(geracoes):
            avals = pool.map(avalia, [(ind, custo_voo) for ind in populacao])
            fit = np.array([a[0] for a in avals])
            ordem = np.argsort(fit)
            populacao = [populacao[i] for i in ordem]
            avals = [avals[i] for i in ordem]
            fit = fit[ordem]
            melhor = avals[0][1]
            hist.append({"geracao": g, "fit_melhor": float(fit[0]), "fit_media": float(fit.mean()),
                         "fit_pior": float(fit[-1]), **melhor,
                         "diversidade": float(np.mean([(p[2] != populacao[0][2]).mean() for p in populacao[1:]]))})
            if g % 10 == 0:
                print(f"g{g:4d} fit={fit[0]:.0f} media={fit.mean():.0f} atendidos={melhor['atendidos']} "
                      f"voos={melhor['voos']} {time.time() - t0:.0f}s", flush=True)
            # criterio de parada: menos de 1% de melhora nas ultimas 'janela' geracoes
            if melhora_min > 0 and g >= janela and (hist[g - janela]["fit_melhor"] - fit[0]) / hist[g - janela]["fit_melhor"] < melhora_min:
                print(f"parou na geracao {g}: melhora < {melhora_min:.0%} em {janela} geracoes")
                break
            nova = [populacao[i] for i in range(elite)]          # elitismo
            while len(nova) < pop:
                i, j = seleciona(rng, pop, 2, fit if selecao == "proporcional" else None)
                f1, f2 = (cruza(rng, populacao[i], populacao[j]) if rng.random() < p_cruz
                          else (populacao[i], populacao[j]))
                nova += [muta(rng, f1, taxa_mut), muta(rng, f2, taxa_mut)]
            populacao = nova[:pop]

    os.makedirs(saida, exist_ok=True)
    np.savez(os.path.join(saida, "melhor.npz"), *populacao[0])
    params = dict(pop=pop, guiada=guiada, geracoes=geracoes, elite=elite, p_cruz=p_cruz, taxa_mut=taxa_mut,
                  custo_voo=custo_voo, janela=janela, melhora_min=melhora_min, semente=semente, selecao=selecao,
                  K=K, conexao_max=CONEXAO_MAX, penalidade=PENALIDADE, segundos=round(time.time() - t0))
    with open(os.path.join(saida, "historico.json"), "w") as f:
        json.dump({"parametros": params, "historico": hist}, f, indent=1)
    return hist


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pop", type=int, default=60)
    ap.add_argument("--geracoes", type=int, default=400)
    ap.add_argument("--taxa_mut", type=float, default=0.05)
    ap.add_argument("--custo_voo", type=float, default=0.0)
    ap.add_argument("--semente", type=int, default=1)
    ap.add_argument("--melhora_min", type=float, default=0.01, help="0 desliga o criterio de parada")
    ap.add_argument("--aleatoria", action="store_true", help="populacao inicial sem guia pela demanda")
    ap.add_argument("--selecao", choices=["ranking", "proporcional"], default="ranking")
    ap.add_argument("--saida", default="resultados/base")
    a = ap.parse_args()
    roda(pop=a.pop, geracoes=a.geracoes, guiada=not a.aleatoria, taxa_mut=a.taxa_mut, custo_voo=a.custo_voo,
         melhora_min=a.melhora_min, semente=a.semente, saida=a.saida, selecao=a.selecao)
