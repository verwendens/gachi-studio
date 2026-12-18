# Project State & Session Handoff — `gachi-studio`

Актуальный срез состояния проекта для продолжения работы (в том числе после `/compact`).

## 1. Репозиторий и окружение

* **Репозиторий (форк):** `origin -> https://github.com/verwendens/gachi-studio.git`
* **Upstream:** `upstream -> https://github.com/zalimannard/gachi-studio.git` (история оригинальных коммитов `3f05311`, `fdff522` сохранена).
* **Среда (Windows):**
  * `.venv` — Python `3.13.17`, установлены пакеты из `requirements.txt` (`numpy`, `scipy`, `soundfile`, `librosa`, `imageio-ffmpeg`, `matplotlib`, `onnxruntime`).
  * `ffmpeg` — встроенный `ffmpeg 9.0.2` из `imageio-ffmpeg` (автопоиск в `audio.find_ffmpeg()`).
  * `rubberband` — нативный `rubberband.exe 4.0.0` в `tools/rubberband/rubberband-4.0.0-gpl-executable-windows/` (автопоиск в `audio.find_rubberband()`).
  * Проверка: `.\gachi-cli.cmd doctor` и `.\.venv\Scripts\python.exe test_cli.py -v` (**8/8 тестов**).

## 2. Архитектура доработок (100% совместимость с `.gachi` v1)

| Модуль | Назначение |
| --- | --- |
| `audio.py` | Кроссплатформенный поиск `ffmpeg`/`rubberband`, дисковый кэш Rubber Band (`cache/rb/`), `render_array()`, `export_slice()`, `export_audio()` (WAV/OGG/MP3/FLAC/Opus). Формат `.gachi` v1 и `Clip` не изменены. |
| `separation.py` | Кроссплатформенная блокировка файлов (`msvcrt`/`fcntl`), Windows-пути для venv/cache, дисковый кэш минусовок `cached_stem()` (`cache/stems/`). |
| `analysis.py` | `analyze_track()` (BPM, биты, тональность, `detect_sections()`, такты, мелодия), `analyze_sample()` (обрезка тишины, слоги, питч, `best_tonal_slice`), `mix_diagnostics()` (RMS/Peak, `percentiles_db`, `top_peaks`, клиппинг). |
| `fx.py` | Pure NumPy/SciPy DSP: `reverb`, `delay` (темпо-синхронный ping-pong), `filter`/`sweep`, `drive`, `compress`, `pan`/`width`, `preverb`, `riser`, `reverse`, `fade`. |
| `arranger.py` | Декларативный JSON → `audio.Project`: `origin` по секциям, `clips`, `patterns` (`g`/`x`/`X`, `gain_ramp`, `pitch_ramp`, `lp_ramp`, `hp_ramp`, `pan_pattern`), `buildups` (`stages`, `allow_overlap`), `melodies`, `chains`, дисковый кэш запечённых FX-активов (`cache/fx/`), `auto_headroom_db`. |
| `visualize.py` | Headless PNG-таймлайн (`matplotlib` Agg, кэш шрифтов в `cache/matplotlib/`). |
| `cli.py` / `gachi-cli.cmd` | Команды: `doctor`, `bank`, `analyze`, `slice-sample`, `stem`, `build`, `highlight`, `inspect-project`, `demo`. |

## 3. Текущие результаты — ремикс «Сфера» (`mounts_1d.ogg`)

* **Исходник:** `work/mounts_1d.ogg` (игнорируется git; передаётся через `--song` или кладётся в `work/`). Инструментальная 16-секционная сюита в **D minor**, **117.454 BPM**, длительность `325.744 с` (вокала нет, `stem: "none"`).
* **Банк фраз (локально в `samples/`, в `.gitignore`):**
  * 6 встроенных фраз (`assets/`) + 20 фраз из каталога ZvukiPro (`samples/zvukipro/`) + 15 сглаженных естественно-затухающих микрочопов (`samples/chops/`, генерируются через `projects/sphere_mounts_1d/build_chops.py`).
