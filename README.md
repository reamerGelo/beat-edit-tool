# beat-edit 🎵✂️

Ferramenta de linha de comando para montar **edits verticais (1080×1920)
sincronizadas na batida da música** — pensada para edits de anime/TikTok:
cada corte cai numa batida, o personagem fica centralizado no
enquadramento e o áudio original entra sem deslocamento.

Sem dependências pesadas: só Python 3.10+ (biblioteca padrão) e
[ffmpeg](https://ffmpeg.org/) no PATH. A detecção de BPM usa envelope de
onset + autocorrelação sobre o áudio decodificado pelo ffmpeg.

## Instalação

```bash
git clone https://github.com/reamerGelo/beat-edit-tool.git
cd beat-edit-tool
pip install .
```

Ou rode direto da pasta, sem instalar:

```bash
python3 -m beat_edit --help
```

Pré-requisito: `ffmpeg` instalado (`ffmpeg -version` para conferir).

## Uso

### 1. Analisar a música (BPM + batidas)

```bash
beat-edit analyze musica.mp3
```

```json
{
  "bpm": 156.0,
  "duration": 21.176,
  "beats": [0.315, 0.7, 1.085, "..."]
}
```

### 2. Gerar o plano de cortes

```bash
beat-edit plan musica.mp3 clip1.mp4 clip2.mp4 clip3.mp4 -o plano.json
```

O plano lista cada segmento (clip, início, fim, duração). Cortes só
acontecem em batidas e os clips entram em rodízio. Use
`--beats-per-cut 2` para cortar a cada duas batidas (planos mais longos
nas partes calmas).

### 3. Renderizar a edit

```bash
beat-edit render musica.mp3 clip1.mp4 clip2.mp4 clip3.mp4 -o edit.mp4
```

Cada clip é recortado no centro para 9:16 (personagem no meio do
enquadramento, sem sair do quadro), redimensionado para 1080×1920 com
lanczos, cortado na duração do segmento e concatenado. Saída em H.264
CRF 18 + AAC 192k, pronta para postar.

## Como funciona

1. **Decodificação** — o ffmpeg converte o áudio para PCM mono 22.050 Hz.
2. **Envelope de onset** — aumento de energia quadro a quadro (~23 ms).
3. **BPM** — autocorrelação do envelope entre 60 e 180 BPM, com leve
   preferência por tempos próximos de 120 BPM.
4. **Grade de batidas** — a fase da grade é a que soma mais onsets.
5. **Plano** — um segmento por batida (ou a cada N batidas), clips em
   rodízio, segmentos curtos demais fundidos.
6. **Render** — crop central 9:16 + scale 1080×1920 por segmento,
   concatenação e mux com o áudio original.

## Testes

```bash
python3 -m unittest discover -s tests -v
```

Os testes geram áudio sintético (cliques em 90/120 BPM) e um clip de
teste com o próprio ffmpeg, e conferem BPM detectado, cortes nas
batidas e o formato final 1080×1920.

## Limitações

- A sincronia é calculada matematicamente: ouça o resultado antes de
  postar, principalmente em músicas com rubato ou intro sem batida.
- O crop é central fixo; clips com o personagem muito na borda podem
  precisar de ajuste manual antes.
- Um clip fonte é usado desde o início dele em cada segmento.

## Licença

MIT — veja [LICENSE](LICENSE).
