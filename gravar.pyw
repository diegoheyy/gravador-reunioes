"""Liga/desliga a gravacao da reuniao (tecla da calculadora).

1o toque: abre o OBS escondido na bandeja (se preciso), monta a cena com
todas as telas conectadas agora, e comeca a gravar (bipe agudo).
2o toque: para a gravacao (bipe grave) e dispara a transcricao em segundo plano.
"""
import msvcrt
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import obsws_python as obs

from comum import PASTA, SEM_JANELA, avisar, bipe, config, log, senha_websocket

TRAVA = PASTA / ".gravar.lock"


def obs_rodando():
    r = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq obs64.exe", "/NH"],
        capture_output=True, text=True, creationflags=SEM_JANELA,
    )
    return "obs64.exe" in r.stdout.lower()


def abrir_obs(c):
    # O OBS precisa nascer do Explorer: aberto como filho do Python da Store
    # (mesmo por os.startfile) ele herda o contexto do pacote e o audio falha
    # com 80070057. O explorer.exe repassa o atalho para o Explorer ja aberto.
    atalho = PASTA / "OBS Reunioes.lnk"
    if atalho.exists():
        subprocess.Popen(["explorer.exe", str(atalho)], creationflags=SEM_JANELA)
        return
    exe = Path(c["obs_exe"])
    subprocess.Popen(
        [str(exe), "--profile", c["obs_perfil"], "--collection", c["obs_colecao"],
         "--scene", c["obs_cena"], "--minimize-to-tray", "--disable-shutdown-check",
         "--disable-updater"],
        cwd=str(exe.parent), creationflags=SEM_JANELA,
    )


def conectar(espera=40):
    senha, porta = senha_websocket()
    fim = time.time() + espera
    while True:
        try:
            return obs.ReqClient(host="localhost", port=porta, password=senha, timeout=10)
        except Exception:  # noqa: BLE001
            if time.time() > fim:
                raise
            time.sleep(1)


def preparar_perfil(cl, c):
    """Garante perfil/colecao/cena certos mesmo se o OBS ja estava aberto."""
    if cl.get_profile_list().current_profile_name != c["obs_perfil"]:
        cl.set_current_profile(c["obs_perfil"])
    if cl.get_scene_collection_list().current_scene_collection_name != c["obs_colecao"]:
        cl.set_current_scene_collection(c["obs_colecao"])
        time.sleep(2)
    if cl.get_current_program_scene().current_program_scene_name != c["obs_cena"]:
        cl.set_current_program_scene(c["obs_cena"])


# Ex.: "Generic PnP Monitor: 1920x1080 @ 0,0 (Primary Monitor)"
RE_TELA = re.compile(r"(\d+)x(\d+)\s*@\s*(-?\d+),\s*(-?\d+)")


def listar_telas(cl, cena):
    """Usa uma captura de monitor temporaria para perguntar ao OBS as telas."""
    nome = "_sonda_telas"
    existentes = {i["inputName"] for i in cl.get_input_list().inputs}
    if nome not in existentes:
        cl.create_input(cena, nome, "monitor_capture", {}, False)
    itens = cl.get_input_properties_list_property_items(nome, "monitor_id").property_items
    cl.remove_input(nome)
    telas = []
    for it in itens:
        m = RE_TELA.search(it["itemName"])
        if not m or not it.get("itemValue"):
            continue
        w, h, x, y = map(int, m.groups())
        telas.append({"id": it["itemValue"], "nome": it["itemName"], "w": w, "h": h, "x": x, "y": y})
    telas.sort(key=lambda t: (t["x"], t["y"]))
    return telas


def par(n):
    return int(n) // 2 * 2