* **Воспроизводимые скрипты (в git):** `projects/sphere_mounts_1d/` (`build_chops.py`, `make_remix.py`, `export_highlights.py`).
* **Готовые рендеры v5 (в `out/mounts_1d_gachi/`, в `.gitignore`):**
  * Полный трек: `mounts_1d_gachi.ogg`, `mounts_1d_gachi.wav`, `mounts_1d_gachi.gachi` (`roundtrip_verified: true`, 528 клипов, Peak `-0.5 dBFS`, 0 клиппирующих сэмплов), `mounts_1d_gachi_timeline.png`.
  * 4 нарезки для шеринга (`out/mounts_1d_gachi/highlights/`, MP3 192k + OGG):
    1. `01_bells_gachi_melody` (19.05 с) — колокольчики + мелодия Билли.
    2. `02_drum_drop_1_2_3` (34.40 с) — `ATTENTION!` + вокальный райзер + разгон шлепков → `1, 2, 3!` → первый дроп барабанов.
    3. `03_funky_club_breakdown` (18.20 с) — клубный фанк-брейкдаун с пинг-понг дилеем и питч-риффами `BOY!`/`YAH!`.
    4. `04_grand_finale_drop` (23.50 с) — старт строго с `1, 2, 3!` → гранд-финал с пробивными шлепками (`FX_GROOVE_SLAP`) и глубоким естественным `HAAAAA` (`D4`/`A3`) → соборная концовка `Welcome to the club, buddy!`.

## 4. Превентивные пометки и правила продюсирования (выявлено в сессии)

1. **Никаких оборванных слов:** нельзя резать слово из середины слитной фразы (как `Boy` из `Boy-next-door`) с коротким 2 мс хвостом. Всегда брать слова из естественных окончаний фраз (`Come on, college BOY!`, `...now, BOY!`, последнее `MOVE!`) и обрабатывать косинусным `fade-out` 35–95 мс (встроено в `cli.py slice-sample --fade-out` и `build_chops.py`). В `buildups` для слов обязательно указывать `"allow_overlap": true`, чтобы быстрые доли не обрубали слово.
2. **Рабочий диапазон питч-шифта вокала:** для `ahhhhhhh` (`D#4`) и `haaaaa` (`C#4`) держаться в пределах `-5..+6` полутонов. Подъём `+8` пт (например `A4` на `haaaaa`) звучит неестественно пискляво — опускать на октаву (`A3`, `-3.8` пт).
3. **Хедрум и точечная громкость:** сухие шлепки и шёпотные фразы имеют огромный крест-фактор (16–25 дБ), из-за чего `auto_headroom_db` просаживает весь трек на 5–8 дБ. На акценты, шлепки и разгоны обязательно вешать `drive` + `compress` (`FX_GROOVE_SLAP`, `FX_BUILD_SLAP`, `FX_ATTENTION`) и контролировать `percentiles_db` + `top_peaks` в отчёте `cli.py build`.
4. **Модульные игровые OST-треки:** не склеивать принудительно все паузы между секциями, если пользователь этого не просит — естественные паузы между оркестровыми частями важны. Вместо этого использовать `detect_sections()` + параметр `origin` на каждую секцию, чтобы сетка BPM не плыла через паузы.
5. **Подводки к дропам:** никогда не делать ролл шлепков с плоской громкостью и питчем — всегда использовать `buildups` с ускорением (`1/4 → 1/8 → 1/16 → 1/32`), `gain_ramp`, `pitch_ramp`, `lp_ramp`, `pan_pattern`, плюс вокальный `riser` и резкую паузу в 1 долю перед отсчётом `1, 2, 3!`.
6. **Совместимость `.gachi` v1:** не добавлять новых полей в `audio.Clip` и не менять `version: 1`. Все DSP-эффекты запекать в `project.bank`, `trim_out` строго ограничивать `min(asset.seconds, ...)` и проверять каждый релиз флагом `--verify-roundtrip`.
7. **Синхронизация с upstream:** перед слиянием изменений из `upstream/main` проверять совместимость `.gachi` v1 и прогонять `test_cli.py` (`git fetch upstream` и `git rebase upstream/main`).

## 5. План дальнейшей работы (Backlog)

* [ ] Проверить `neural_stem` (`MDX-Net` + `onnxruntime`) на реальном треке с вокалом (на `mounts_1d.ogg` вокала не было, поэтому нейросетевой путь пока не тестировался на реальном миксе).
* [ ] Использовать `cli.py analyze` (`sections`) и кэшированный конвейер (`cache/rb/`, `cache/fx/`) как шаблон для новых ремиксов других OST и вокальных треков.
* [ ] Опционально: добавить быстрый консольный проигрыватель для Windows (`play` в `cli.py` через `winsound` / `sounddevice`) для мгновенного прослушивания срезов пользователем прямо из терминала.
