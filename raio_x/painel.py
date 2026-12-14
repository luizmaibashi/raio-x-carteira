"""Funções da tela (sem Streamlit), testáveis: cenários de t, tabelas e sensibilidade.

Nenhum número aqui é oficial além de t(2027) (P13): de 2028 em diante t é cenário
informado pelo usuário, e a tela diz isso.
"""
from __future__ import annotations

import datetime as dt
import json
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from pathlib import Path

from raio_x.modelo import Cliente, ResultadoCarteira, aliquota_t, avaliar_carteira

# P01: IBS em 10/20/30/40% em 2029–2032 e integral em 2033; 2027–28 com IBS de teste (P13).
FRACAO_IBS = {2027: Decimal(0), 2028: Decimal(0), 2029: Decimal("0.1"), 2030: Decimal("0.2"),
              2031: Decimal("0.3"), 2032: Decimal("0.4"), 2033: Decimal(1)}
ANOS = tuple(FRACAO_IBS)
# P03: último dia para cancelar a opção por fora do 1º semestre de 2027.
PRAZO_CANCELAMENTO = dt.date(2026, 12, 20)
BRASILIA = dt.timezone(dt.timedelta(hours=-3))   # sem horário de verão desde 2019


def hoje_brasilia() -> dt.date:
    """O servidor da demo usa UTC: às 21h de Brasília já seria "amanhã" e o prazo pareceria vencido."""
    return dt.datetime.now(BRASILIA).date()


def proxima_janela(hoje: dt.date) -> str:
    """P03: o que dizer sobre a opção do 2º semestre de 2027, conforme a data."""
    if hoje <= dt.date(2027, 3, 31):
        return ("a próxima opção por recolher por fora é em março de 2027, vale para o 2º semestre de 2027 e pode "
                "ser cancelada de 1º a 31 de maio de 2027")
    if hoje <= dt.date(2027, 5, 31):
        return ("a opção do 2º semestre de 2027 encerrou em março de 2027 e pode ser cancelada de 1º a 31 de maio "
                "de 2027")
    return "as opções e os cancelamentos de 2027 já encerraram; confirme o próximo calendário com o seu contador"


# Por fora (H) menos Simples puro (S), do ponto de vista do prestador.
DIFERENCA = "Diferença para você"


def t_por_ano(t_2033, reducao_30: bool) -> dict[int, Decimal]:
    """2027 oficial (P13). Demais anos: cenário t(ano) = t2027 + fração do IBS × (t2033 − t2027).

    Supõe CBS constante na referência de 2027 e o IBS crescendo pela fração da transição (P01).
    """
    base = aliquota_t(2027)
    t33 = Decimal(str(t_2033))
    cen = {ano: base + f * (t33 - base) for ano, f in FRACAO_IBS.items()}
    return {ano: (aliquota_t(2027, reducao_30) if ano == 2027 else aliquota_t(ano, reducao_30, cen[ano]))
            for ano in ANOS}


def tabela_clientes(res: ResultadoCarteira, cred: dict[str, bool]) -> list[dict]:
    linhas = []
    for nome, x in res.clientes.items():
        linhas.append({
            "Cliente": nome,
            "Aproveita crédito": "sim" if cred[nome] else "não",
            "Preço hoje": float(x.preco_s),
            "Preço por fora (sem o imposto)": float(x.preco_h),
            "Fica com você no Simples puro": float(x.prestador_s),
            "Fica com você por fora": float(x.prestador_h),
            DIFERENCA: float(x.ganho_prestador),
            "Custo do cliente muda": float(x.variacao_custo_cliente),
        })
    return sorted(linhas, key=lambda l: l[DIFERENCA])


def sensibilidade_r(clientes: list[Cliente], folha12, ano: int, t, k=0, passos: int = 10) -> list[dict]:
    out = []
    for i in range(passos + 1):
        r = Decimal(i) / passos
        res = avaliar_carteira(clientes, folha12, ano, t, r, k)
        out.append({"r": float(r), DIFERENCA: float(res.prestador_h - res.prestador_s)})
    return out


