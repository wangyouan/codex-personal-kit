"""Local transcription, immutable source copy and per-recording provenance."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import sys
import sysconfig
import tempfile
from datetime import datetime, timezone


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def save(path, data):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def stamp(seconds):
    t = int(seconds)
    return f'{t // 3600:02}:{t // 60 % 60:02}:{t % 60:02}'


def configure_libraries(libs, device):
    """Use the interpreter's packages unless an explicit extension directory is supplied."""
    roots = [Path(sysconfig.get_path('purelib'))]
    if libs is not None:
        libs = libs.resolve()
        sys.path.insert(0, str(libs))
        roots.insert(0, libs)
    handles = []
    if device == 'cuda' and os.name == 'nt':
        # Keep DLL handles alive during lazy decoding. Never mix in leftover temp DLLs.
        bins = [folder for root in roots for folder in sorted(root.glob('nvidia/*/bin'))
                if folder.is_dir()]
        for folder in reversed(bins):
            os.environ['PATH'] = str(folder) + os.pathsep + os.environ.get('PATH', '')
            handles.append(os.add_dll_directory(str(folder)))
    return handles


def main():
    p = argparse.ArgumentParser(description=__doc__)
    checks = p.add_mutually_exclusive_group()
    checks.add_argument('--check', action='store_true', help='Check the runtime and required model files')
    checks.add_argument('--check-runtime', action='store_true', help='Check packages and device only')
    p.add_argument('--libs', type=Path, help='Optional directory of additional audio packages')
    p.add_argument('--model', type=Path, default=Path(tempfile.gettempdir()) / 'lv-whisper-turbo')
    p.add_argument('--input', type=Path)
    p.add_argument('--output-dir', type=Path)
    p.add_argument('--prompt', default='请使用简体中文。')
    p.add_argument('--device', choices=['cuda', 'cpu'], default='cuda')
    a = p.parse_args()
    problems = []
    if a.libs is not None and not a.libs.is_dir():
        problems.append(f'指定的音频依赖目录不存在：{a.libs}')
    handles = configure_libraries(a.libs, a.device)

    if not a.check_runtime:
        for name in ('model.bin', 'config.json', 'tokenizer.json', 'vocabulary.json'):
            path = a.model / name
            if not path.is_file() or path.stat().st_size == 0:
                problems.append(f'模型文件缺失或为空：{path}')

    modules = {}
    for name in ('av', 'ctranslate2', 'faster_whisper'):
        try:
            module = importlib.import_module(name)
            if not getattr(module, '__version__', None):
                raise ImportError('组件不完整，未找到版本信息')
            modules[name] = module
        except (ImportError, OSError, RuntimeError) as exc:
            problems.append(f'{name} 导入失败 ({type(exc).__name__})：{exc}')

    gpu_count = None
    if a.device == 'cuda' and 'ctranslate2' in modules:
        try:
            gpu_count = modules['ctranslate2'].get_cuda_device_count()
            if not gpu_count:
                problems.append('无可用 CUDA 设备；如需 CPU，明确指定 --device cpu')
        except (AttributeError, OSError, RuntimeError) as exc:
            problems.append(f'CUDA 检查失败：{exc}')
    if problems:
        p.error(f'{sys.executable} ({sys.version.split()[0]})\n' + '\n'.join(problems))

    av, faster_whisper = modules['av'], modules['faster_whisper']
    print(json.dumps({'python': sys.version, 'executable': sys.executable,
                      **{name: module.__version__ for name, module in modules.items()},
                      'device': a.device, 'cuda_devices': gpu_count,
                      'model': None if a.check_runtime else str(a.model)}, ensure_ascii=False), flush=True)
    if a.check or a.check_runtime:
        return
    if not a.input or not a.output_dir:
        p.error('--input and --output-dir are required')
    source = a.input.resolve(strict=True)
    base = a.output_dir.resolve()
    base.mkdir(parents=True, exist_ok=True)
    prefix = base / source.stem
    out = Path(str(prefix) + '_transcript.json')
    txt = Path(str(prefix) + '_转录.txt')
    done = Path(str(prefix) + '_完成.json')
    provenance = Path(str(prefix) + '_来源与校验.json')
    source_hash = digest(source)
    if done.exists():
        prior = json.loads(done.read_text(encoding='utf-8'))
        if prior['source_sha256'] != source_hash or not out.exists() or not txt.exists():
            raise RuntimeError('已完成标记与输入或输出不一致，请人工核查')
        print('SKIP: 已完成，保留现有文件', flush=True)
        return
    if out.exists() or txt.exists() or provenance.exists():
        raise RuntimeError('已有未完成输出；为避免覆盖，停止。请核查或另选输出目录。')
    archive = base / '原始录音' / source.name
    archive.parent.mkdir(exist_ok=True)
    if archive.exists():
        if digest(archive) != source_hash:
            raise RuntimeError('归档目录有同名但内容不同的录音，停止')
    else:
        shutil.copy2(source, archive)
    if digest(archive) != source_hash:
        raise RuntimeError('复制后哈希不一致')
    save(provenance, {'source': str(source), 'archive': str(archive),
                     'sha256': source_hash, 'copy_verified': True,
                     'archived_at_utc': datetime.now(timezone.utc).isoformat()})
    with av.open(str(archive)) as container:
        duration = container.duration / av.time_base if container.duration else None
    model = faster_whisper.WhisperModel(str(a.model), device=a.device,
                                        compute_type='float16' if a.device == 'cuda' else 'int8')
    segments, info = model.transcribe(str(archive), language='zh', beam_size=5,
                                      vad_filter=True, condition_on_previous_text=False,
                                      initial_prompt=a.prompt)
    rows = []
    with txt.open('x', encoding='utf-8') as f:
        f.write(f'录音：{source.name}\n自动转录，未逐句人工听校；未识别说话人；时间戳相对本段录音。\n\n')
        for segment in segments:
            if segment.end < segment.start or (rows and segment.start < rows[-1]['start']):
                raise RuntimeError('时间戳异常，请核查输出')
            rows.append({k: getattr(segment, k) for k in
                         ['start', 'end', 'text', 'avg_logprob', 'no_speech_prob']})
            f.write(f'[{stamp(segment.start)}–{stamp(segment.end)}] {segment.text.strip()}\n')
            f.flush()
            if len(rows) % 40 == 0:
                print('PROGRESS', stamp(segment.end), flush=True)
    save(out, {'source': str(archive), 'duration': duration, 'model': str(a.model),
               'language': info.language, 'prompt': a.prompt, 'segments': rows})
    save(done, {'source_sha256': source_hash, 'segments': len(rows),
                'finished_at_utc': datetime.now(timezone.utc).isoformat(),
                'review_required': True})
    print('DONE', len(rows), 'segments; 仍需文字核查', flush=True)


if __name__ == '__main__':
    main()
