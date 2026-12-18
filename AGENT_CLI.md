# Agent & Headless CLI Guide for Gachi Studio

Надстройка над звуковым движком Gachi Studio для кроссплатформенной (включая Windows) и программной работы без GTK 4, с сохранением 100% совместимости формата `.gachi` (v1) с оригинальным приложением для Linux.

## Команды CLI

Запуск из папки репозитория:

```powershell
.\.venv\Scripts\python.exe cli.py <команда> [аргументы]
```

* `doctor` — проверка Python-модулей, `ffmpeg` и `rubberband`.
* `bank [--dir DIR] [--file FILE] [--json OUT]` — анализ всех фраз в банке: длительность, точные границы без тишины (`active_start`/`active_end`), субсегменты/слоги, громкость (RMS/Peak), базовая нота и лучший тональный участок (`best_tonal_slice`) для мелодического питч-шифта.
* `analyze <audio> [--json OUT] [--bpm-hint N] [--no-melody]` — анализ трека: BPM, биты, `beat_offset`, стереоширина (`fast_stem_viable`), тональность, модульные секции (`sections` с точными `origin`), энергия по тактам, переходы и извлечённые ноты мелодии.
* `slice-sample <audio> --out-dir DIR [--ranges 0.1:0.4,0.5:1.0] [--fade-in 6] [--fade-out 40]` — нарезка длинной записи на отдельные сэмплы с плавными косинусными фейдами.
* `stem <audio> --method fast|neural --out stem.wav` — выделение минуса с кэшированием на диск (`cache/stems/`).
* `build <remix.json> [--out-gachi out.gachi] [--out-wav out.wav] [--out-ogg out.ogg] [--timeline out.png] [--slice 10:25] [--verify-roundtrip]` — сборка ремикса из декларативного JSON-файла (с дисковым кэшем Rubber Band `cache/rb/` и FX `cache/fx/`), рендер аудио/проекта/таймлайна и диагностика микса (перцентили громкости `percentiles_db`, топ-5 самых громких секунд `top_peaks`, клиппинг).
* `highlight <audio_or_gachi> --slice START:END --out out.mp3 [--out out.ogg] [--fade-in 0.08] [--fade-out 0.40] [--peak-db -0.8]` — быстрая нарезка и нормализация фрагмента для шеринга.
* `inspect-project <file.gachi> [--timeline out.png] [--out-audio out.wav]` — инспекция, визуализация или экспорт существующего проекта `.gachi`.
* `demo [--out-dir out/demo]` — самопроверка движка на встроенном демопроекте.

## Формат JSON-аранжировки (`remix.json`)

```json
{
  "title": "My Gachi Remix",
  "song": "path/to/track.ogg",
  "stem": "fast",
  "bpm": 128.0,
  "beat_offset": 0.05,
  "music_db": -3.5,
  "auto_headroom_db": -0.8,
  "bank": {
    "include_stock": true,
    "dirs": ["./samples"],
    "files": {
      "slap": {"path": "./samples/slap.wav", "name": "Slap", "base_note": "C3"}
    }
  },
  "vocal_marks": [
    {"beat": 0, "instrumental": false},
    {"beat": 16, "instrumental": true}
  ],
  "clips": [
    {
      "asset": "boy-next-door",
      "origin": 0.0,
      "beat": 16,
      "auto_trim": true,
      "beats": 2.0,
      "pitch": 0,
      "target_rms_db": -14.0
    }
  ],
  "patterns": [
    {
      "asset": "billy-one-two-three",
      "segment": 0,
      "start_beat": 16,
      "step_beats": 0.25,
      "steps": "x..g.x.X.x.g.X..",
      "repeat": 2,
      "duration_beats": 0.25,
      "gain": -5.0,
      "ghost_gain": -11.0,
      "gain_ramp": [-14.0, -4.0],
      "pitch_ramp": [-2.0, 4.0]
    }
  ],
  "buildups": [
    {
      "asset": "chop-slap",
      "origin": 142.665,
      "start_beat": 24.5,
      "stages": [
        {"beats": 4.0, "step_beats": 1.0},
        {"beats": 4.0, "step_beats": 0.5},
        {"beats": 2.0, "step_beats": 0.25},
        {"beats": 1.5, "step_beats": 0.125}
      ],
      "allow_overlap": false,
      "gain_ramp": [-14.0, 1.5],
      "pitch_ramp": [-3.0, 6.0],
      "lp_ramp": [900.0, 17000.0],
      "pan_pattern": [-0.45, 0.45],
      "fx": [
        {"type": "drive", "amount": 2.5},
        {"type": "compress", "threshold_db": -16.0, "ratio": 5.0}
      ],
      "curve": 1.35
    }
  ],
  "melodies": [
    {
      "asset": "boy-next-door",
      "use_best_tonal_slice": true,
      "start_beat": 24,
      "gain": -5.0,
      "notes": [
        [0.0, 0.5, "E3"],
        [0.5, 0.5, "G3"],
        [1.0, 1.0, "A3"]
      ]
    }
  ],
  "chains": [
    {
      "start_beat": 32,
      "gap_beats": 0.125,
      "auto_trim": true,
      "items": ["attention", "welcome-to-the-club"]
    }
  ]
}
```

## DSP-эффекты (`fx.py`)

Любой элемент (`clips`, `patterns`, `buildups`, `melodies`) поддерживает массив `"fx": [...]`. Обработанное аудио (включая хвосты реверба/дилея и pre-verb) кэшируется как обычный актив внутри `.gachi` v1:

* `reverb` — стерео-реверберация (`mix`, `decay`, `damp`, `predelay_ms`, `hp_hz`, `lp_hz`, `tail_sec`).
* `delay` — темпо-синхронный или пинг-понг дилей (`beats`/`ms`, `feedback`, `mix`, `ping_pong`, `taps`).
* `filter` / `sweep` — Butterworth HP/LP фильтр и плавная фильтрация (`lp_sweep`, `hp_sweep`).
* `drive` — мягкая `tanh`-сатурация (`amount`, `mix`, `tone_hz`).
* `compress` — компрессор + мягкий лимитер пиков (`threshold_db`, `ratio`, `makeup_db`, `ceiling_db`).
* `pan` — панорамирование (`pan` от `-1` до `1`) и ширина стерео (`width`).
* `preverb` — обратная реверберация перед атакой фразы (`swell_sec`, `decay`, `mix`).
* `riser` — непрерывный питч-райзер с открытием фильтра и крещендо (`semitones`, `lp_start`, `lp_end`, `curve`).
* `reverse`, `fade` — реверс и косинусные фейды (`in_ms`, `out_ms`).