def brl(v) -> str:
    """Formato brasileiro; negativo começa com "-" (o Streamlit usa isso para a cor do delta)."""
    x = float(v)
    s = f"{abs(x):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-R$ {s}" if x < 0 and s != "0,00" else f"R$ {s}"


def pct(v, casas: int = 2) -> str:
    return f"{float(v) * 100:.{casas}f}%".replace(".", ",")


def pct_minimo(v, casas: int = 0) -> str:
    """Percentual de "pelo menos X": arredonda para cima, senão quem usa exatamente X ainda perde."""
    exato = (Decimal(v) * 100).quantize(Decimal("1e-9"), ROUND_HALF_UP)   # tira o ruído da última casa da divisão
    return f"{exato.quantize(Decimal(1).scaleb(-casas), ROUND_CEILING)}%".replace(".", ",")


def pct_par(minimo, atual) -> tuple[str, str]:
    """Mínimo exigido e valor atual lado a lado, com casas suficientes para a comparação exibida ser a verdadeira."""
    minimo, atual = Decimal(minimo), Decimal(atual)
    for casas in range(1, 7):
        textos = pct_minimo(minimo, casas), pct(atual, casas)
        m, a = (Decimal(x.rstrip("%").replace(",", ".")) for x in textos)
        if (a >= m) == (atual >= minimo):
            break
    return textos


def ler_conferencia(caminho: Path) -> dict | None:
    """Conferência gravada por scripts/gravar_conferencia.py (respostas do motor da Receita, com data)."""
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def caso_conferido(doc: dict | None, das) -> dict | None:
    """Caso gravado com os mesmos pCBSSN/pIBSSN deste DAS (4 casas, como o motor lê).

    O valor do motor só depende dos percentuais e da base, então percentuais iguais = mesma conferência.
    """
    if not doc:
        return None
    q = Decimal("0.0001")
    alvo = (das.p_cbs_sn.quantize(q, ROUND_HALF_UP), das.p_ibs_sn.quantize(q, ROUND_HALF_UP))
    return next((c for c in doc["casos"] if (Decimal(c["p_cbs_sn"]), Decimal(c["p_ibs_sn"])) == alvo), None)


def _celula(texto) -> str:
    """Escapa `|` e quebra de linha para o nome não partir a tabela Markdown do dossiê."""
    return " ".join(str(texto).split()).replace("|", "\\|")


