"""Consulta opcional de regime tributário por CNPJ (BrasilAPI) em memória.

Ao ler XMLs de NFS-e, a nota traz o CNPJ do tomador PJ, mas não o seu regime tributário.
Quando o usuário autoriza na tela, este módulo consulta dados cadastrais públicos da
Receita Federal espelhados pela BrasilAPI (`GET /api/cnpj/v1/{cnpj}`) para sugerir a
coluna `tomador`, reduzindo o preenchimento manual sem abrir mão das travas do projeto:

- `opcao_pelo_simples is True` -> sugere `"simples"` (P04), avisando na tela para trocar
  para `"simples_h"` se o cliente recolher IBS/CBS por fora (P02, P17; a base pública do
  CNPJ não separa os dois).
- `opcao_pelo_simples is False` e natureza jurídica empresarial privada (`2xx`) ->
  sugere `"regular"` (P05: Lucro Real e Presumido estão ambos no regime regular de IBS/CBS).
- Administração pública (`1xx`), entidades sem fins lucrativos (`3xx`), campo ausente,
  CNPJ sintético/inválido ou falha de rede -> devolve `None` (célula continua vazia para
  preenchimento manual; o protótipo não chuta `isento` × `regular`, regra 4).

Privacidade (regra 5): o CNPJ nunca é gravado em disco, CSV, estado de sessão nem dentro
do objeto retornado por esta função.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

URL_PADRAO = "https://brasilapi.com.br/api/cnpj/v1"
LIMITE_CONSULTAS = 15   # 15 x 2,5 s = no máximo ~40 s de espera na tela
_PESOS_1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_PESOS_2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


@dataclass(frozen=True)
class SugestaoRegime:
    regime: str | None   # "simples", "regular" ou None (usuário preenche)
    motivo: str          # explicação curta sem conter o número do CNPJ


def cnpj_valido(bruto: str) -> str | None:
    """Devolve os 14 dígitos se o CNPJ tiver formato e dígitos verificadores válidos; senão None."""
    s = re.sub(r"\D", "", bruto or "")
    if len(s) != 14 or len(set(s)) == 1:
        return None
    digs = [int(c) for c in s]
    for pesos, alvo in ((_PESOS_1, digs[12]), (_PESOS_2, digs[13])):
        resto = sum(d * p for d, p in zip(digs, pesos)) % 11
        dv = 0 if resto < 2 else 11 - resto
        if dv != alvo:
            return None
    return s


def classificar_cadastro(dados: dict) -> SugestaoRegime:
    """Regra determinística sobre o JSON público do CNPJ (P02, P04, P05, P17)."""
    simples = dados.get("opcao_pelo_simples")
    if simples is True:
        return SugestaoRegime("simples", "optante pelo Simples Nacional (P04; confirme se recolhe por fora -> simples_h, P02)")
    if simples is not True and simples is not False:
        return SugestaoRegime(None, "opção pelo Simples não informada na base pública")

    nat_bruta = dados.get("codigo_natureza_juridica")
    nat = re.sub(r"\D", "", str(nat_bruta)) if nat_bruta is not None else ""
    if nat.startswith("2"):
        return SugestaoRegime("regular", "sociedade empresária fora do Simples -> regime regular de IBS/CBS (P05)")
    if nat.startswith(("1", "3")):
        return SugestaoRegime(None, "administração pública ou entidade sem fins lucrativos: confirme se é isento ou regular")
    return SugestaoRegime(None, "natureza jurídica ausente ou atípica: preencha o regime manualmente")


def consultar_cnpj(cnpj: str, base_url: str = URL_PADRAO, timeout: float = 2.5) -> SugestaoRegime:
    """Consulta um CNPJ em memória. Qualquer erro de validação ou rede devolve `regime=None`."""
    limpo = cnpj_valido(cnpj)
    if not limpo:
        return SugestaoRegime(None, "CNPJ sintético ou com dígito verificador inválido")
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/{limpo}",
        headers={"Accept": "application/json", "User-Agent": "raio-x-carteira/0.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            dados = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return SugestaoRegime(None, f"não encontrado na base pública (HTTP {e.code})")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return SugestaoRegime(None, "consulta pública indisponível no momento")
    if not isinstance(dados, dict):
        return SugestaoRegime(None, "resposta inválida da consulta pública")
    return classificar_cadastro(dados)


class ConsultaLimitada:
    """Envolve `consultar` e para de consultar depois de `limite` CNPJs; os demais ficam para preenchimento manual."""

    def __init__(self, consultar=None, limite: int = LIMITE_CONSULTAS):
        self._consultar = consultar or consultar_cnpj
        self.limite = limite
        self.feitas = 0
        self.puladas = 0

    def __call__(self, cnpj: str) -> SugestaoRegime:
        if self.feitas >= self.limite:
            self.puladas += 1
            return SugestaoRegime(None, "limite de consultas atingido")
        self.feitas += 1
        return self._consultar(cnpj)
