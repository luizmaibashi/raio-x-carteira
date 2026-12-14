"""Vigia as normas que sustentam as premissas do projeto e avisa quando algo novo aparece.

Compara o que as fontes oficiais listam hoje com o que já foi visto (arquivo de estado) e escreve um relatório em
Markdown. Não altera cálculo nem premissa: quem decide é uma pessoa (regras 1 e 2 do AGENTS.md). Sem LLM.

Dois níveis:
- revisar: pode mudar número ou regra do app (CGSN, Senado, LC 214, LC 123, regulamento do IBS). Avisa no dia.
- ciencia: cita a reforma, mas raramente toca o app (documento fiscal, cadastro, motor da Receita). Fica guardado
  e sai junto do próximo aviso, ou na segunda-feira.

Fonte que falha não passa por "nada mudou": a partir da 2ª falha seguida ela entra no aviso.

Uso:
  python scripts/vigiar_normas.py [--estado dados/vigia_normas.json] [--relatorio relatorio.md]
  python scripts/vigiar_normas.py --simular-desde 2026-11-18   # finge que nada depois da data foi visto; não grava
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path
from typing import Callable, NamedTuple

RAIZ = Path(__file__).resolve().parent.parent
ESTADO = RAIZ / "dados" / "vigia_normas.json"
FALHAS_PARA_AVISAR = 2
LIMITE_ISSUE = 60_000   # o GitHub recusa issue acima de 65.536 caracteres, e sem issue o estado não é gravado
SENADO = "https://legis.senado.leg.br/dadosabertos/legislacao"
NORMAS = "https://normas.receita.fazenda.gov.br/api/indexacao/ato/pesquisar"
TEMA = re.compile(r"\bCBS\b|\bIBS\b|Bens e Serviços|Simples Nacional|Lei Complementar nº (?:214|123)\b", re.I)

# Texto da norma -> premissas que ela pode tocar (docs/PREMISSAS.md). É pista para quem revisa, não conclusão.
PISTAS = [
    (r"alíquotas? de referência|fixa a alíquota", "P13"),
    (r"prazos?.*opç|opç.*(?:prazo|regime regular)|cancelamento", "P02, P03"),
    (r"CGSN nº (?:140|190)\b|Anexo (?:20|22|XX|XXII)\b", "P14, P15, P16, P17, P18, P22, P23"),
    (r"CGSN nº 186\b", "P02, P03"),
    (r"NFS-e|Nota Fiscal de Serviço", "P19, P22"),
    (r"split|liquidação financeira", "P07"),
    (r"não cumulatividade|crédito", "P04, P05"),
    (r"regulamenta o Imposto sobre Bens|Regulamento do IBS", "P04, P05, P07, P08, P21"),
]
# Artigo da LC 214 -> premissas que o citam.
ARTIGOS_214 = {"10": "P08, P21", "14": "P13", "18": "P13", "31": "P07", "32": "P07", "33": "P07", "34": "P07",
               "35": "P07", "41": "P02, P03", "47": "P04", "127": "P06, P11", "349": "P13"}
ANEXOS_214 = {"20": "P14, P16, P18", "22": "P18"}


class Item(NamedTuple):
    id: str
    data: str          # ISO, para ordenar e para --simular-desde
    texto: str
    url: str
    nivel: str         # "revisar" ou "ciencia"
    premissas: str = ""


class ErroFonte(RuntimeError):
    pass


# ---------------------------------------------------------------- leitura
def baixar(url: str, corpo: dict | None = None) -> bytes:
    req = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo else None, headers={
        "User-Agent": "Mozilla/5.0 (vigia-normas)", "Accept": "application/json, text/html",
        "Content-Type": "application/json"})
    if url.startswith("https://api.github.com/") and os.environ.get("GH_TOKEN"):
        # Sem identificação o limite é de 60 consultas por hora por IP, dividido com os outros usuários do Actions.
        req.add_unredirected_header("Authorization", f"Bearer {os.environ['GH_TOKEN']}")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def _lista(x) -> list:
    """A API do Senado devolve objeto no lugar de lista quando só há um elemento, e nulo quando não há."""
    return x if isinstance(x, list) else ([] if x is None else [x])


def _iso(data_br: str) -> str:
    return dt.datetime.strptime(data_br.strip(), "%d/%m/%Y").date().isoformat()


def _limpo(texto: str | None) -> str:
    # NFC: parte da página do CGIBS vem com o acento separado da letra, e o padrão não a reconheceria.
    texto = unicodedata.normalize("NFC", html.unescape(re.sub(r"<[^>]+>", " ", texto or "")))
    return re.sub(r"\s+", " ", texto).strip()


def pistas(texto: str) -> str:
    achadas = [p for padrao, ps in PISTAS if re.search(padrao, texto, re.I) for p in ps.split(", ")]
    return ", ".join(sorted(set(achadas)))


def ler_normas(bruto: bytes, nivel: str) -> list[Item]:
    """Portal Normas da Receita (atos da RFB, do CGSN, do MF e conjuntos com o CGIBS)."""
    itens = []
    for a in json.loads(bruto)["atos"]:
        orgaos = "/".join(o["siglaOrgao"] for o in a["orgaos"])
        ementa = _limpo(a["ementa"])
        # Ato do CGSN é sempre "revisar": se a consulta própria dele falhar, a busca por CBS não pode rebaixá-lo.
        itens.append(Item(f"ato-{a['idAto']}", _iso(a["dataPublicacao"]),
                          f"{a['tipoAto']['nomeTipoAto']} {orgaos} nº {a['numeroAto']}/{a['anoAto']}: {ementa}",
                          f"https://normasinternet2.receita.fazenda.gov.br/#/consulta/externa/{a['idAto']}",
                          "revisar" if "CGSN" in orgaos else nivel, pistas(ementa)))
    return itens


def ler_lista_senado(bruto: bytes) -> list[Item]:
    """Normas federais do ano; só as que falam da reforma ou do Simples."""
    documentos = json.loads(bruto)["ListaDocumento"]["documentos"]
    docs = [] if documentos == "" else _lista(documentos["documento"])   # ano sem norma: a API devolve texto vazio
    return [Item(f"norma-{d['id']}", _iso(d["dataassinatura"]), f"{d['normaNome']}: {_limpo(d['ementa'])}",
                 f"https://legis.senado.leg.br/norma/{d['id']}", "revisar", pistas(d["ementa"]))
            for d in docs if TEMA.search(d.get("ementa") or "")]


def ler_alteracoes(bruto: bytes, lei: str) -> list[Item]:
    """Dispositivos da lei alterados por norma posterior. Pega a mudança mesmo quando a ementa não a menciona."""
    doc = _lista(json.loads(bruto)["DetalheDocumento"]["documentos"]["documento"])[0]
    url = f"https://legis.senado.leg.br/norma/{doc['id']}"
    itens = {}
    for disp in _lista((doc.get("disps") or {}).get("disp")):
        nome = re.sub(r"\s*\[.*\]$", "", disp["nomeDispositivo"]).strip()
        for ref in _lista((disp.get("refs") or {}).get("ref")):
            norma = ref.get("dispositivo") or ""
            m = re.search(r"de (\d\d/\d\d/\d{4})", norma)
            if not m:
                continue
            prem = pistas(nome)
            if lei == "LC 214":
                n = re.match(r"(Art\.|Anexo) (\d+)", nome)
                if n:
                    prem = (ARTIGOS_214 if n.group(1) == "Art." else ANEXOS_214).get(n.group(2), prem)
            chave = f"{lei}|{nome}|{norma}"
            itens[chave] = Item(chave, _iso(m.group(1)), f"{lei}, {nome}: {ref.get('comentario')} por {norma}",
                                url, "revisar", prem)
    return list(itens.values())


RE_CGIBS = re.compile(r"(RESOLUÇÃO CGIBS Nº (\d+), DE \d+º? DE \w+ DE (\d{4}))(.*?)"
                      r"Publicad[oa] e disponibilizad[oa] no site do CGIBS em (\d\d/\d\d/\d{4})", re.I)


def ler_cgibs(bruto: bytes) -> list[Item]:
    """Resoluções do Comitê Gestor do IBS (página HTML, sem API)."""
    t = _limpo(re.sub(r"(?is)<(script|style).*?</\1>", " ", bruto.decode("utf-8", errors="replace")))
    itens = {}
    for m in RE_CGIBS.finditer(t):
        ident = f"cgibs-{m.group(2)}/{m.group(3)}"
        # O título se repete antes da ementa; só conta a repetição do mesmo número (a ementa cita outras).
        ementa = re.split(rf"RESOLUÇÃO CGIBS N[º ]+{m.group(2)}, DE \d+º? DE \w+ DE \d{{4}}", m.group(4),
                          flags=re.I)[-1].strip(" -")
        regra = re.search(r"Regulament(?:a|o) (?:do IBS|o Imposto)|alíquota|Simples Nacional", ementa, re.I)
        itens.setdefault(ident, Item(ident, _iso(m.group(5)), f"Resolução CGIBS nº {m.group(2)}/{m.group(3)}: {ementa}",
                                     "https://www.cgibs.gov.br/resolucoes", "revisar" if regra else "ciencia",
                                     pistas(ementa)))
    publicadas, lidas = len(re.findall(r"Publicad[oa] e disponibilizad[oa]", t, re.I)), len(RE_CGIBS.findall(t))
    if publicadas != lidas:
        raise ErroFonte(f"página lista {publicadas} publicações e só {lidas} foram reconhecidas")
    return list(itens.values())


def ler_versoes(bruto: bytes) -> list[Item]:
    """Versões das calculadoras da Receita: versão nova pede regravar a conferência."""
    return [Item(f"motor-{r['html_url']}", r["published_at"][:10],
                 f"Calculadora da Receita, versão {r['tag_name']} ({r['html_url'].split('/')[4]}): regravar a "
                 "conferência com scripts/gravar_conferencia.py", r["html_url"], "ciencia")
            for r in json.loads(bruto)]


def _consulta_normas(**filtros) -> dict:
    return {"tipoData": "dataPublicacao", "tiposAtosSelecionados": "", "orgaosSelecionados": "", "numeroAto": "",
            "dataInicio": "", "dataFim": "", "publicado": True, "internet": True, "apenasAtosVigentes": False,
            "apenasAtosInternos": False, "termo": "", "refino": {}, "paginacaoPaginaAtual": 1,
            "paginacaoQuantidadePorPagina": 100, "tipoPesquisa": "formulario", "anoAto": "",
            "ordenacaoColuna": "publicacao", "ordenacaoDirecao": "desc", "skipAggregations": True, **filtros}


class Fonte(NamedTuple):
    nome: str
    ler: Callable[[], list[Item]]
    minimo: int        # menos itens que isto = a página mudou de formato, não "nada novo"


def fontes(ano: int) -> dict[str, Fonte]:
    def senado(tipo: str) -> list[Item]:
        # O ano anterior garante o mínimo enquanto o ano novo não tem norma.
        return [i for a in (ano - 1, ano) for i in ler_lista_senado(baixar(f"{SENADO}/lista?tipo={tipo}&ano={a}"))]

    git = "https://api.github.com/repos/ReceitaFederal/calculadora-rtc-{}/releases"
    return {
        "cgsn": Fonte("Comitê Gestor do Simples Nacional (portal Normas)",
                      lambda: ler_normas(baixar(NORMAS, _consulta_normas(orgaosSelecionados="CGSN")), "revisar"), 20),
        "senado_rsf": Fonte("Resoluções do Senado", lambda: senado("RSF"), 1),
        "senado_lcp": Fonte("Leis complementares", lambda: senado("LCP"), 1),
        "lc214": Fonte("Alterações da LC 214/2025", lambda: ler_alteracoes(baixar(f"{SENADO}/LCP/214/2025"), "LC 214"), 100),
        "lc123": Fonte("Alterações da LC 123/2006", lambda: ler_alteracoes(baixar(f"{SENADO}/LCP/123/2006"), "LC 123"), 50),
        "cgibs": Fonte("Comitê Gestor do IBS", lambda: ler_cgibs(baixar("https://www.cgibs.gov.br/resolucoes")), 20),
        "normas_cbs": Fonte("Atos que citam a CBS (portal Normas)",
                            lambda: ler_normas(baixar(NORMAS, _consulta_normas(termo="CBS")), "ciencia"), 30),
        "motor_sn": Fonte("Calculadora do Simples (Receita)", lambda: ler_versoes(baixar(git.format("simples-nacional"))), 1),
        "motor_rg": Fonte("Calculadora do regime regular (Receita)", lambda: ler_versoes(baixar(git.format("regime-regular"))), 1),
    }


# ---------------------------------------------------------------- comparação
def comparar(estado: dict, leituras: dict[str, list[Item] | Exception], minimos: dict[str, int]) -> tuple[dict, list[Item]]:
    """Devolve (estado novo, itens novos). Fonte que falhou mantém o que já tinha visto e soma uma falha."""
    novo, novidades, vistos_agora = {}, [], set()
    ja_vistos = {i for f in estado.get("fontes", {}).values() for i in f["vistos"]}
    for ident, leitura in leituras.items():
        antes = estado.get("fontes", {}).get(ident)
        vistos = set(antes["vistos"]) if antes else set()
        if not isinstance(leitura, Exception) and len(leitura) < minimos[ident]:
            leitura = ErroFonte(f"só {len(leitura)} itens lidos, mínimo esperado {minimos[ident]}: formato mudou?")
        if isinstance(leitura, Exception):
            erro = f"{type(leitura).__name__}: {leitura}"[:200]
            novo[ident] = {"falhas": (antes or {}).get("falhas", 0) + 1, "erro": erro, "vistos": sorted(vistos)}
            continue
        if antes and (antes["vistos"] or not antes["falhas"]):   # fonte lida pela 1ª vez só forma a base
            for item in leitura:
                # O mesmo ato pode vir de duas fontes (CGSN e busca por CBS): avisa uma vez, pela primeira.
                if item.id not in ja_vistos and item.id not in vistos_agora:
                    novidades.append(item)
                    vistos_agora.add(item.id)
        novo[ident] = {"falhas": 0, "erro": None, "vistos": sorted(vistos | {i.id for i in leitura})}
    return {"fontes": novo, "pendentes": estado.get("pendentes", [])}, novidades


def decidir(estado: dict, novidades: list[Item], hoje: dt.date) -> tuple[list[Item], list[Item], list[str]]:
    """O que sai no aviso de hoje: (revisar, ciencia, fontes com falha). Três listas vazias = sem aviso."""
    revisar = [i for i in novidades if i.nivel == "revisar"]
    ciencia = [Item(*p) for p in estado["pendentes"]] + [i for i in novidades if i.nivel == "ciencia"]
    # Avisa ao completar o limite e depois toda segunda, para não repetir o mesmo aviso todo dia.
    segunda = hoje.weekday() == 0
    falhas = [k for k, f in estado["fontes"].items()
              if f["falhas"] == FALHAS_PARA_AVISAR or (segunda and f["falhas"] > FALHAS_PARA_AVISAR)]
    if revisar or falhas or (segunda and ciencia):
        estado["pendentes"] = []
        return revisar, ciencia, falhas
    estado["pendentes"] = [list(i) for i in ciencia]
    return [], [], []


def _md(texto: str) -> str:
    """Texto de terceiro vira texto puro: sem menção (@), link, imagem nem HTML na issue."""
    return re.sub(r"([\\`*_\[\]<>|#!])", r"\\\1", texto).replace("@", "@​")


def agrupar_alteracoes(itens: list[Item]) -> list[Item]:
    """Uma linha por lei alterada e norma que altera: uma lei só pode mexer em centenas de dispositivos."""
    saida, grupos = [], {}
    for i in itens:
        partes = i.id.split("|")
        if len(partes) == 3:
            grupos.setdefault((partes[0], partes[2]), []).append((partes[1], i))
        else:
            saida.append(i)
    for (lei, norma), g in grupos.items():
        if len(g) == 1:
            saida.append(g[0][1])
            continue
        premissas = sorted({p for _, i in g for p in i.premissas.split(", ") if p})
        nomes = "; ".join(nome for nome, _ in g)
        saida.append(g[0][1]._replace(texto=f"{lei}: {len(g)} dispositivos por {norma}: {nomes}",
                                      premissas=", ".join(premissas)))
    return saida


def relatorio(revisar: list[Item], ciencia: list[Item], falhas: list[str], estado: dict, nomes: dict[str, str],
              limite: int | None = None) -> str:
    def linha(i: Item, caixa: str) -> str:
        texto = i.texto if len(i.texto) <= 1500 else i.texto[:1500] + "…"
        prem = f" **Premissas possíveis:** {i.premissas}." if i.premissas else ""
        dia = dt.date.fromisoformat(i.data).strftime("%d/%m/%Y")
        return f"- {caixa}{dia} · {_md(texto)}{prem} [Abrir]({i.url})"

    revisar = agrupar_alteracoes(revisar)
    out = []
    if revisar:
        out += ["## Revisar: pode mudar número ou regra do app", ""]
        out += [linha(i, "[ ] ") for i in sorted(revisar, key=lambda i: i.data, reverse=True)]
        out += ["", "Se afetar o app: linha nova em `docs/PREMISSAS.md` (não apagar a antiga), depois código e testes.", ""]
    if falhas:
        out += ["## Fontes sem leitura", "", "Enquanto falharem, não dá para dizer que nada mudou nelas.", ""]
        out += [f"- {nomes[k]}: {estado['fontes'][k]['falhas']} falhas seguidas. {_md(estado['fontes'][k]['erro'])}"
                for k in falhas] + [""]
    if ciencia:
        out += ["## Para ciência", ""]
        out += [linha(i, "") for i in sorted(ciencia, key=lambda i: i.data, reverse=True)] + [""]
    texto = "\n".join(out)
    if limite is None or len(texto) <= limite:
        return texto
    cabe = texto[:limite].rsplit("\n", 1)[0]
    fora = texto[len(cabe):].count("\n- ")
    return (f"**Aviso cortado pelo tamanho: {fora} itens ficaram de fora.** A lista completa está no registro desta "
            f"execução, na aba Actions.\n\n{cabe}\n")


def esquecer_depois_de(leituras: dict, data: str) -> dict:
    """Estado como se a última visita tivesse sido em `data` (teste de aceite)."""
    return {"fontes": {k: {"falhas": 0, "erro": None, "vistos": [i.id for i in v if i.data <= data]}
                       for k, v in leituras.items() if not isinstance(v, Exception)}, "pendentes": []}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--estado", type=Path, default=ESTADO)
    ap.add_argument("--relatorio", type=Path)
    ap.add_argument("--simular-desde", metavar="AAAA-MM-DD")
    args = ap.parse_args()
    hoje = dt.date.today()
    fs = fontes(hoje.year)
    leituras: dict[str, list[Item] | Exception] = {}
    for ident, f in fs.items():
        try:
            leituras[ident] = f.ler()
            print(f"{f.nome}: {len(leituras[ident])} itens")
        except Exception as e:   # rede, JSON ou formato: tudo conta como falha da fonte, nunca como "nada novo"
            leituras[ident] = e
            print(f"{f.nome}: FALHOU ({type(e).__name__}: {e})")
    if args.simular_desde:
        estado = esquecer_depois_de(leituras, args.simular_desde)
    else:
        estado = json.loads(args.estado.read_text(encoding="utf-8")) if args.estado.exists() else {"fontes": {}, "pendentes": []}
    novo, novidades = comparar(estado, leituras, {k: f.minimo for k, f in fs.items()})
    revisar, ciencia, falhas = decidir(novo, novidades, hoje)
    nomes = {k: f.nome for k, f in fs.items()}
    texto = relatorio(revisar, ciencia, falhas, novo, nomes)
    print(f"\n{len(revisar)} para revisar, {len(ciencia)} para ciência, {len(falhas)} fontes com falha, "
          f"{len(novo['pendentes'])} guardados\n\n{texto}")
    if not args.simular_desde:
        args.estado.write_text(json.dumps(novo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if args.relatorio:
        args.relatorio.write_text(relatorio(revisar, ciencia, falhas, novo, nomes, LIMITE_ISSUE), encoding="utf-8")
    if os.environ.get("GITHUB_OUTPUT"):
        titulo = (f"Normas: {len(revisar)} para revisar" if revisar else
                  "Normas: fonte sem leitura" if falhas else f"Normas: {len(ciencia)} para ciência")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"avisar={'sim' if texto else 'nao'}\ntitulo={titulo} ({hoje:%d/%m/%Y})\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