def gerar_dossie_contador(clientes: list[Cliente], folha12, ano: int, t, r, k=0,
                          reducao_30: bool = False, achadas: list = (),
                          perfil: str | None = None, hoje: dt.date | None = None) -> str:
    """Gera dossiê determinístico em Markdown para enviar ao contador (zero número de LLM)."""
    from raio_x.das import calcular
    from raio_x.modelo import poder_de_preco_indiferenca

    rbt12 = sum((c.valor for c in clientes), Decimal(0))
    das = calcular(rbt12, folha12, ano)
    res = avaliar_carteira(clientes, folha12, ano, t, r, k)
    r_virada = poder_de_preco_indiferenca(clientes, folha12, ano, t, k)
    ganho = res.prestador_h - res.prestador_s
    s = res.indiferenca_peso_com_credito
    cred = {c.nome: c.cred for c in clientes}
    oficial = "referência oficial, Resolução do Senado 61/2026 (P13)" if ano == 2027 else "cenário simulado de transição (P01)"

    if ganho > 0:
        veredito = f"**Recolher IBS/CBS por fora** rende **{brl(ganho)} a mais por ano** que o Simples puro."
    elif ganho < 0:
        veredito = f"**Permanecer no Simples puro** preserva **{brl(-ganho)} por ano** em relação a recolher por fora."
    else:
        veredito = "**Empate** entre Simples puro e IBS/CBS por fora neste cenário."

    g0 = avaliar_carteira(clientes, folha12, ano, t, 0, k)   # mesma regra do "já compensa" da tela
    virada_txt = ("já compensa mantendo 0%" if g0.prestador_h >= g0.prestador_s
                  else (pct_minimo(r_virada) if r_virada is not None else "não compensa nem mantendo 100%"))
    titulo_perfil = f" ({perfil})" if perfil else ""
    com_credito = 1 - res.peso_sem_credito
    s_txt, credito_txt = pct_par(s, com_credito) if s is not None else (None, pct(com_credito, 1))
    hoje = hoje or hoje_brasilia()
    linhas = [
        f"# Raio-X da Carteira{titulo_perfil}: {ano}",
        "",
        "> Simulação educativa determinística para revisão com o contador. Não substitui apuração contábil nem análise contratual.",
        "",
        "## 1. Resumo da decisão",
        f"- **Veredito ({ano}, mantendo {pct(r, 0)} do preço):** {veredito}",
        f"- **Líquido anual no Simples puro (S):** {brl(res.prestador_s)}",
        f"- **Líquido anual com IBS/CBS por fora (H):** {brl(res.prestador_h)} (diferença: {brl(ganho)})",
        f"- **Receita de clientes com crédito:** {credito_txt}"
        + (f" (mínimo para empatar neste cenário: {s_txt})" if s is not None else ""),
        f"- **Preço mínimo a manter para a troca empatar (r*):** {virada_txt}",
    ]
    if ano == 2027:
        if hoje <= PRAZO_CANCELAMENTO:
            linhas.append("- **Prazo regulatório (P03):** quem optou antecipadamente por recolher IBS/CBS por fora no "
                          f"1º semestre de 2027 pode cancelar até **20/12/2026**; {proxima_janela(hoje)}.")
        else:
            linhas.append("- **Prazo regulatório (P03):** o cancelamento da opção do 1º semestre de 2027 encerrou em "
                          f"20/12/2026; {proxima_janela(hoje)}.")

    teto_txt = "; teto do ISS aplicado (P16)" if das.teto_iss_aplicado else ""
    red_txt = " com redução de 30% para profissão regulamentada (P06/P11)" if reducao_30 else ""
    linhas += [
        "",
        "## 2. Parâmetros e memória do DAS",
        f"- **Receita bruta 12 meses (RBT12):** {brl(rbt12)}",
        f"- **Folha + pró-labore + encargos (12 meses):** {brl(folha12)} · **Fator R:** {pct(das.fator_r, 1)} "
        f"-> **Anexo {das.anexo}**, {das.faixa}ª faixa (P23)",
        f"- **Alíquota efetiva do DAS (a):** {pct(res.a)} · **IBS/CBS dentro do DAS (c):** {pct(res.c, 3)}{teto_txt}",
        f"- **IBS/CBS por fora (t em {ano}):** {pct(t)}{red_txt} ({oficial})",
        f"- **Créditos próprios informados (K, 12 meses):** {brl(k)}",
        "",
        "## 3. Carteira cliente a cliente",
        "| Cliente | Aproveita crédito | Preço hoje (12m) | Preço-base por fora | Diferença p/ prestador | Custo do cliente muda |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for c in tabela_clientes(res, cred):
        linhas.append(
            f"| {_celula(c['Cliente'])} | {c['Aproveita crédito']} | {brl(c['Preço hoje'])} | "
            f"{brl(c['Preço por fora (sem o imposto)'])} | {brl(c[DIFERENCA])} | {brl(c['Custo do cliente muda'])} |"
        )

    if achadas:
        linhas += ["", "## 4. Pontos de atenção para validar"]
        for x in achadas:
            linhas.append(f"- **{x.titulo} ({x.premissa}):** {x.texto}")

    prems = ", ".join(dict.fromkeys([*das.premissas, "P01", "P04", "P05", "P13", "P17"]))
    linhas += [
        "",
        "## 5. Governança do cálculo",
        f"- Premissas legais aplicadas: {prems}.",
        "- Todos os valores acima vêm de código determinístico, com tabelas geradas do texto oficial da lei. O motor aberto da Receita Federal confere a multiplicação do valor da nota pelos percentuais de CBS e IBS, não os percentuais.",
        "",
    ]
    return "\n".join(linhas)
