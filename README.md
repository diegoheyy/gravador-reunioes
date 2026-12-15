<p align="center">
  <img src="assets/app.png" width="96" alt="">
</p>

<h1 align="center">Gravador de reuniões</h1>

<p align="center">
  <b>Uma tecla para gravar a reunião. Outra para parar. A transcrição aparece sozinha.</b><br>
  Tela (uma ou várias), microfone e som do PC. Transcrição em português, <b>100% local</b>: nada sai da sua máquina.
</p>

<p align="center">
  <img alt="Windows 10/11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB">
  <img alt="OBS Studio 30+" src="https://img.shields.io/badge/OBS%20Studio-30%2B-302E31">
  <img alt="Whisper" src="https://img.shields.io/badge/transcri%C3%A7%C3%A3o-Whisper%20local-2E7D32">
  <img alt="Licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-lightgrey">
</p>

---

Quem passa o dia em reunião sabe: nem toda reunião é gravada, e quando é, nem sempre você tem acesso
à gravação. Este projeto transforma a **tecla da calculadora** do teclado (ou um atalho) num botão de
gravar:

| | O que acontece |
|---|---|
| **Aperta a tecla** | Começa em silêncio: só aparece uma **bolinha vermelha piscando** ao lado do relógio |
| **Aperta de novo** | A bolinha some, o vídeo é salvo e a transcrição começa em segundo plano (aviso discreto, sem som) |
| **Pronto** | Aviso "Transcrição pronta"; um clique abre o texto com o horário de cada fala |

```
[00:03:12] O primeiro ponto é o cronograma: a entrega da tela de pedidos ficou para sexta.
[00:03:20] O segundo são os chamados críticos da nota fiscal eletrônica.
```

## Destaques

- **Várias telas**: grava todas as telas conectadas no momento, lado a lado, como o Windows as organiza.
  Plugou ou tirou um monitor? Na próxima gravação já ajusta.
- **Seu áudio e o dos outros**: microfone e som do PC juntos, e também em faixas separadas no vídeo
  (útil para editar ou para saber quem falou o quê).
