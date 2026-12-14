"""Fumaça da tela com o AppTest do Streamlit e testes das funções do painel."""
import datetime as dt
from decimal import Decimal as D
from pathlib import Path

import pytest

from raio_x.painel import brl, gerar_dossie_contador, pct, t_por_ano

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def test_t_por_ano():
    ts = t_por_ano("0.27", False)
    assert ts[2027] == D("0.105") and ts[2033] == D("0.27")
    assert ts[2029] == D("0.105") + D("0.1") * (D("0.27") - D("0.105"))
    assert t_por_ano("0.27", True)[2027] == D("0.0735")


def test_formatos():
    assert brl(1234.5) == "R$ 1.234,50" and brl(-5450.83) == "-R$ 5.450,83" and brl(-0.001) == "R$ 0,00" and pct(D("0.0808")) == "8,08%"


def _botao(at, rotulo):
    return next(b for b in at.button if b.label == rotulo)


def _app():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(APP, default_timeout=30)


def test_tela_abre_com_exemplo_e_veredito():
    at = _app().run()
    assert not at.exception, at.exception
    assert any("class=\"rx-topo" in md.value and "R$" in md.value for md in at.markdown)
    assert "Preço a manter" in [m.label for m in at.metric]
    assert any("precisaria manter pelo menos" in md.value for md in at.markdown)


def test_tela_com_exemplo_csv_mostra_resultado():
    at = _app().run()
    _botao(at, "Recarregar perfil").click().run()
    assert not at.exception, at.exception
    rotulos = [m.label for m in at.metric]
    assert "Preço a manter" in rotulos
    assert any("só compensa" in md.value for md in at.markdown)


def test_notas_de_exemplo_chegam_ao_veredito():
    """No teste com usuários, as notas de exemplo paravam em "Falta um dado" e ninguém via o resultado."""
    at = _app().run()
    _botao(at, "Carregar notas de exemplo (XML)").click().run()
    assert not at.exception, at.exception
    topo = next(md.value for md in at.markdown if 'class="rx-topo' in md.value)
    assert "Notas de exemplo" in topo and "5 clientes" in topo and "R$" in topo
    assert "Preço a manter" in [m.label for m in at.metric]
    assert at.number_input(key="folha").value == 72_000
    assert any("nas suas notas, você informa" in md.value for md in at.markdown)   # não passa por regime lido da nota


def test_envio_de_arquivo_fica_no_corpo_da_pagina():
    at = _app().run()
    assert not at.sidebar.radio
    for fonte in ("CSV", "XMLs de NFS-e"):
        at.radio[0].set_value(fonte).run()
        assert at.main.get("file_uploader") and not at.sidebar.get("file_uploader")


def test_percentual_minimo_exibido_ja_compensa():
    """"Pelo menos X%" arredondado para baixo mentia: Designer em 2033 vira em 48,3% e com 48% ainda perde."""
    from raio_x.entrada import ler_carteira_csv
    from raio_x.modelo import avaliar_carteira, poder_de_preco_indiferenca
    from raio_x.painel import pct_minimo
    assert (pct_minimo(D("0.483")), pct_minimo(D("0.55")), pct_minimo(D("0.98761"), 1)) == ("49%", "55%", "98,8%")
    raiz = Path(APP).parent / "dados" / "exemplos"
    for arquivo, folha, reducao in [("carteira_exemplo.csv", 90_000, False), ("perfis/contador.csv", 90_000, True)]:
        clientes = ler_carteira_csv(raiz / arquivo)
        for ano, t in t_por_ano("0.27", reducao).items():
            minimo = int(pct_minimo(poder_de_preco_indiferenca(clientes, folha, ano, t)).rstrip("%"))
            ganhos = [(lambda x: x.prestador_h - x.prestador_s)(avaliar_carteira(clientes, folha, ano, t, D(m) / 100))
                      for m in (minimo - 1, minimo)]
            assert ganhos[0] < 0 <= ganhos[1], (arquivo, ano, minimo)


def test_tela_com_xml_exige_regime_dos_pj():
    """Nota enviada pelo visitante: a NFS-e não diz o regime, e o protótipo não chuta."""
    from tests.nfse_sintetica import nota
    xml = nota("N1", "2026-03-01T10:00:00-03:00", "150000.00", cnpj="11111111000100", nome="Alfa").encode()
    at = _app().run()
    at.radio[0].set_value("XMLs de NFS-e").run()
    at.file_uploader[0].set_value([("n1.xml", xml, "text/xml")]).run()
    assert not at.exception
    assert any("Informe o regime" in w.value for w in at.warning)
    assert any("Informe a **folha" in w.value for w in at.warning)
    # C12: regime ainda não informado aparece como célula vazia na tabela, não escrito "None".
    editor = at.dataframe[0].proto
    assert editor.HasField("placeholder") and editor.placeholder == ""