def montar_cena(cl, c):
    cena = c["obs_cena"]
    telas = listar_telas(cl, cena)
    if not telas:
        raise RuntimeError("OBS nao listou nenhuma tela")
    log.info("telas: %s", [t["nome"] for t in telas])

    minx = min(t["x"] for t in telas)
    miny = min(t["y"] for t in telas)
    larg = par(max(t["x"] + t["w"] for t in telas) - minx)
    alt = par(max(t["y"] + t["h"] for t in telas) - miny)
    escala = min(1.0, c["largura_max_video"] / larg, c["altura_max_video"] / alt)
    cl.set_video_settings(
        numerator=c["fps"], denominator=1,
        base_width=larg, base_height=alt,
        out_width=par(larg * escala), out_height=par(alt * escala),
    )

    # Uma captura por tela, posicionada como no Windows; sobras sao removidas.
    itens = {i["sourceName"]: i for i in cl.get_scene_item_list(cena).scene_items}
    for n, t in enumerate(telas, 1):
        nome = f"Tela {n}"
        ajustes = {"monitor_id": t["id"], "capture_cursor": True}
        if nome in itens:
            cl.set_input_settings(nome, ajustes, True)
            item_id = itens[nome]["sceneItemId"]
        else:
            existentes = {i["inputName"] for i in cl.get_input_list().inputs}
            if nome in existentes:
                cl.remove_input(nome)
                time.sleep(0.3)
            item_id = cl.create_input(cena, nome, "monitor_capture", ajustes, True).scene_item_id
        cl.set_scene_item_transform(cena, item_id, {
            "positionX": float(t["x"] - minx), "positionY": float(t["y"] - miny),
            "scaleX": 1.0, "scaleY": 1.0, "rotation": 0.0,
            "boundsType": "OBS_BOUNDS_NONE", "alignment": 5,
            "cropLeft": 0, "cropRight": 0, "cropTop": 0, "cropBottom": 0,
        })
        cl.set_scene_item_enabled(cena, item_id, True)
    for nome in itens:
        if nome.startswith("Tela ") and nome[5:].isdigit() and int(nome[5:]) > len(telas):
            cl.remove_input(nome)

    # Faixa 1 = tudo junto (vai para a transcricao), 2 = som do PC, 3 = microfone.
    especiais = cl.get_special_inputs()
    for nome, faixas in ((especiais.desktop1, "2"), (especiais.mic1, "3")):
        if nome:
            cl.set_input_mute(nome, False)
            cl.set_input_audio_tracks(nome, {str(i): str(i) in ("1", faixas) for i in range(1, 7)})
    return telas


def pythonw():
    return str(Path(sys.executable).with_name("pythonw.exe"))


def disparar_transcricao(video):
    subprocess.Popen([pythonw(), str(PASTA / "transcrever.py"), str(video)],
                     cwd=str(PASTA), creationflags=SEM_JANELA | subprocess.DETACHED_PROCESS)


def abrir_bandeja():
    subprocess.Popen([pythonw(), str(PASTA / "bandeja.pyw")],
                     cwd=str(PASTA), creationflags=SEM_JANELA | subprocess.DETACHED_PROCESS)


def main():
    c = config()
    if not obs_rodando():
        log.info("abrindo OBS")
        abrir_obs(c)
        time.sleep(3)
    cl = conectar()
    status = cl.get_record_status()
    if status.output_active:
        duracao = status.output_timecode.split(".")[0]
        r = cl.stop_record()
        video = getattr(r, "output_path", None)
        log.info("gravacao parada: %s (%s)", video, duracao)
        bipe("fim")
        if video:
            disparar_transcricao(video)
            avisar(f"Gravação encerrada · {duracao}", "Transcrevendo...", tipo="parado",
                   abrir=Path(video).parent)
        return
    preparar_perfil(cl, c)
    telas = montar_cena(cl, c)
    cl.start_record()
    log.info("gravando (%d tela(s))", len(telas))
    bipe("inicio")
    abrir_bandeja()
    qtd = "1 tela" if len(telas) == 1 else f"{len(telas)} telas"
    avisar("Gravando", qtd, tipo="gravando")


if __name__ == "__main__":
    try:
        with open(TRAVA, "a+") as f:
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                sys.exit(0)  # toque duplo: ja tem um rodando
            main()
    except Exception as e:  # noqa: BLE001
        log.exception("falha no liga/desliga")
        bipe("erro")
        avisar("Gravador: erro", "Clique para ver o log.", tipo="erro", abrir=PASTA / "gravador.log")