- **Transcrição local** com [faster-whisper](https://github.com/SYSTRAN/faster-whisper): sem nuvem, sem
  robô entrando na reunião, sem custo por minuto. Funciona sem internet depois de instalado.
- **Leve durante a reunião**: grava com o codificador de vídeo da placa (AMD, NVIDIA ou Intel) a 15 fps;
  a transcrição roda com prioridade baixa e uma de cada vez.
- **Funciona com qualquer app de reunião**: Teams, Meet, Zoom, Webex, ligação no navegador...

## Como funciona

```mermaid
flowchart LR
    T["Tecla da calculadora<br>ou atalho"] --> G["gravar.pyw"]
    G -- "websocket" --> O["OBS Studio<br>(escondido na bandeja)"]
    G --> B["bandeja.pyw<br>bolinha vermelha"]
    O --> V["vídeo .mkv"]
    V --> TR["transcrever.py<br>ffmpeg + Whisper"]
    TR --> R["Vídeos\Reunioes<br>.mp4 · .txt · .srt"]
```

O OBS faz a gravação; os scripts Python só dão as ordens a ele (pelo websocket local) e cuidam do resto.

## Instalação

**Precisa de:** Windows 10/11, [OBS Studio](https://obsproject.com/) 30 ou mais novo, Python 3.10+ e ffmpeg.
Se faltar algum, instale pelo `winget`:

```powershell
winget install OBSProject.OBSStudio
winget install Python.Python.3.13
winget install Gyan.FFmpeg
```

Depois baixe este repositório e rode o instalador (feche o OBS antes):

```powershell
git clone https://github.com/diegoheyy/gravador-reunioes.git
cd gravador-reunioes
powershell -ExecutionPolicy Bypass -File .\instalar.ps1
```

O instalador pode ser rodado de novo sem problema. Ele:

1. cria o ambiente Python (`.venv`) e instala as bibliotecas;
2. baixa o modelo de transcrição (cerca de 1,6 GB no `turbo`);
3. cria no OBS um perfil e uma coleção de cenas chamados **Reunioes**, sem mexer nos seus;
4. liga o websocket do OBS com uma senha aleatória, que fica só no seu PC;
5. cria o atalho **Gravar reuniao (liga-desliga)** e configura a **tecla da calculadora**.

| Opção | Para quê |
|---|---|
| `-Modelo small` | Modelo mais leve (cerca de 480 MB, transcreve uns 2x mais rápido, um pouco menos preciso) |
| `-SemTecla` | Não mexe na tecla da calculadora; use só o atalho |

> Sem tecla de calculadora no teclado? Fixe o atalho **Gravar reuniao (liga-desliga)** na barra de
> tarefas, ou copie-o para a Área de Trabalho e, no botão direito > Propriedades > *Tecla de atalho*,
> escolha uma combinação (ex.: Ctrl+Alt+G).

## Onde ficam as gravações

Em `%USERPROFILE%\Videos\Reunioes`, um trio por reunião, com a data e a hora do início:

| Arquivo | Conteúdo |
|---|---|
| `2026-12-15_09-30-00.mp4` | Vídeo. Faixa de áudio 1 = tudo junto, 2 = som do PC, 3 = microfone |
| `2026-12-15_09-30-00.txt` | Transcrição com o horário de cada fala |
| `2026-12-15_09-30-00.srt` | Legenda: abra o mp4 no VLC com o `.srt` ao lado |

Para transcrever um vídeo que já existe:

```powershell
.\.venv\Scripts\python.exe .\transcrever.py "C:\caminho\do\video.mp4"
```

## Quanto tempo leva a transcrição

Medido num notebook Ryzen 7 7730U (8 núcleos, sem placa de vídeo dedicada):

| Modelo | Velocidade | 1 h de reunião | Observação |
|---|---|---|---|
| `turbo` (padrão) | 1,8x o tempo real | cerca de 33 min | Mais preciso, aguenta melhor ruído e sotaque |
| `small` | 4,3x o tempo real | cerca de 14 min | Bom em áudio limpo |

Para trocar depois, mude `"modelo_whisper"` no [`config.json`](config.json) (e rode o instalador com
`-Modelo` para baixar o outro).

## Configuração

Tudo em [`config.json`](config.json):

| Chave | Padrão | O que é |
|---|---|---|
| `pasta_gravacoes` | `%USERPROFILE%\Videos\Reunioes` | Onde salvar (mude também em OBS > Configurações > Saída) |
| `fps` | `15` | Quadros por segundo. Reunião não precisa de mais |
| `largura_max_video` / `altura_max_video` | `3840` / `2160` | Acima disso o vídeo é reduzido (ex.: três telas lado a lado) |
| `modelo_whisper` | `turbo` | `turbo` ou `small` |
| `idioma` | `pt` | Idioma da reunião (`en`, `es`...) |
| `apagar_mkv_depois_de_converter` | `true` | Apaga o `.mkv` original depois de gerar o `.mp4` |

## Problemas comuns

<details>
<summary><b>Apertei a tecla e nada aconteceu</b></summary>

Se a janela da **Área de Trabalho Remota** (mstsc) ou de uma máquina virtual estiver na frente, a tecla
vai para a máquina remota. Clique numa janela do seu PC antes, ou use o atalho.
Teclados com software próprio (Logitech, Dell...) às vezes "sequestram" a tecla da calculadora:
desligue isso no software do teclado.
</details>

<details>
<summary><b>O vídeo saiu sem som</b></summary>

Veja o log do OBS (Ajuda > Arquivos de log). Se aparecer `Failed to initialize audio client: 80070057`,
o OBS foi aberto por um processo com restrições (o Python da Microsoft Store, por exemplo). O
`gravar.pyw` já abre o OBS pelo Explorer para evitar isso; se você abrir o OBS de outro jeito, feche e
deixe o gravador abri-lo.
</details>

<details>
<summary><b>A bolinha vermelha ficou escondida na setinha ^</b></summary>

Configurações > Personalização > Barra de tarefas > Outros ícones da bandeja > ligue "Gravando reunião".
</details>

<details>
<summary><b>Deu erro em algum passo</b></summary>

Os avisos de erro abrem o `gravador.log`, na pasta do projeto. É por ali que se descobre o que houve.
</details>

<details>
<summary><b>Quero desinstalar</b></summary>

```powershell
Remove-Item 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\AppKey\18'
Remove-Item 'HKCU:\Software\Classes\AppUserModelId\GravadorReunioes.App'
```

Depois apague a pasta do projeto. No OBS, o perfil e a coleção "Reunioes" podem ser removidos pelos
menus Perfil e Coleção de cenas.
</details>

## Arquivos

| Arquivo | Papel |
|---|---|
| [`gravar.pyw`](gravar.pyw) | Liga/desliga: abre o OBS se preciso, monta a cena com as telas atuais e grava ou para |
| [`bandeja.pyw`](bandeja.pyw) | Bolinha vermelha na bandeja com o tempo de gravação e o menu Parar |
| [`transcrever.py`](transcrever.py) | Converte para mp4 e gera `.txt` e `.srt` (fila, prioridade baixa) |
| [`comum.py`](comum.py) | Configuração, log, avisos do Windows e bipe de erro |
| [`instalar.ps1`](instalar.ps1) | Instalação e atualização |
| [`obs/`](obs) | Modelos do perfil e da coleção de cenas do OBS |
| [`gerar_icones.py`](gerar_icones.py) | Gera os ícones de `assets/` |

## Um lembrete importante

**Avise os participantes antes de gravar.** Gravar sem consentimento pode violar a LGPD, as regras
da sua empresa ou do cliente e a lei do seu país. A ferramenta é sua; a responsabilidade de usar com
transparência também.

## Licença

[MIT](LICENSE). Use, adapte e compartilhe à vontade.
