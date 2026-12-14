"""Regrava os XMLs sintéticos de exemplo (dados/exemplos/nfse) no leiaute nacional 1.01 completo.

Dados fictícios (regra 5): CNPJ e CPF com dígito verificador inválido de propósito.
Conferir contra o XSD oficial: python scripts/validar_nfse_xsd.py
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from tests.nfse_sintetica import nota_completa  # noqa: E402

PASTA = RAIZ / "dados" / "exemplos" / "nfse"
ALFA = dict(cnpj="11111111000100", nome="Indústria Alfa (sintético)")
BETA = dict(cnpj="22222222000100", nome="Comércio Beta (sintético)")
GAMA = dict(cnpj="33333333000100", nome="Loja Gama (sintético)")
DELTA = dict(cnpj="44444444000100", nome="Clínica Delta (sintético)")
PF1 = dict(cpf="12345678900", nome="Pessoa física (sintético)")
PF2 = dict(cpf="98765432111", nome="Pessoa física (sintético)")
# Somam R$ 240 mil. O regime de cada cliente e a folha ficam em dados/exemplos/nfse_dados.json.
NOTAS = [dict(dh=f"2026-{dia}T09:00:00-03:00", vserv=v, **quem) for dia, v, quem in [
    ("01-20", "30000.00", ALFA), ("02-10", "20000.00", GAMA), ("03-16", "30500.00", {**BETA, "desc_incond": "500.00"}),
    ("04-14", "15000.00", PF1), ("05-11", "30000.00", ALFA), ("06-15", "25000.00", DELTA), ("07-13", "30000.00", BETA),
    ("08-10", "20000.00", GAMA), ("09-14", "10000.00", PF2), ("10-13", "30000.00", ALFA)]]

if __name__ == "__main__":
    for i, n in enumerate(NOTAS, 1):
        (PASTA / f"nfse_{i:03d}.xml").write_text(nota_completa(i, **n), encoding="utf-8")
    print(f"{len(NOTAS)} notas gravadas em {PASTA.relative_to(RAIZ)}")
