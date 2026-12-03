"""Mostra quali GPU/TPU il piano Colab permette, con saldo e consumo, senza avviare macchine.

Legge la risposta completa di /tun/m/ccu-info (la stessa di `colab usage`, che però scarta l'elenco).
"Permessa" non vuol dire "libera adesso": la disponibilità reale si scopre solo chiedendo la macchina.

Uso (in WSL, con il Python della CLI colab):
  /home/gonzo/.local/share/uv/tools/google-colab-cli/bin/python colab_gpus.py
"""
import json
import sys
from urllib.parse import urljoin

from colab_cli import client as cl
from colab_cli.consumption import ConsumptionUserInfo

raw_info = {}


def patched(self):
    url = urljoin(self.colab_domain, f"{cl.TUN_ENDPOINT}/ccu-info")
    raw = self._issue_request(url, schema=dict)
    raw_info.update(raw)
    return ConsumptionUserInfo(paidComputeUnitsBalance=raw.get("currentBalance", 0),
                               consumptionRateHourly=raw.get("consumptionRateHourly", 0),
                               assignmentsCount=raw.get("assignmentsCount", 0))


cl.Client.get_consumption_user_info = patched
from colab_cli.cli import main  # noqa: E402

sys.argv = ["colab", "usage"]
try:
    main()
except SystemExit:
    pass
if "--json" in sys.argv[1:]:
    print(json.dumps(raw_info, indent=1))
else:
    print("GPU permesse:  ", ", ".join(raw_info.get("eligibleGpus", [])) or "-")
    print("GPU escluse:   ", ", ".join(raw_info.get("ineligibleGpus", [])) or "-")
    print("TPU permesse:  ", ", ".join(raw_info.get("eligibleTpus", [])) or "-")
