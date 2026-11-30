"""Testes da sugestão opcional de regime por CNPJ em memória (BrasilAPI + integração NFS-e)."""
import io
import json
import urllib.error
from decimal import Decimal as D

import pytest

from raio_x.cnpj import SugestaoRegime, classificar_cadastro, cnpj_valido, consultar_cnpj
from raio_x.entrada import ler_carteira_csv
from raio_x.nfse import ErroNFSe, ler_notas, para_csv
from tests.nfse_sintetica import nota

# Sequências sintéticas de 14 dígitos apenas para exercitar o cálculo de dígito verificador em teste.
CNPJ_VALIDO_1 = "12345678" + "0001" + "95"
CNPJ_VALIDO_2 = "98765432" + "0001" + "98"
CNPJ_SINTETICO_DV_RUIM = "11111111" + "0001" + "00"


def _mascara(c: str) -> str:
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


def test_validacao_digitos_verificadores_cnpj():
    assert cnpj_valido(_mascara(CNPJ_VALIDO_1)) == CNPJ_VALIDO_1
    assert cnpj_valido(CNPJ_VALIDO_1) == CNPJ_VALIDO_1
    assert cnpj_valido(CNPJ_VALIDO_2) == CNPJ_VALIDO_2
    assert cnpj_valido(CNPJ_SINTETICO_DV_RUIM) is None
    assert cnpj_valido("1" * 14) is None
    assert cnpj_valido("0" * 14) is None
    assert cnpj_valido("123") is None
    assert cnpj_valido("") is None


@pytest.mark.parametrize("cadastro,esperado", [
    ({"opcao_pelo_simples": True, "codigo_natureza_juridica": 2062}, "simples"),
    ({"opcao_pelo_simples": False, "codigo_natureza_juridica": 2062}, "regular"),
    ({"opcao_pelo_simples": False, "codigo_natureza_juridica": "204-6"}, "regular"),
    ({"opcao_pelo_simples": False, "codigo_natureza_juridica": 1023}, None),   # administração pública
    ({"opcao_pelo_simples": False, "codigo_natureza_juridica": 3999}, None),   # sem fins lucrativos
    ({"opcao_pelo_simples": False}, None),                                     # natureza ausente: não chuta
    ({"opcao_pelo_simples": None, "codigo_natureza_juridica": 2062}, None),    # Simples desconhecido: não chuta
])
def test_classificar_cadastro_respeita_fronteiras(cadastro, esperado):
    sug = classificar_cadastro(cadastro)
    assert sug.regime == esperado


def test_consultar_cnpj_com_http_simulado_e_sem_vazar_documento(monkeypatch):
    chamadas = []

    class _Resp:
        def __init__(self, payload: dict):
            self._raw = json.dumps(payload).encode("utf-8")

        def read(self):
            return self._raw

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def _falso_urlopen(req, timeout=0):
        chamadas.append((req.full_url, timeout))
        if req.full_url.endswith(CNPJ_VALIDO_1):
            return _Resp({"opcao_pelo_simples": False, "codigo_natureza_juridica": 2062})
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", hdrs=None, fp=None)

    monkeypatch.setattr("urllib.request.urlopen", _falso_urlopen)

    # DV inválido nem bate na rede.
    s_ruim = consultar_cnpj(CNPJ_SINTETICO_DV_RUIM)
    assert s_ruim.regime is None and chamadas == []
    assert CNPJ_SINTETICO_DV_RUIM not in repr(s_ruim)

    # 200 OK com sociedade empresária fora do Simples -> regular, sem guardar CNPJ no retorno.
    mascarado = _mascara(CNPJ_VALIDO_1)
    s_ok = consultar_cnpj(mascarado, base_url="https://exemplo.invalid/cnpj", timeout=1.5)
    assert s_ok.regime == "regular"
    assert chamadas == [(f"https://exemplo.invalid/cnpj/{CNPJ_VALIDO_1}", 1.5)]
    assert CNPJ_VALIDO_1 not in repr(s_ok) and mascarado[:10] not in repr(s_ok)

    # 404 -> devolve None sem levantar exceção.
    s_404 = consultar_cnpj(CNPJ_VALIDO_2, base_url="https://exemplo.invalid/cnpj")
    assert s_404.regime is None and "404" in s_404.motivo
    assert CNPJ_VALIDO_2 not in repr(s_404)


def test_nfse_pre_preenche_regime_uma_vez_por_cnpj_sem_persistir_documento():
    vistos = []
    tabela = {
        CNPJ_VALIDO_1: SugestaoRegime("regular", "ok"),
        CNPJ_VALIDO_2: SugestaoRegime("simples", "ok"),
    }

    def _consultar(c: str) -> SugestaoRegime:
        vistos.append(c)
        return tabela.get(c, SugestaoRegime(None, "desconhecido"))

    notas = [
        ("n1.xml", nota("N1", "2026-03-01T10:00:00-03:00", "1000.00", cnpj=CNPJ_VALIDO_1, nome="Indústria Alfa").encode()),
        ("n2.xml", nota("N2", "2026-04-01T10:00:00-03:00", "500.00", cnpj=CNPJ_VALIDO_1, nome="Indústria Alfa").encode()),
        ("n3.xml", nota("N3", "2026-04-02T10:00:00-03:00", "400.00", cnpj=CNPJ_VALIDO_2, nome="Loja Beta").encode()),
    ]
    r = ler_notas(notas, consultar_regime=_consultar)
    assert vistos == [CNPJ_VALIDO_1, CNPJ_VALIDO_2]  # consultado 1x por CNPJ, não 1x por nota
    csv_ = para_csv(r)
    assert CNPJ_VALIDO_1 not in csv_ and CNPJ_VALIDO_2 not in csv_
    assert CNPJ_VALIDO_1 not in repr(r) and CNPJ_VALIDO_2 not in repr(r)
    assert any("2 de 2 clientes PJ" in a for a in r.avisos)

    carteira = ler_carteira_csv(io.StringIO(csv_))
    assert [(c.nome, c.valor, c.cred) for c in carteira] == [
        ("Indústria Alfa", D("1500.00"), True),
        ("Loja Beta", D("400.00"), False),
    ]


def test_nfse_recusa_regime_sugerido_fora_do_contrato():
    notas = [("n1.xml", nota("N1", "2026-03-01T10:00:00-03:00", "100.00", cnpj=CNPJ_VALIDO_1, nome="Alfa").encode())]
    with pytest.raises(ErroNFSe, match="inválido"):
        ler_notas(notas, consultar_regime=lambda _: SugestaoRegime("lucro_real", "fora do domínio"))


def test_consulta_limitada_para_depois_do_limite():
    from raio_x.cnpj import ConsultaLimitada
    chamadas = []
    c = ConsultaLimitada(lambda x: chamadas.append(x) or SugestaoRegime("regular", "ok"), limite=2)
    regimes = [c(str(i)).regime for i in range(5)]
    assert regimes == ["regular", "regular", None, None, None]
    assert len(chamadas) == 2 and c.feitas == 2 and c.puladas == 3
