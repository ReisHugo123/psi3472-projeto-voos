"""HTML -> PDF por Chrome headless via DevTools Protocol.

A flag --print-to-pdf-no-header nao funciona em Chrome recente, por isso o CDP:
Page.printToPDF com displayHeaderFooter=False e preferCSSPageSize=True respeita
o @page do CSS e nao carimba cabecalho nem rodape do navegador.

Uso:  python topdf.py <arquivo.html> <saida.pdf>
"""
import subprocess, time, json, base64, urllib.request, os, sys
import websocket

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9377

SLIDES = "--slides" in sys.argv
sys.argv = [a for a in sys.argv if a != "--slides"]
if len(sys.argv) != 3:
    print("uso: python topdf.py <arquivo.html> <saida.pdf> [--slides]")
    sys.exit(2)

src = os.path.abspath(sys.argv[1])
out = os.path.abspath(sys.argv[2])
url = "file:///" + src.replace("\\", "/")

profile = os.path.expandvars(r"%TEMP%\cdp_psi3472_proj")
proc = subprocess.Popen([
    CHROME, "--headless=old", "--disable-gpu", "--no-first-run",
    "--no-default-browser-check", "--disable-extensions",
    f"--remote-debugging-port={PORT}", "--remote-allow-origins=*",
    "--user-data-dir=" + profile, url,
])

ws_url = None
for _ in range(60):
    try:
        data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
        for t in data:
            if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                ws_url = t["webSocketDebuggerUrl"]
                break
        if ws_url:
            break
    except Exception:
        pass
    time.sleep(0.25)

if not ws_url:
    print("ERRO: nao conectou ao Chrome")
    proc.terminate()
    sys.exit(1)

ws = websocket.create_connection(ws_url, max_size=None)
mid = 0


def cmd(method, params=None):
    global mid
    mid += 1
    myid = mid
    ws.send(json.dumps({"id": myid, "method": method, "params": params or {}}))
    while True:
        msg = json.loads(ws.recv())
        if msg.get("id") == myid:
            return msg


cmd("Page.enable")
time.sleep(2.0)  # garante render e layout de fonte
r = cmd("Page.printToPDF", {
    "displayHeaderFooter": False,
    "printBackground": True,
    "preferCSSPageSize": True,
})
res = r.get("result", {})
if "data" not in res:
    print("ERRO printToPDF:", json.dumps(r)[:400])
    ws.close(); proc.terminate(); sys.exit(1)

bruto = base64.b64decode(res["data"])
ws.close()
proc.terminate()

# Paginacao da NBR 14724: a capa nao conta, as pre-textuais contam mas nao mostram numero, e o numero
# aparece da primeira pagina de texto em diante, no canto superior direito, a 2 cm da borda de cima e com
# o ultimo algarismo a 2 cm da borda direita. O Chrome so sabe numerar a partir de 1 na primeira folha,
# entao o numero e carimbado aqui.
if SLIDES:  # slides nao levam a paginacao da ABNT
    open(out, "wb").write(bruto)
    print("OK", os.path.getsize(out), "bytes ->", out)
    sys.exit(0)

import pymupdf
doc = pymupdf.open(stream=bruto, filetype="pdf")
mm = 72 / 25.4
inicio = next((i for i, p in enumerate(doc) if "1 INTRODUÇÃO" in p.get_text()), None)
if inicio is None:
    print("ERRO: nao achei a primeira pagina de texto (1 INTRODUÇÃO)")
    sys.exit(1)
for i in range(inicio, doc.page_count):
    p = doc[i]
    txt = str(i)                     # capa = pagina 0 nao conta, folha de rosto = 1
    larg = pymupdf.get_text_length(txt, fontname="tiro", fontsize=10)
    p.insert_text((p.rect.width - 20 * mm - larg, 20 * mm + 3), txt, fontname="tiro", fontsize=10)
doc.save(out, garbage=3, deflate=True)
print("OK", os.path.getsize(out), "bytes ->", out, "| numeracao a partir da pagina", inicio + 1)
