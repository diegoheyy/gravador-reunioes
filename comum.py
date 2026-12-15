"""Funcoes compartilhadas entre o liga/desliga e a transcricao."""
import json
import logging
import os
import shutil
import subprocess
from pathlib import Path

PASTA = Path(__file__).resolve().parent
LOG = PASTA / "gravador.log"

logging.basicConfig(
    filename=LOG,
    level=logging.INFO,
    format="%(asctime)s [%(process)d] %(levelname)s %(message)s",
    encoding="utf-8",
)
log = logging.getLogger("gravador")
logging.getLogger("obsws_python").setLevel(logging.WARNING)
logging.getLogger("faster_whisper").setLevel(logging.WARNING)


def config():
    c = json.loads((PASTA / "config.json").read_text(encoding="utf-8"))
    c["pasta_gravacoes"] = os.path.expandvars(c["pasta_gravacoes"])
    return c


def senha_websocket():
    p = Path(os.environ["APPDATA"]) / "obs-studio/plugin_config/obs-websocket/config.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    return d.get("server_password", ""), int(d.get("server_port", 4455))


def ffmpeg():
    achado = shutil.which("ffmpeg")
    if achado:
        return achado
    base = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WinGet/Packages"
    for f in base.glob("Gyan.FFmpeg*/**/bin/ffmpeg.exe"):
        return str(f)
    raise FileNotFoundError("ffmpeg nao encontrado")


APP_ID = "GravadorReunioes.App"  # registrado em HKCU\\Software\\Classes\\AppUserModelId
ASSETS = PASTA / "assets"


def uri(caminho):
    return Path(caminho).resolve().as_uri()


def avisar(titulo, texto, tipo="info", abrir=None, botoes=None, faixa=None):
    """Notificacao do Windows com icone proprio; nunca derruba o script.

    tipo: gravando | parado | pronto | erro (escolhe o icone)
    abrir: arquivo/pasta aberto ao clicar no aviso
    botoes: lista de (texto, arquivo_ou_pasta)
    faixa: nome da imagem larga do topo em assets/ (ex.: faixa_gravando.png)
    """
    try:
        from win11toast import notify
        icone = ASSETS / f"{tipo}.png"
        kwargs = {"app_id": APP_ID, "audio": {"silent": "true"}}
        if icone.exists():
            kwargs["icon"] = {"src": uri(icone), "placement": "appLogoOverride"}
        if faixa and (ASSETS / faixa).exists():
            kwargs["image"] = {"src": uri(ASSETS / faixa), "placement": "hero"}
        if abrir:
            kwargs["on_click"] = uri(abrir)
        if botoes:
            kwargs["buttons"] = [
                {"activationType": "protocol", "arguments": uri(alvo), "content": rotulo}
                for rotulo, alvo in botoes
            ]
        notify(titulo, texto, **kwargs)
    except Exception as e:  # noqa: BLE001
        log.warning("notificacao falhou: %s", e)


def bipe(tipo):
    try:
        import winsound
        if tipo == "inicio":
            winsound.Beep(880, 120)
            winsound.Beep(1320, 160)
        elif tipo == "fim":
            winsound.Beep(1320, 120)
            winsound.Beep(660, 220)
        else:
            winsound.Beep(300, 400)
    except Exception:  # noqa: BLE001
        pass


SEM_JANELA = subprocess.CREATE_NO_WINDOW
