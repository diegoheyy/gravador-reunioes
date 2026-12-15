"""Icone na bandeja (ao lado do relogio) enquanto a reuniao estiver sendo gravada.

Bolinha vermelha piscando; passar o mouse mostra o tempo; clique direito para parar
ou abrir a pasta. Sai sozinho quando a gravacao para (pela tecla ou pelo menu).
"""
import msvcrt
import os
import subprocess
import sys
import threading
import time

import obsws_python as obs
import pystray
from PIL import Image, ImageDraw

from comum import PASTA, SEM_JANELA, config, log, senha_websocket

TRAVA = PASTA / ".bandeja.lock"


def bolinha(acesa):
    tam = 64
    im = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cor = (235, 50, 45, 255) if acesa else (120, 30, 28, 255)
    d.ellipse((6, 6, tam - 6, tam - 6), fill=cor, outline=(255, 255, 255, 255), width=4)
    return im


class Bandeja:
    def __init__(self):
        self.tempo = "00:00:00"
        self.rodando = True
        self.img = [bolinha(True), bolinha(False)]
        self.icone = pystray.Icon(
            "gravador_reunioes", self.img[0], "Gravando reunião",
            menu=pystray.Menu(
                pystray.MenuItem(lambda _: f"● Gravando  {self.tempo}", None, enabled=False),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Parar gravação", self.parar, default=True),
                pystray.MenuItem("Abrir pasta das gravações", self.abrir_pasta),
            ),
        )

    def parar(self, *_):
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        subprocess.Popen([pyw, str(PASTA / "gravar.pyw")], cwd=str(PASTA),
                         creationflags=SEM_JANELA | subprocess.DETACHED_PROCESS)

    def abrir_pasta(self, *_):
        os.startfile(config()["pasta_gravacoes"])

    def vigiar(self, icone):
        icone.visible = True
        senha, porta = senha_websocket()
        cl, falhas, parado, n = None, 0, 0, 0
        while self.rodando:
            try:
                if cl is None:
                    cl = obs.ReqClient(host="localhost", port=porta, password=senha, timeout=5)
                st = cl.get_record_status()
                falhas = 0
                if st.output_active:
                    parado = 0
                    self.tempo = st.output_timecode.split(".")[0]
                else:
                    parado += 1
            except Exception:  # noqa: BLE001
                cl = None
                falhas += 1
            if parado >= 2 or falhas >= 10:
                break
            n += 1
            icone.icon = self.img[n % 2]
            icone.title = f"Gravando reunião — {self.tempo}\nClique para parar"
            icone.update_menu()
            time.sleep(1)
        icone.stop()

    def rodar(self):
        self.icone.run(setup=self.vigiar)


if __name__ == "__main__":
    try:
        with open(TRAVA, "a+") as f:
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                sys.exit(0)  # ja tem um icone aberto
            time.sleep(1)
            Bandeja().rodar()
    except Exception:  # noqa: BLE001
        log.exception("falha no icone da bandeja")