def test_campos_em_reais_sem_casas_decimais():
    """C13: folha e créditos aparecem como "90000", não "90000.00" (o Streamlit não formata em pt-BR)."""
    at = _app().run()
    formatos = {n.label.split(",")[0]: n.proto.format for n in at.number_input}
    assert formatos["Folha + pró-labore + encargos"] == "%.0f"
    assert formatos["Créditos de IBS/CBS das suas compras se recolher por fora"] == "%.0f"


def test_csv_invalido_nao_deixa_o_resultado_anterior_na_tela():
    """C11: arquivo recusado para a tela; o veredito do arquivo anterior não pode continuar como se fosse dele."""
    at = _app().run()
    at.radio[0].set_value("CSV").run()
    valido = (Path(APP).parent / "dados" / "exemplos" / "perfis" / "contador.csv").read_bytes()
    at.file_uploader[0].set_value(("valido.csv", valido, "text/csv")).run()
    # A folha fictícia do exemplo não vale para o arquivo do visitante: sem ela não há veredito.
    assert not at.metric and any("Informe a **folha" in w.value for w in at.warning)
    at.number_input(key="folha").set_value(90_000.0).run()
    assert "Preço a manter" in [m.label for m in at.metric]
    at.file_uploader[0].set_value(("ruim.csv", b"cliente;valor_12m;tomador\nA;abc;regular\n", "text/csv")).run()
    assert not at.exception, at.exception
    assert any("linha 2" in e.value and "ruim.csv" in e.value for e in at.error)
    assert not at.metric
    assert not any("valido.csv carregado" in md.value for md in at.markdown)


def test_tela_muda_parametros_sem_erro():
    at = _app().run()
    _botao(at, "Recarregar perfil").click().run()
    next(s for s in at.slider if s.label.startswith("Quanto do seu preço")).set_value(50).run()
    at.number_input(key="folha").set_value(0.0).run()   # folha 0 -> Anexo V, ainda dentro do escopo
    assert not at.exception


def test_conferencia_gravada_bate_com_o_modulo_das_atual():
    """Se a tabela do Simples ou o DAS mudar, a conferência gravada fica velha: regrave com o motor no ar."""
    from decimal import ROUND_HALF_UP
    from raio_x.das import calcular
    from raio_x.painel import caso_conferido, ler_conferencia
    doc = ler_conferencia(Path(APP).parent / "dados" / "conferencia_receita.json")
    assert doc and doc["casos"] and all(c["confere"] for c in doc["casos"])
    q = D("0.0001")
    for c in doc["casos"]:
        das = calcular(c["rbt12"], c["folha12"], c["ano"])
        assert (das.p_cbs_sn.quantize(q, ROUND_HALF_UP), das.p_ibs_sn.quantize(q, ROUND_HALF_UP)) == \
            (D(c["p_cbs_sn"]), D(c["p_ibs_sn"]))
        assert caso_conferido(doc, das) is not None
    assert ler_conferencia(Path("/nao/existe.json")) is None and caso_conferido(None, das) is None


def test_segundo_arquivo_do_visitante_mantem_a_folha_informada():
    at = _app().run()
    at.radio[0].set_value("CSV").run()
    csv = b"cliente;valor_12m;tomador\nA;200000;regular\n"
    at.file_uploader[0].set_value(("a.csv", csv, "text/csv")).run()
    at.number_input(key="folha").set_value(61_000.0).run()
    at.file_uploader[0].set_value(("b.csv", csv.replace(b"200000", b"210000"), "text/csv")).run()
    assert not at.exception and at.number_input(key="folha").value == 61_000 and at.metric


