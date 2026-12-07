"""Regole di conversione delle unità verificate sull'SRD italiano ufficiale (sources/pdf-ita).

Prove: creature Colossali 250.000 lb = 125.000 kg e Minuscole 1-8 lb = 0,5-4 kg (1 lb = 0,5 kg); Minute
1/8-1 lb = 62,5-500 grammi; *Whispering wind* 1 mile/level = 1,5 km per livello; quadretti da 1 inch = 2,5 cm;
*Create water* 2 gallons/level = 7,4 litri. Iarda, piede quadrato e cubo e oncia sono dedotti dalle regole
verificate; i gradi Fahrenheit restano da verificare.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "colab"))
import mt_units as mu  # noqa: E402


@pytest.mark.parametrize("valore,unita,esteso,atteso", [
    (250000, "libbra", True, "125.000 kg"),
    (8, "libbra", False, "4 kg"),
    (1, "libbra", False, "0,5 kg"),
    (0.125, "libbra", True, "62,5 grammi"),
    (1, "miglio", True, "1,5 km"),
    (1, "pollice", True, "2,5 cm"),
    (6, "pollice", True, "15 cm"),
    (2, "gallone", True, "7,4 litri"),
    (10, "iarda", True, "9 metri"),
    (1, "oncia", True, "31,25 grammi"),
    (100, "piede quadrato", True, "9 metri quadrati"),
    (10, "piede cubo", False, "270 dm3"),
])
def test_conversioni_verificate(valore, unita, esteso, atteso):
    testo, verificata = mu.convert(valore, unita, esteso)
    assert testo == atteso and verificata


def test_fahrenheit_resta_da_verificare():
    testo, verificata = mu.convert(32, "grado Fahrenheit", True)
    assert testo == "32 gradi Fahrenheit" and not verificata
    assert mu.unverified([{"unita": "grado Fahrenheit"}, {"unita": "libbra"}]) == ["grado Fahrenheit"]
