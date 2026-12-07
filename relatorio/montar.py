"""Monta o relatorio a partir de fonte.html + resultados.html e dos numeros das rodadas.

  {{base.atendidos}}  -> numero da rodada 'base' (resumo.json / historico.json), ja formatado em pt-BR
  {{FIG:nome}}        -> numero da figura, na ordem de primeira aparicao
  {{TAB:nome}}        -> numero da tabela, idem
Nenhum numero do texto e digitado a mao: se a rodada mudar, o texto muda junto.

Uso:  python montar.py   (gera PSI3472-Projeto-Voos-Relatorio.html; depois topdf.py)
"""
import json, os, re, sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
from dados import OD, TV  # noqa: E402

RODADAS = ["base", "aleatoria", "custo20", "custo100", "custo100_longo", "aleatoria_longo", "proporcional"]


def inteiro(x):
    return f"{int(round(x)):,}".replace(",", ".")


def dec(x, n=2):
    return f"{x:.{n}f}".replace(".", ",")


D = {}
minimo = int((OD * TV).sum())
D["minimo"] = inteiro(minimo)
D["minimo_medio"] = dec(minimo / OD.sum())
D["demanda"] = inteiro(OD.sum())

for r in RODADAS:
    pasta = os.path.join(RAIZ, "resultados", r)
    if not os.path.exists(os.path.join(pasta, "resumo.json")):
        continue
    s = json.load(open(os.path.join(pasta, "resumo.json"), encoding="utf-8"))
    h = json.load(open(os.path.join(pasta, "historico.json"), encoding="utf-8"))
    H, P = h["historico"], h["parametros"]
    if s["conferencia"] != "OK":
        raise SystemExit(f"{r}: conferencia do plano falhou: {s['conferencia']}")
    for k in ("atendidos", "nao_atendidos", "tempo_total", "voos", "voos_vazios", "voos_usados",
              "avioes_usados", "com_escala", "diretos", "horas_de_voo_frota"):
        D[f"{r}.{k}"] = inteiro(s[k])
    D[f"{r}.tempo_medio"] = dec(s["tempo_medio"])
    D[f"{r}.ocupacao"] = dec(100 * s["ocupacao_media"], 1)
    D[f"{r}.ocupacao_usados"] = dec(100 * s["ocupacao_media"] * s["voos"] / max(1, s["voos_usados"]), 1)
    D[f"{r}.acima0"] = dec(100 * (H[0]["fit_melhor"] / minimo - 1), 1)
    D[f"{r}.acima_minimo"] = dec(100 * (s["tempo_total"] / minimo - 1))
    D[f"{r}.custo_voos"] = inteiro(P["custo_voo"] * s["voos"])
    D[f"{r}.ger"] = inteiro(H[-1]["geracao"])
    D[f"{r}.seg"] = inteiro(P["segundos"])
    D[f"{r}.fit0"] = inteiro(H[0]["fit_melhor"])
    D[f"{r}.fitF"] = inteiro(H[-1]["fit_melhor"])
    D[f"{r}.media0"] = inteiro(H[0]["fit_media"])
    D[f"{r}.div0"] = dec(100 * H[0]["diversidade"], 0)
    D[f"{r}.divF"] = dec(100 * H[-1]["diversidade"], 0)
    D[f"{r}.at0"] = inteiro(H[0]["atendidos"])
    D[f"{r}.nao0"] = inteiro(OD.sum() - H[0]["atendidos"])
    D[f"{r}.voos0"] = inteiro(H[0]["voos"])
    # geracao em que o criterio de 1% em 30 geracoes pararia (para as rodadas sem parada)
    para = next((g for g in range(30, len(H))
                 if (H[g - 30]["fit_melhor"] - H[g]["fit_melhor"]) / H[g - 30]["fit_melhor"] < 0.01), None)
    D[f"{r}.para1"] = inteiro(para) if para is not None else "–"
    if para is not None:
        D[f"{r}.voos_para1"] = inteiro(H[para]["voos"])
        D[f"{r}.fit_para1"] = inteiro(H[para]["fit_melhor"])
    # pressao de selecao: quanto o pior da populacao esta acima do melhor, e a diversidade
    for g in (20, 40):
        if g < len(H):
            pct = 100 * (H[g]["fit_pior"] / H[g]["fit_melhor"] - 1)
            D[f"{r}.pior_acima{g}"] = dec(pct, 0 if pct >= 10 else 1)
            D[f"{r}.div{g}"] = dec(100 * H[g]["diversidade"], 0)
    # melhor fitness numa geracao fixa (para comparar curvas)
    for g in (50, 100, 200, 300):
        if g < len(H):
            D[f"{r}.fit{g}"] = inteiro(H[g]["fit_melhor"])
            D[f"{r}.voos{g}"] = inteiro(H[g]["voos"])
            D[f"{r}.nao{g}"] = inteiro(H[g]["nao_atendidos"])

corpo = "\n".join(open(os.path.join(AQUI, n), encoding="utf-8").read()
                  for n in ("fonte.html", "resultados.html"))