def test_prazo_usa_o_dia_de_brasilia_e_nao_o_do_servidor(monkeypatch):
    from raio_x import painel

    class Relogio(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return dt.datetime(2026, 12, 21, 0, 30, tzinfo=dt.timezone.utc).astimezone(tz)
    monkeypatch.setattr(painel.dt, "datetime", Relogio)
    assert painel.hoje_brasilia() == dt.date(2026, 12, 20)


def test_janela_seguinte_muda_com_a_data():
    from raio_x.painel import proxima_janela
    assert "é em março de 2027" in proxima_janela(dt.date(2027, 3, 31))
    assert "encerrou em março" in proxima_janela(dt.date(2027, 4, 10))
    assert "já encerraram" in proxima_janela(dt.date(2027, 6, 1))


@pytest.mark.parametrize("minimo,atual", [("0.9871", "0.9874"), ("0.9878", "0.9876"), ("0.5", "0.5"), ("0.988", "0.767")])
def test_minimo_e_atual_exibidos_contam_a_mesma_historia_do_veredito(minimo, atual):
    from raio_x.painel import pct_par
    m, a = (D(x.rstrip("%").replace(",", ".")) for x in pct_par(D(minimo), D(atual)))
    assert (a >= m) == (D(atual) >= D(minimo))


def test_aviso_de_prazo_em_2027():
    from raio_x.painel import hoje_brasilia
    at = _app().run()
    if hoje_brasilia() <= dt.date(2026, 12, 20):
        assert any("ainda dá para cancelar" in w.value for w in at.warning)
    else:
        assert not any("ainda dá para cancelar" in w.value for w in at.warning)
        assert any("encerrou em 20/12/2026" in i.value for i in at.info)


@pytest.mark.parametrize("perfil,melhor", [("Designer", "S"), ("Consultora de TI", "H"), ("Contador", "S")])
def test_perfis_de_exemplo_dao_respostas_diferentes(perfil, melhor):
    at = _app().run()
    at.selectbox(key="perfil").set_value(perfil).run()
    assert not at.exception, at.exception
    topo = next(md.value for md in at.markdown if "class=\"rx-topo" in md.value)
    assert perfil in topo
    assert ("Recolher IBS/CBS por fora rende" in topo) == (melhor == "H")
    if perfil == "Contador":   # apertado: com redução de 30%, mantendo pouco do preço já vira
        assert at.checkbox(key="reducao").value is True
        assert any(m.label == "Preço a manter" and m.value == "7%" for m in at.metric)


def test_app_recarrega_modulo_antigo_que_ficou_na_memoria():
    """Simula o Streamlit Cloud com app.py novo e raio_x.lacunas antigo na memória (18/11/2026).

    Roda em outro processo: o recarregamento troca as classes do pacote e atrapalharia os demais testes.
    """
    import subprocess
    import sys
    raiz = Path(__file__).resolve().parent.parent
    roteiro = f"""
import sys
from streamlit.testing.v1 import AppTest
at = AppTest.from_file({str(raiz / "app.py")!r}, default_timeout=30).run()
lac = sys.modules["raio_x.lacunas"]
lac.avaliar = lambda clientes, folha12, ano, t, r, k=0, prazo_dias=0: []   # assinatura velha
lac._mtime_raiox = 0                                                       # arquivo mudou desde a carga
at.run()
assert not at.exception, at.exception
assert any("Pontos de atenção" in m.value for m in at.markdown), "seção sumiu"
print("ok")
"""
    r = subprocess.run([sys.executable, "-c", roteiro], cwd=raiz, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and r.stdout.strip().endswith("ok"), r.stderr[-2000:]


def test_gerar_dossie_contador_deterministico_e_sem_travessao():
    from raio_x import lacunas
    from raio_x.entrada import ler_carteira_csv
    raiz = Path(APP).parent
    clientes = ler_carteira_csv(raiz / "dados" / "exemplos" / "carteira_exemplo.csv")
    ts = t_por_ano("0.27", False)
    achadas = lacunas.avaliar(clientes, 90_000, 2027, ts[2027], 0, 0, 30, t_com_reducao=t_por_ano("0.27", True)[2027])
    md = gerar_dossie_contador(clientes, 90_000, 2027, ts[2027], 0, 0, reducao_30=False, achadas=achadas, perfil="Designer",
                               hoje=dt.date(2026, 12, 20))
    depois = gerar_dossie_contador(clientes, 90_000, 2027, ts[2027], 0, 0, hoje=dt.date(2026, 12, 21))
    assert "pode cancelar até" not in depois and "março de 2027" in depois
    assert "R$ 5.026,00" in md and "55%" in md and "20/12/2026" in md and "Anexo III" in md
    assert "—" not in md and "–" not in md


def test_auditoria_do_verificador_na_tela_e_payload_sem_chave(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    at = _app().run()
    assert not at.exception, at.exception
    if not (Path(APP).parent / "dados" / "explicacoes_ia.json").exists():   # ainda não regravadas
        assert any("ainda não foi regravada" in c.value for c in at.caption)
    else:
        assert any("Resultado da conferência:" in m.value and "aprovado" in m.value for m in at.markdown)

    # Fora do cenário gravado e sem chave: sem campo de chave nem botão de gerar, mas o que a IA receberia segue visível.
    next(s for s in at.slider if s.label.startswith("Quanto do seu preço")).set_value(25).run()
    assert not at.exception, at.exception
    assert not at.text_input
    assert not any("Escrever explicação com IA" in b.label for b in at.button)
    assert any(e.label.startswith("Ver o que seria enviado à IA") for e in at.expander)


def test_numeros_do_readme_nos_tres_perfis():
    """Números citados no README e no site. O vídeo de 30/11 usa a CBS antiga (11,3%) e não bate mais."""
    at = _app().run()
    # Designer: perde R$ 5.026,00; 76,7% com crédito; mínimo 98,8%; vira com 55%.
    topo_d = next(m.value for m in at.markdown if 'class="rx-topo' in m.value)
    assert "5.026,00" in topo_d and "76,7%" in topo_d and "98,8%" in topo_d and "55%" in topo_d

    # Consultora de TI: ganha R$ 502,91; concentração de 42,9%; prazo de 60 dias.
    at.selectbox(key="perfil").set_value("Consultora de TI").run()
    topo_c = next(m.value for m in at.markdown if 'class="rx-topo' in m.value)
    assert "502,91" in topo_c
    infos_c = " ".join(i.value for i in at.info)
    assert "42,9%" in infos_c and "60 dias" in infos_c

    # Contador: perde R$ 311,54; vira mantendo 7%.
    at.selectbox(key="perfil").set_value("Contador").run()
    topo_ct = next(m.value for m in at.markdown if 'class="rx-topo' in m.value)
    assert "311,54" in topo_ct
    assert any(m.label == "Preço a manter" and m.value == "7%" for m in at.metric)


def test_upload_xml_com_sugestao_de_cnpj_na_tela(monkeypatch):
    from raio_x.cnpj import SugestaoRegime
    from tests.nfse_sintetica import nota
    monkeypatch.setattr("raio_x.cnpj.consultar_cnpj", lambda cnpj, **kw: SugestaoRegime("regular", "ok"))
    cnpj_sintetico = "12345678" + "0001" + "95"
    xml_bytes = nota("N1", "2026-03-01T10:00:00-03:00", "150000.00", cnpj=cnpj_sintetico, nome="Indústria Sintética").encode()
    at = _app().run()
    at.radio[0].set_value("XMLs de NFS-e").run()
    at.checkbox(key="usar_cnpj").set_value(True).run()
    at.file_uploader[0].set_value([("n1.xml", xml_bytes, "text/xml")]).run()
    assert not at.exception, at.exception
    # Com todos os PJs pré-classificados, só falta a folha.
    at.number_input(key="folha").set_value(50_000.0).run()
    assert "Preço a manter" in [m.label for m in at.metric]
    assert not any("Informe o regime" in w.value for w in at.warning)


def test_dossie_ja_compensa_com_preco_mantido_acima_de_zero():
    """Carteira que já compensa a 0% não pode dizer "não compensa nem mantendo 100%" com r > 0."""
    from raio_x.entrada import ler_carteira_csv
    clientes = ler_carteira_csv(Path(APP).parent / "dados" / "exemplos" / "perfis" / "consultora_ti.csv")
    md = gerar_dossie_contador(clientes, 126_000, 2027, t_por_ano("0.27", False)[2027], D("0.5"))
    assert "já compensa mantendo 0%" in md and "não compensa" not in md


def test_dossie_escapa_barra_vertical_no_nome_do_cliente():
    from decimal import Decimal
    from raio_x.modelo import Cliente
    ts = t_por_ano("0.27", False)
    clientes = [Cliente("Silva | Souza\nLtda", Decimal(100_000), True), Cliente("Outro", Decimal(50_000), False)]
    md = gerar_dossie_contador(clientes, 30_000, 2027, ts[2027], 0)
    linha = next(l for l in md.splitlines() if "Silva" in l)
    assert "Silva \\| Souza Ltda" in linha
    assert linha.replace("\\|", "").count("|") == 7
