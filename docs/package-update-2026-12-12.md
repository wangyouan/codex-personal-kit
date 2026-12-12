# Python and Stata package checks, 2026-12-12

The tests below used local copies, synthetic inputs and Windows x64. This update covered research, citation and audio packages for the Python and Stata workflows. The Python interpreter, Stata executable, the system CUDA installation and R were unchanged. Preserve the original environment for exact replication.

## Python environments

The two environments have incompatible pandas requirements. [WRDS 3.5.0](https://pypi.org/pypi/wrds/3.5.0/json) requires pandas 2.2.x. [PyFixest 0.70.1](https://pypi.org/project/pyfixest/0.70.1/) requires pandas 2.3.3 or later. Both environments passed `pip check` and use Python 3.12.13.

| Workload | Interpreter selection | Tested versions |
|---|---|---|
| General analysis, WRDS and legacy replication | Anaconda `codex`, locally selected by `CODEX_PYTHON` | WRDS 3.5.0, pandas 2.2.3, PyFixest 0.60.0 |
| New PyFixest work | Dedicated environment created from `codex` under `~/.codex/runtimes/pyfixest-py`, or `CODEX_PYFIXEST_PYTHON` | PyFixest 0.70.1, pandas 3.1.2, within-py 0.4.0 |
| Research calculations in `codex` | [Selected package versions](../scripts/requirements-codex-win-py312.txt) | StatsPAI 1.51.0, statspai-hdfe 0.9.1, linearmodels 7.1, statsmodels 0.15.0, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.10.0 |

The [PyFixest lock](../skills/pyfixest/scripts/requirements-lock.txt) belongs to the dedicated environment. For a new platform start with the [direct requirement](../skills/pyfixest/scripts/requirements-pyfixest.txt) and rerun the [synthetic tests](../skills/pyfixest/scripts/smoke_test.py). Both the legacy and current IV syntaxes passed the 600-row FE, clustered covariance, IV, DiD and model output checks. The latest build gave an IV coefficient of 1.56163908 and a DiD estimate of 1.99577231 for a true effect of 2.

[StatsPAI](https://pypi.org/project/StatsPAI/) was checked against an independent least-squares solution with firm and year dummies on 240 synthetic rows. Its regression results expose `std_errors`. Check the result object's public attributes before extracting estimates. WRDS was imported without opening an account connection.

### Citations and audio

- The [optional alignment dependencies](../skills/check-review-alignment/requirements.txt) support BibTeX macro handling and PDF text extraction. Tests cover [bibtexparser 2.1.0](https://pypi.org/project/bibtexparser/2.1.0/), pdfplumber, pypdf, unavailable packages and legacy interface stubs.
- The [audio requirements](../skills/audio-transcribe-archive/requirements.txt) target [faster-whisper 1.2.1](https://pypi.org/project/faster-whisper/1.2.1/), [CTranslate2 4.9.2](https://pypi.org/project/ctranslate2/4.9.2/), PyAV 19.0.2 and ONNX Runtime 1.32.0. A CUDA device was detected even when `cublas64_12.dll` was unavailable. The [optional Windows wheels](../skills/audio-transcribe-archive/requirements-cuda12-windows.txt) supply [cuBLAS 12](https://pypi.org/project/nvidia-cublas-cu12/12.9.2.10/) and NVRTC inside the environment.
- A tiny randomly initialized Whisper encoder processed synthetic input on CPU float32 and CUDA float16. Both outputs were finite and had shape `(1, 32, 64)`. Run `--check-runtime` for package and device discovery. Run `--check` separately with the intended local model. No large-v3-turbo weights or recordings were used, so transcription quality remains untested.

## Stata packages

The table records the stable tags used to check the existing PLUS installation. The existing ftools files already matched the tagged package.

| Package | Stable tag | Commit |
|---|---|---|
| fereg and feppml | [v0.6.8](https://github.com/johannes-schmieder/fereg/releases/tag/v0.6.8) | `98e69ccc9b9134ab42aef3e7e6031d88ed641b93` |
| ftools | [2.50.0](https://github.com/sergiocorreia/ftools/releases/tag/2.50.0) | `d6e24d66fd02ba1b37325c82c5040444c5b4c636` |
| reghdfe | [6.14.1](https://github.com/sergiocorreia/reghdfe/releases/tag/6.14.1) | `29b2b203f534413369d675d0c0f674d61291f536` |
| ppmlhdfe | [2.3.4](https://github.com/sergiocorreia/ppmlhdfe/releases/tag/2.3.4) | `a79bc45e35b23a4699555e0368394f847cbe88b4` |
| require | [1.4.0](https://github.com/sergiocorreia/stata-require/releases/tag/1.4.0) | `97e2c0b9dd07e187b8f0bc4c579af23bf7b0c4a9` |

In a fresh Stata/MP 18 process, `which` resolved the expected packages and `fereg, selftest` passed. The installed plugin matched SHA-256 `7ab69e08483878c10ea90da839b475e678f36397c85ff7b94829216a4ed47a21`. See the [comparison scope](../skills/stata-regression-workflow/references/fereg-feppml.md#windows-validation-on-2026-12-12). These checks cover two slopes, firm and year effects and clustering by firm.

| Comparison | Rows | Clusters | Maximum slope difference | Maximum clustered SE difference |
|---|---:|---:|---:|---:|
| reghdfe vs fereg | 2,000 | 200 | 1.44e-15 | 2.08e-17 |
| ppmlhdfe vs feppml | 1,990 | 199 | 7.49e-16 | 6.70e-14 |