corpo = corpo.replace("{{RESULTADOS}}", "")
longos = os.path.join(AQUI, "longos.html")
corpo = corpo.replace("{{LONGOS}}", open(longos, encoding="utf-8").read() if os.path.exists(longos) else "")


def codigo(m):
    import html as h
    txt = open(os.path.join(RAIZ, m.group(1)), encoding="utf-8").read()
    return '<pre class="codigo">' + h.escape(txt) + "</pre>"


corpo = re.sub(r"\{\{CODIGO:([a-z_]+\.py)\}\}", codigo, corpo)


def trechos():
    """Primeiras linhas das tabelas geradas na rodada base, para mostrar o formato no relatorio."""
    import html as h
    pasta = os.path.join(RAIZ, "resultados", "base")
    ler = lambda n: open(os.path.join(pasta, n), encoding="utf-8").read().splitlines()
    av, ap, pv, mv = ler("TAB_AV.csv"), ler("TAB_AP.csv"), ler("TAB_PV.txt"), ler("TAB_MV.csv")
    escala = next(l for l in ap[1:] if "|" in l)
    corta = lambda l, n: ";".join(l.split(";")[:n]) + ";..."
    txt = ("TAB_AV.csv  (um voo por linha)\n" + "\n".join(av[:4]) + "\n...\n\n"
           "TAB_AP.csv  (um cartao por passageiro; o ultimo tem escala)\n" + "\n".join(ap[:2]) + "\n"
           + escala + "\n...\n\n"
           "TAB_PV.txt  (plano diario por aeronave)\n" + "\n".join(pv[:3]) + "\n  ...\n\n"
           "TAB_MV.csv  (trecho x horario de partida; celula = voos naquele horario)\n"
           + corta(mv[0], 8) + "\n" + corta(mv[1], 8) + "\n...")
    return '<pre class="codigo">' + h.escape(txt) + "</pre>"


corpo = corpo.replace("{{TRECHOS}}", trechos())

# figuras e tabelas numeradas na ordem de primeira aparicao
for tipo in ("FIG", "TAB"):
    num = {}
    for m in re.finditer(r"\{\{%s:([a-z0-9_]+)\}\}" % tipo, corpo):
        num.setdefault(m.group(1), len(num) + 1)
    corpo = re.sub(r"\{\{%s:([a-z0-9_]+)\}\}" % tipo, lambda m: str(num[m.group(1)]), corpo)

faltam = []


def troca(m):
    k = m.group(1)
    if k not in D:
        faltam.append(k)
        return f"[[{k}]]"
    return D[k]


corpo = re.sub(r"\{\{(?:fmt2?:)?([A-Za-z0-9_.]+)\}\}", troca, corpo)
if faltam:
    raise SystemExit("numeros sem valor: " + ", ".join(sorted(set(faltam))))

html = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>PSI3472 – Projeto: planejamento da malha aérea com algoritmo genético</title>
<link rel="stylesheet" href="estilo.css"></head>
<body>
{corpo}
</body></html>"""
saida = os.path.join(AQUI, "PSI3472-Projeto-Voos-Relatorio.html")
open(saida, "w", encoding="utf-8").write(html)
print("OK", saida)

# ---------- slides: mesma troca de numeros, sem numeracao ABNT ----------
fonte_sl = os.path.join(AQUI, "slides_fonte.html")
if os.path.exists(fonte_sl):
    sl = open(fonte_sl, encoding="utf-8").read()
    sll = os.path.join(AQUI, "slide_longos.html")
    sl = sl.replace("{{SLIDE_LONGOS}}", open(sll, encoding="utf-8").read() if os.path.exists(sll) else "")
    # reaproveita os desenhos SVG do relatorio (ciclo, cromossomo, cruzamento) sem copiar o codigo
    rel = open(os.path.join(AQUI, "fonte.html"), encoding="utf-8").read()
    sl = re.sub(r"\{\{SVG:([a-z]+)\}\}",
                lambda m: re.search(r'<figure id="%s">.*?(<svg.*?</svg>)' % m.group(1), rel, re.S).group(1), sl)
    # tres temas visuais sobre o mesmo conteudo: CSS base + CSS do tema, e a capa de cada um
    tm = os.path.join(AQUI, "temas")
    base_css = open(os.path.join(tm, "base.css"), encoding="utf-8").read()
    for tema in ("1-aviacao", "2-usp", "3-editorial"):
        nome = tema.split("-")[1]
        css = base_css + open(os.path.join(tm, nome + ".css"), encoding="utf-8").read()
        capa = open(os.path.join(tm, nome + "_capa.html"), encoding="utf-8").read()
        st = sl.replace("{{CSS}}", css).replace("{{CAPA}}", capa)
        faltam = []
        st = re.sub(r"\{\{(?:fmt2?:)?([A-Za-z0-9_.]+)\}\}", troca, st)
        if faltam:
            raise SystemExit("slides: numeros sem valor: " + ", ".join(sorted(set(faltam))))
        saida = os.path.join(AQUI, f"PSI3472-Projeto-Voos-Slides-{tema}.html")
        open(saida, "w", encoding="utf-8").write(st)
        print("OK", saida)
