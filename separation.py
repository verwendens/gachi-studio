"""Optional MDX-Net instrumental separation on the local CPU."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import importlib.util
import os
import subprocess
import sys
import urllib.request
import venv

import numpy as np
from audio import Asset, atomic_path, fast_stem, run

MODEL = 'UVR-MDX-NET-Inst_HQ_3.onnx'
URL = 'https://huggingface.co/notabilia/uvr5-models/resolve/94440723d4f98c98e1b767f7a20786a99e651ca3/' + MODEL
DIGEST = '317554b07fe1ea5279a77f2b1520a41ea4b93432560c4ffd08792c30fddf9adc'


def model_output(data, session, progress):
    fft_size, hop, steps, bins = 6144, 1024, 256, 3072
    size = hop * (steps - 1)
    guard = 16 * hop
    stride = size - 2 * guard
    window = np.hanning(fft_size + 1)[:-1].astype(np.float32)
    offsets = np.arange(steps)[:, None] * hop + np.arange(fft_size)
    normalizer = np.zeros(size + fft_size, np.float32)
    for k in range(steps):
        normalizer[k*hop:k*hop+fft_size] += window**2
    padded = np.pad(data, ((guard, size), (0, 0)))
    result = np.empty_like(data)
    in_name = session.get_inputs()[0].name
    for start in range(0, len(data), stride):
        chunk = np.pad(padded[start:start+size], ((fft_size//2, fft_size//2), (0, 0)), mode='reflect')
        spectrum = np.fft.rfft(chunk[offsets] * window[None, :, None], axis=1)
        stereo = spectrum[:, :bins, :].transpose(2, 1, 0)
        model_in = np.stack((stereo.real, stereo.imag), axis=1).reshape(1, 4, bins, steps).astype(np.float32)
        model_in[:, :, :3] = 0
        pred = session.run(None, {in_name: np.ascontiguousarray(model_in)})[0][0]
        output_spec = (pred[::2] + 1j * pred[1::2]).transpose(2, 1, 0)
        blocks = np.fft.irfft(np.pad(output_spec, ((0, 0), (0, 1), (0, 0))), n=fft_size, axis=1)
        output = np.zeros((size + fft_size, 2), np.float32)
        for k, block in enumerate(blocks):
            output[k*hop:k*hop+fft_size] += block * window[:, None]
        count = min(stride, len(data)-start)
        sl = slice(fft_size//2 + guard, fft_size//2 + guard + count)
        result[start:start+count] = output[sl] / normalizer[sl, None] * 1.022
        progress(round(100 * (start + count) / len(data)))
    return result


def cache_dir():
    if env_cache := os.environ.get('XDG_CACHE_HOME'):
        return Path(env_cache) / 'gachi-studio'
    if os.name == 'nt':
        local_repo = Path(__file__).resolve().parent / 'cache'
        if local_app := os.environ.get('LOCALAPPDATA'):
            target = Path(local_app) / 'gachi-studio' / 'cache'
            try:
                target.mkdir(parents=True, exist_ok=True)
                return target
            except OSError:
                return local_repo
        return local_repo
    return Path.home() / '.cache' / 'gachi-studio'


@contextmanager
def _file_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            lock.seek(0, os.SEEK_END)
            if lock.tell() == 0:
                lock.write(b'0')
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            from fcntl import flock, LOCK_EX
            flock(lock, LOCK_EX)
            yield


def installed_model(directory):
    path = directory / MODEL
    if path.is_file():
        with path.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() == DIGEST:
                return path
    with atomic_path(path) as tmp, urllib.request.urlopen(URL, timeout=45) as src:
        h = hashlib.sha256()
        with tmp.open('wb') as out:
            while chunk := src.read(1024 * 1024):
                h.update(chunk)
                out.write(chunk)
        if h.hexdigest() != DIGEST:
            raise ValueError('Не удалось проверить загруженную модель. Повторите загрузку.')
    return path


def neural_stem(asset, progress=lambda n: None):
    directory = cache_dir()
    directory.mkdir(parents=True, exist_ok=True)
    with _file_lock(directory / 'setup.lock'):
        python = sys.executable
        if not importlib.util.find_spec('onnxruntime'):
            env = directory / f'runtime-{sys.version_info.major}.{sys.version_info.minor}'
            python = str(env / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python'))
            if not (env / 'ready-v1').exists():
                venv.EnvBuilder(with_pip=True, system_site_packages=True).create(env)
                run([python, '-m', 'pip', '--disable-pip-version-check', 'install',
                     '--only-binary=:all:', 'onnxruntime==1.26.0'])
                (env / 'ready-v1').touch()
        model = installed_model(directory)
    with TemporaryDirectory() as work:
        source, out = Path(work) / 'song.npy', Path(work) / 'stem.npy'
        np.save(source, asset.data, allow_pickle=False)
        with (Path(work) / 'errors').open('w+') as errors:
            with subprocess.Popen([python, __file__, str(source), str(out), str(model)],
                                  stdout=subprocess.PIPE, stderr=errors, text=True) as proc:
                for line in proc.stdout:
                    if line.strip().isdigit():
                        progress(int(line))
                if proc.wait():
                    errors.seek(0)
                    raise ValueError(errors.read()[-1500:] or 'Ошибка разделения')
        return Asset('Минус · MDX-Net', np.load(out, allow_pickle=False))


def cached_stem(asset, method='fast', cache_root=None, progress=lambda n: None):
    """Compute or reuse a cached instrumental stem for an Asset."""
    if method not in ('fast', 'neural'):
        raise ValueError(f'Неизвестный метод выделения минуса: {method}')
    root = Path(cache_root) if cache_root else (cache_dir() / 'stems')
    root.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(method.encode() + b':' + asset.data.tobytes()).hexdigest()[:24]
    cached_path = root / f'{method}-{digest}.npy'
    label = 'Стереофильтр' if method == 'fast' else 'Минус · MDX-Net'
    if cached_path.is_file():
        progress(100)
        return Asset(label, np.load(cached_path, allow_pickle=False))
    stem = fast_stem(asset, progress) if method == 'fast' else neural_stem(asset, progress)
    with atomic_path(cached_path) as tmp:
        with tmp.open('wb') as f:
            np.save(f, stem.data, allow_pickle=False)
    return stem


if __name__ == '__main__':
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = min(6, os.cpu_count() or 2)
    session = ort.InferenceSession(sys.argv[3], options, providers=['CPUExecutionProvider'])
    separated = model_output(np.load(sys.argv[1], mmap_mode='r', allow_pickle=False),
                             session, lambda n: print(n, flush=True))
    np.save(sys.argv[2], separated, allow_pickle=False)
