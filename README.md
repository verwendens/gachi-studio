# Gachi Studio

> **Форк [`zalimannard/gachi-studio`](https://github.com/zalimannard/gachi-studio)** с поддержкой **Windows**, **headless CLI** для автоматизации и ИИ-агентов, модулем **аудиоанализа**, **декларативным JSON-аранжировщиком**, **студийными DSP-эффектами** и **дисковым кэшированием** — при сохранении **100% совместимости** с оригинальным GNOME-редактором и форматом проектов `.gachi` (v1).

### Что добавлено в форке

* **Windows и кроссплатформенный headless CLI (`cli.py`, `gachi-cli.cmd`):** полный цикл сборки, анализа, рендера (`WAV`/`OGG`/`MP3`/`FLAC`/`Opus`), нарезки хайлайтов и визуализации таймлайна в PNG без GTK 4.
* **Аудиоанализ (`analysis.py`):** определение BPM, сетки битов, тональности, модульных секций (`detect_sections`), мелодии (`pyin`), активных границ/слогов/базовой ноты сэмплов и диагностика микса (RMS/Peak, `percentiles_db`, `top_peaks`, клиппинг).
* **Декларативный JSON-аранжировщик (`arranger.py`):** сборка `.gachi` v1 из JSON — клипы, секционные `origin`, ритмические паттерны (`g`/`x`/`X`, `gain_ramp`, `pitch_ramp`, `lp_ramp`, `pan_pattern`), многоступенчатые разгоны (`buildups`), мелодические линии (`melodies`), цепочки (`chains`) и `auto_headroom_db`.
* **Студийные DSP-эффекты (`fx.py`):** чистый NumPy/SciPy-тракт — `reverb`, темпо-синхронный ping-pong `delay`, `filter`/`sweep`, `drive`, `compress`, `pan`/`width`, `preverb`, непрерывный питч-райзер `riser`, `reverse`, `fade`. Все эффекты запекаются в банк проекта `.gachi` v1.
* **Производительность и воспроизводимость:** дисковый кэш Rubber Band (`cache/rb/`), FX (`cache/fx/`) и стемов (`cache/stems/`), проверка roundtrip (`--verify-roundtrip`), автотесты (`test_cli.py`) и пример полного ремикс-проекта ([`projects/sphere_mounts_1d/`](projects/sphere_mounts_1d/)).

Подробнее о работе через CLI см. [Windows и Headless CLI](#windows-и-headless-cli-агентский-конвейер), [AGENT_CLI.md](AGENT_CLI.md) и [PROJECT_STATE.md](PROJECT_STATE.md).

---

## Настольный редактор (оригинал для GNOME)

Настольный редактор ремиксов для GNOME на GTK 4 и libadwaita. Окно и таймлайн следуют светлому или тёмному оформлению системы. Запускается командой `./gachi-studio` из этой папки. При первом открытии загружается 16-секундный демопроект. Пробел запускает и останавливает воспроизведение.

![Демопроект в светлом окне Gachi Studio. Слева библиотека фраз, справа звуковая дорожка и клипы на таймлайне.](docs/screenshots/overview.png)

## Первый ремикс

1. Нажмите **Открыть трек**. Можно выбрать аудиофайл или видео, в том числе WebM. Редактор возьмёт первую звуковую дорожку.
2. В меню **Минус** выберите способ обработки. Стереофильтр ослабляет звук в центре панорамы и может затронуть инструменты. Для моно и сложных записей есть **Выделить минус нейросетью**. MDX-Net при первом запуске скачивает модель и при необходимости ONNX Runtime. Обработка выполняется на компьютере. Если минус уже есть, загрузите файл с тем же началом, что у оригинала.
3. Щёлкните на таймлайне и выберите **С голосом** или **Без голоса**. Переключение действует до следующей метки или конца песни. Чтобы убрать вокал на всю песню, поставьте курсор в начало. Правый клик на участке строки «Вокал» удаляет метку в его начале.
4. Перетащите фразу из библиотеки в нужное место. Двойной клик вставляет её в позицию курсора. Для привязки к биту задайте BPM и включите сетку. Кнопка ▶ в библиотеке позволяет прослушать сэмпл отдельно.
5. Перетащите клип для смещения или потяните за правый край для растяжения. В панели снизу можно точно задать время, длину, громкость, высоту в полутонах и границы обрезки в исходной записи. Длина и высота регулируются независимо.
6. **Сохранить** записывает проект `.gachi` со всеми звуками. **Экспорт WAV** создаёт стереоремикс PCM 16 бит, 44,1 кГц. Предпрослушивание и экспорт используют один микшер.

## Фразы

В комплект входят шесть оригинальных записей: **Boy next door**, **That’s amazing**, **Welcome to the club, buddy**, **Attention**, **Billy · 1, 2, 3** и **Come on, college boy**. Все шесть доступны офлайн с первого запуска. Демо использует записи с исходной длительностью и высотой голоса. Для своих файлов нажмите **Импорт фраз…**.

Сохранённые в предыдущей версии проекты открываются со своим встроенным звуком. Чтобы добавить в такой проект новые записи, выберите **Gachi-пак → Добавить встроенные фразы**.

Источник оригинальных записей — [ZvukiPro, подборка «Звуки Гачимучи»](https://zvukipro.com/nevsem/2915-zvuki-gachimuchi.html).

## Запуск на Arch Linux

Нужны Python 3.11+, GTK 4.12+, libadwaita 1.5+, PyGObject, Pycairo, NumPy, FFmpeg, Rubber Band и SDL2. Команда для установки недостающих пакетов:

```sh
sudo pacman -S --needed python gtk4 libadwaita python-gobject python-cairo python-numpy ffmpeg rubberband sdl2-compat
```

Запуск с уже сохранённым проектом:

```sh
./gachi-studio /путь/к/ремиксу.gachi
```

Дополнительный нейросетевой режим проверяет контрольную сумму модели и сохраняет её в `~/.cache/gachi-studio/`. При наличии системного пакета `python-onnxruntime-cpu` использует его. Иначе при первом включении создаёт отдельное виртуальное окружение и устанавливает ONNX Runtime из PyPI. Источник весов — [UVR-MDX-NET-Inst_HQ_3](https://huggingface.co/notabilia/uvr5-models/blob/94440723d4f98c98e1b767f7a20786a99e651ca3/UVR-MDX-NET-Inst_HQ_3.onnx).

## Горячие клавиши

| Действие | Клавиши |
| --- | --- |
| Воспроизведение или пауза | Пробел |
| В начало | Home |
| Открыть трек / проект | Ctrl+O / Ctrl+Shift+O |
| Сохранить / сохранить как | Ctrl+S / Ctrl+Shift+S |
| Экспорт WAV | Ctrl+E |
| Дублировать / удалить фразу | Ctrl+D / Delete |
| Отменить / повторить | Ctrl+Z / Ctrl+Shift+Z |

## Windows и Headless CLI (агентский конвейер)

Движок и формат `.gachi` (v1) работают кроссплатформенно, включая Windows, без GTK 4 — через CLI и декларативный JSON-аранжировщик.

### Быстрый старт (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

* `ffmpeg` подтягивается автоматически через `imageio-ffmpeg` (или берётся из `PATH` / `GACHI_FFMPEG`).
* Для time-stretch и pitch-shift положите нативный `rubberband.exe` (и `sndfile.dll`) в `tools/rubberband/` (или укажите `GACHI_RUBBERBAND` / `PATH`).
* Проверка окружения и автотесты:

```powershell
.\gachi-cli.cmd doctor
.\.venv\Scripts\python.exe test_cli.py -v
```

### Основные команды CLI

```powershell
.\gachi-cli.cmd analyze track.ogg --json work/track_analysis.json
.\gachi-cli.cmd bank --dir samples/ --json work/bank.json
.\gachi-cli.cmd build work/remix.json --out-gachi out/remix.gachi --out-ogg out/remix.ogg --timeline out/timeline.png --verify-roundtrip
.\gachi-cli.cmd highlight out/remix.wav --slice 60.0:85.0 --out out/clip.mp3 --out out/clip.ogg
```

### Документация и примеры

* Полное руководство по CLI, JSON-аранжировщику и DSP-эффектам: [AGENT_CLI.md](AGENT_CLI.md)
* Состояние проекта, правила продюсирования и план развития: [PROJECT_STATE.md](PROJECT_STATE.md)
* Пример полного воспроизводимого ремикс-конвейера: [`projects/sphere_mounts_1d/`](projects/sphere_mounts_1d/)
