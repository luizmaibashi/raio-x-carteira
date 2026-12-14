"""Vigia de normas, sem rede: leitura de cada formato, comparação com o estado e regra de aviso."""
import datetime as dt
import json
import unicodedata

import pytest

from scripts import vigiar_normas
from scripts.vigiar_normas import (ESTADO, FALHAS_PARA_AVISAR, LIMITE_ISSUE, ErroFonte, Item, comparar, decidir, esquecer_depois_de,
                                   fontes, ler_alteracoes, ler_cgibs, ler_lista_senado, ler_normas, pistas, relatorio)

TERCA, SEGUNDA = dt.date(2026, 12, 15), dt.date(2026, 12, 14)


def _item(id_, data="2026-12-10", nivel="revisar", texto="Norma"):
    return Item(id_, data, texto, "https://exemplo.gov.br", nivel)


def _estado(**vistos):
    return {"fontes": {k: {"falhas": 0, "erro": None, "vistos": v} for k, v in vistos.items()}, "pendentes": []}


# ---------------------------------------------------------------- leitura
def test_le_ato_do_portal_normas():
    bruto = json.dumps({"atos": [{
        "idAto": 1, "numeroAto": "196", "anoAto": "2026", "dataPublicacao": "24/11/2026",
        "tipoAto": {"nomeTipoAto": "Resolução"}, "orgaos": [{"siglaOrgao": "CGSN"}],
        "ementa": "<b>Altera</b> a Resolução CGSN nº 140, de 2018"}]}).encode()
    (i,) = ler_normas(bruto, "revisar")
    assert i.data == "2026-11-24" and "CGSN nº 196/2026: Altera a Resolução" in i.texto and "P14" in i.premissas


def test_lista_do_senado_filtra_pelo_tema_e_aceita_item_unico():
    cbs = {"id": "9", "normaNome": "Resolução nº 61", "dataassinatura": "10/12/2026",
           "ementa": "Fixa a alíquota de referência da Contribuição Social sobre Bens e Serviços (CBS)"}
    outra = {**cbs, "id": "8", "ementa": "Autoriza o Estado a contratar crédito externo"}

    def doc(d):
        return json.dumps({"ListaDocumento": {"documentos": {"documento": d}}}).encode()
    assert [i.id for i in ler_lista_senado(doc([cbs, outra]))] == ["norma-9"]
    assert ler_lista_senado(doc(cbs))[0].premissas == "P13"   # objeto no lugar de lista


def test_alteracao_de_artigo_aponta_a_premissa():
    ref = {"dispositivo": "Lei Complementar nº 227 de 13/01/2026", "comentario": "Alteração"}
    disps = [{"nomeDispositivo": "Anexo 20  [Lei Complementar nº 214 de 16/01/2025]", "refs": {"ref": ref}},
             {"nomeDispositivo": "Art. 47, § 8 [Lei Complementar nº 214 de 16/01/2025]", "refs": {"ref": [ref]}},
             {"nomeDispositivo": "Art. 1", "refs": None}]
    doc = {"DetalheDocumento": {"documentos": {"documento": [{"id": "1", "disps": {"disp": disps}}]}}}
    itens = ler_alteracoes(json.dumps(doc).encode(), "LC 214")
    assert [(i.data, i.premissas) for i in itens] == [("2026-01-13", "P14, P16, P18"), ("2026-01-13", "P04")]


def test_cgibs_nao_corta_ementa_que_cita_outra_resolucao():
    t = "RESOLUÇÃO CGIBS Nº 23, DE 02 DE DEZEMBRO DE 2026"
    pagina = (f"<h3>{t}</h3><p>{t} Altera a Resolução CGIBS nº 6, de 30 de abril de 2026, que regulamenta o Imposto "
              "sobre Bens e Serviços (IBS).</p>Publicada e disponibilizada no site do CGIBS em 02/12/2026")
    (i,) = ler_cgibs(pagina.encode())
    assert i.id == "cgibs-23/2026" and i.nivel == "revisar"
    assert "Altera a Resolução CGIBS nº 6" in i.texto


def test_cgibs_le_acento_separado_e_acusa_publicacao_nao_reconhecida():
    bloco = "RESOLUÇÃO CGIBS Nº 20, DE 17 DE NOVEMBRO DE 2026 Dispõe. Publicada e disponibilizada no site do CGIBS em 17/11/2026 "
    assert [i.id for i in ler_cgibs(unicodedata.normalize("NFD", bloco).encode())] == ["cgibs-20/2026"]
    with pytest.raises(ErroFonte, match="2 publicações e só 1"):
        ler_cgibs((bloco + "ATO NOVO Nº 1. Publicada e disponibilizada no site do CGIBS em 18/11/2026").encode())


def test_pistas_sem_padrao_fica_vazia():
    assert pistas("Dispõe sobre a Comissão de Ética") == ""


def test_ano_sem_norma_no_senado_e_lista_vazia_e_nao_falha():
    """Resposta real da API para 2027 em 14/12/2026: "documentos" vem como texto vazio."""
    assert ler_lista_senado(b'{"ListaDocumento": {"documentos": ""}}') == []


def test_erro_na_lista_do_ano_corrente_conta_como_falha_ate_em_janeiro(monkeypatch):
    def baixar(url, corpo=None):
        if "ano=2027" in url:
            raise OSError("HTTP 500")
        return b'{"ListaDocumento": {"documentos": ""}}'
    monkeypatch.setattr(vigiar_normas, "baixar", baixar)
    with pytest.raises(OSError):
        fontes(2027)["senado_rsf"].ler()


