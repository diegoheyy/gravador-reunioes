"""Converte a gravacao para mp4 e gera a transcricao (.txt e .srt) ao lado do video.

Uso: transcrever.py <video.mkv|video.mp4> [modelo]
Roda com prioridade baixa e uma transcricao por vez (as outras esperam na fila).
"""
import ctypes
import msvcrt
import os
import subprocess
import sys
import time
from pathlib import Path

from comum import PASTA, SEM_JANELA, avisar, config, ffmpeg, log

os.environ.setdefault("HF_HOME", str(PASTA / "modelos"))
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

FILA = PASTA / ".transcrever.lock"


def prioridade_baixa():
    BELOW_NORMAL = 0x4000
    h = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.kernel32.SetPriorityClass(h, BELOW_NORMAL)


def esperar_arquivo_pronto(p, limite=120):
    """O OBS pode demorar um pouco para soltar o arquivo depois de parar."""
    fim = time.time() + limite
    tamanho = -1
    while time.time() < fim:
        try:
            atual = p.stat().st_size
            with open(p, "rb+"):
                pass
            if atual == tamanho:
                return
            tamanho = atual
        except OSError:
            pass
        time.sleep(1.5)


def rodar(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", creationflags=SEM_JANELA)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg falhou: {r.stderr[-800:]}")


def para_mp4(video, c):
    if video.suffix.lower() == ".mp4":
        return video
    mp4 = video.with_suffix(".mp4")
    rodar([ffmpeg(), "-y", "-v", "error", "-i", str(video), "-map", "0", "-c", "copy",
           "-movflags", "+faststart", str(mp4)])
    if c.get("apagar_mkv_depois_de_converter") and mp4.stat().st_size > 0:
        video.unlink()
    return mp4


def hms(s, srt=False):
    ms = int(round(s * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    seg, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{seg:02},{ms:03}" if srt else f"{h:02}:{m:02}:{seg:02}"


def ler_audio(video):
    """Faixa 1 (microfone + som do PC) em 16 kHz mono float32, decodificada pelo ffmpeg."""
    import numpy as np

    r = subprocess.run(
        [ffmpeg(), "-v", "error", "-i", str(video), "-map", "0:a:0", "-ac", "1",
         "-ar", "16000", "-f", "f32le", "-"],
        capture_output=True, creationflags=SEM_JANELA,
    )
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg falhou: {r.stderr.decode('utf-8', 'replace')[-800:]}")
    return np.frombuffer(r.stdout, dtype=np.float32)


def caminho_modelo(modelo):
    local = PASTA / "modelos" / modelo
    return str(local) if (local / "model.bin").exists() else modelo


def transcrever(mp4, modelo, idioma):
    from faster_whisper import WhisperModel

    audio = ler_audio(mp4)
    threads = max(2, (os.cpu_count() or 4) // 2)
    m = WhisperModel(caminho_modelo(modelo), device="cpu", compute_type="int8",
                     cpu_threads=threads)
    segs, info = m.transcribe(audio, language=idioma, vad_filter=True,
                              beam_size=5, condition_on_previous_text=False)
    txt = mp4.with_suffix(".txt")
    srt = mp4.with_suffix(".srt")
    n = 0
    with open(txt, "w", encoding="utf-8") as ft, open(srt, "w", encoding="utf-8") as fs:
        ft.write(f"Reuniao gravada em {mp4.stem}  (duracao {hms(info.duration)}, modelo {modelo})\n\n")
        for s in segs:
            texto = s.text.strip()
            if not texto:
                continue
            n += 1
            ft.write(f"[{hms(s.start)}] {texto}\n")
            fs.write(f"{n}\n{hms(s.start, True)} --> {hms(s.end, True)}\n{texto}\n\n")
            ft.flush()
    return txt, info.duration


def main():
    c = config()
    video = Path(sys.argv[1])
    modelo = sys.argv[2] if len(sys.argv) > 2 else c["modelo_whisper"]
    prioridade_baixa()
    with open(FILA, "a+") as f:
        while True:  # fila: uma transcricao por vez
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(5)
        t0 = time.time()
        esperar_arquivo_pronto(video)
        mp4 = para_mp4(video, c)
        log.info("transcrevendo %s com %s", mp4, modelo)
        txt, dur = transcrever(mp4, modelo, c["idioma"])
        gasto = time.time() - t0
        log.info("pronto %s (audio %.0fs, levou %.0fs)", txt, dur, gasto)
    avisar("Transcrição pronta", f"Reunião de {hms(dur)} · clique para abrir", tipo="pronto", abrir=txt)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        log.exception("falha na transcricao")
        avisar("Transcrição: erro", "Clique para ver o log.", tipo="erro", abrir=PASTA / "gravador.log")
