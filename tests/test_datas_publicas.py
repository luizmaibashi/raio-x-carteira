"""Prazo vencido não pode aparecer como aberto nos textos fixos (P03). A tela do app já muda sozinha com a data."""
import datetime as dt
import re
from html import unescape
from pathlib import Path

import pytest

from raio_x.painel import hoje_brasilia

RAIZ = Path(__file__).resolve().parents[1]
TEXTOS = ["README.md", "docs/index.html", "docs/llms.txt"]
FALA_DE_PRAZO = re.compile(r"cancel|prazo|opção|até", re.I)
JA_PASSOU = re.compile(r"encerr(ou|ad[oa])|acabou|terminou|venceu", re.I)
DATA = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")


def vencidas(texto: str, hoje: dt.date) -> list[str]:
    """Frases que falam de prazo, citam data anterior a `hoje` e não dizem que ela passou."""
    limpo = unescape(re.sub(r"</?(strong|b|em|a)\b[^>]*>|\*\*", "", texto))
    frases = re.split(r"(?<=[.;!?])\s+|\n|<[^>]+>", limpo)
    return [f.strip() for f in frases if FALA_DE_PRAZO.search(f) and not JA_PASSOU.search(f)
            and any(dt.date(int(a), int(m), int(d)) < hoje for d, m, a in DATA.findall(f))]


@pytest.mark.parametrize("arquivo", TEXTOS)
def test_texto_fixo_nao_mostra_prazo_vencido_como_aberto(arquivo):
    assert vencidas((RAIZ / arquivo).read_text(encoding="utf-8"), hoje_brasilia()) == []


def test_a_trava_acusa_no_dia_seguinte_ao_prazo():
    aberto, fechado = "Pode cancelar até <strong>20/12/2026</strong>.", "O cancelamento encerrou em 20/12/2026."
    assert vencidas(aberto, dt.date(2026, 12, 20)) == []
    assert len(vencidas(aberto, dt.date(2026, 12, 21))) == 1
    assert vencidas(fechado, dt.date(2026, 12, 21)) == []