def test_ato_do_cgsn_visto_pela_busca_ampla_continua_para_revisar():
    """Se a consulta do CGSN falhar, o mesmo ato vindo da busca por CBS não pode cair para "ciência"."""
    ato = {"idAto": 1, "numeroAto": "199", "anoAto": "2027", "dataPublicacao": "05/01/2027", "ementa": "x",
           "tipoAto": {"nomeTipoAto": "Resolução"}}
    bruto = json.dumps({"atos": [{**ato, "orgaos": [{"siglaOrgao": "CGSN"}]},
                                 {**ato, "idAto": 2, "orgaos": [{"siglaOrgao": "RFB"}]}]}).encode()
    assert [i.nivel for i in ler_normas(bruto, "ciencia")] == ["revisar", "ciencia"]


def test_token_so_vai_para_a_api_do_github(monkeypatch):
    pedidos = []

    class Resposta:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self): return b""
    monkeypatch.setenv("GH_TOKEN", "ficticio")
    monkeypatch.setattr(vigiar_normas.urllib.request, "urlopen", lambda req, timeout: pedidos.append(req) or Resposta())
    vigiar_normas.baixar("https://api.github.com/repos/x")
    vigiar_normas.baixar("https://legis.senado.leg.br/x")
    assert [p.has_header("Authorization") for p in pedidos] == [True, False]


# ---------------------------------------------------------------- comparação
def test_norma_nova_aparece_uma_vez_so():
    leituras = {"a": [_item("velha"), _item("nova")]}
    novo, novidades = comparar(_estado(a=["velha"]), leituras, {"a": 1})
    assert [i.id for i in novidades] == ["nova"]
    assert comparar(novo, leituras, {"a": 1})[1] == []


def test_mesmo_ato_em_duas_fontes_avisa_pela_primeira():
    leituras = {"a": [_item("x")], "b": [_item("x", nivel="ciencia")]}
    _, novidades = comparar(_estado(a=[], b=[]), leituras, {"a": 1, "b": 1})
    assert [(i.id, i.nivel) for i in novidades] == [("x", "revisar")]


def test_primeira_leitura_forma_a_base_sem_avisar():
    novo, novidades = comparar({"fontes": {}, "pendentes": []}, {"a": [_item("x")]}, {"a": 1})
    assert novidades == [] and novo["fontes"]["a"]["vistos"] == ["x"]


@pytest.mark.parametrize("leitura", [OSError("fora do ar"), []])
def test_falha_ou_pagina_vazia_nao_passa_por_nada_mudou(leitura):
    novo, novidades = comparar(_estado(a=["x"]), {"a": leitura}, {"a": 1})
    assert novidades == [] and novo["fontes"]["a"]["falhas"] == 1
    assert novo["fontes"]["a"]["vistos"] == ["x"]   # não esquece o que já viu


# ---------------------------------------------------------------- aviso
@pytest.mark.parametrize("falhas,dia,avisa", [
    (1, TERCA, False), (FALHAS_PARA_AVISAR, TERCA, True), (3, TERCA, False), (9, SEGUNDA, True)])
def test_falha_avisa_na_segunda_vez_e_depois_so_as_segundas_feiras(falhas, dia, avisa):
    e = _estado(a=[])
    e["fontes"]["a"]["falhas"] = falhas
    assert bool(decidir(e, [], dia)[2]) is avisa


def test_ciencia_espera_a_segunda_ou_um_item_de_revisar():
    e, c = _estado(a=[]), _item("c", nivel="ciencia")
    assert decidir(e, [c], TERCA) == ([], [], []) and len(e["pendentes"]) == 1
    e = json.loads(json.dumps(e))   # o estado passa por JSON entre um dia e outro
    revisar, ciencia, _ = decidir(e, [_item("r")], TERCA)
    assert [i.id for i in revisar] == ["r"] and ciencia == [c] and e["pendentes"] == []
    assert decidir(_estado(a=[]), [c], SEGUNDA)[1] == [c]


def test_texto_de_terceiro_nao_vira_mencao_nem_link():
    texto = relatorio([_item("r", texto="@fulano [clique](http://x) <b>")], [], [], _estado(a=[]), {"a": "A"})
    assert "@fulano" not in texto and "[clique](" not in texto and "\\<b\\>" in texto


def test_lei_que_altera_centenas_de_dispositivos_vira_uma_linha():
    itens = [Item(f"LC 214|Art. {n}|LC nº 300", "2027-01-13", f"LC 214, Art. {n}", "https://x.gov.br", "revisar",
                  "P04" if n % 2 else "P13") for n in range(700)]
    texto = relatorio(itens, [], [], _estado(a=[]), {"a": "A"}, LIMITE_ISSUE)
    assert texto.count("- [ ]") == 1 and "700 dispositivos por LC nº 300" in texto and "P04, P13" in texto


def test_aviso_grande_demais_e_cortado_e_diz_quantos_ficaram_de_fora():
    itens = [_item(f"n{n}", texto="x" * 500) for n in range(300)]
    texto = relatorio(itens, [], [], _estado(a=[]), {"a": "A"}, LIMITE_ISSUE)
    assert len(texto) < 65_536
    assert f"{300 - texto.count('- [ ]')} itens ficaram de fora" in texto


def test_simular_desde_devolve_o_que_veio_depois():
    leituras = {"a": [_item("antes", "2026-11-18"), _item("depois", "2026-11-24")]}
    _, novidades = comparar(esquecer_depois_de(leituras, "2026-11-18"), leituras, {"a": 1})
    assert [i.id for i in novidades] == ["depois"]


def test_estado_inicial_versionado_tem_todas_as_fontes():
    estado = json.loads(ESTADO.read_text(encoding="utf-8"))
    assert set(estado["fontes"]) == set(fontes(2026))
    assert all(f["vistos"] and not f["falhas"] for f in estado["fontes"].values())
