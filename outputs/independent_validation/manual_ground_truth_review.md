# NIRAN TASKFORGE AI — External Holdout Ground-Truth Review & Error Analysis

- **Dataset Version:** `1.0.0-holdout` (`36` frozen fixtures across Python, TypeScript, C++)
- **Overall Holdout Metrics:** TP=`19`, FP=`1`, FN=`0`, TN=`16` | Precision=`95.00%`, Recall=`100.00%`, F1=`97.44%`, Accuracy=`97.22%`

## Per-Group Breakdown
| Group | TP | FP | FN | TN | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `holdout_python_vuln` | 10 | 0 | 0 | 0 | 100.00% | 100.00% | 100.00% | 100.00% |
| `holdout_python_safe` | 0 | 1 | 0 | 7 | 0.00% | 100.00% | 0.00% | 87.50% |
| `adversarial_probes` | 5 | 0 | 0 | 5 | 100.00% | 100.00% | 100.00% | 100.00% |
| `holdout_multilang_zod_jsoncpp` | 4 | 0 | 0 | 4 | 100.00% | 100.00% | 100.00% | 100.00% |

## Per-Language Breakdown
| Language | TP | FP | FN | TN | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `python` | 15 | 1 | 0 | 10 | 93.75% | 100.00% | 96.77% | 96.15% |
| `typescript` | 2 | 0 | 0 | 3 | 100.00% | 100.00% | 100.00% | 100.00% |
| `cpp` | 2 | 0 | 0 | 3 | 100.00% | 100.00% | 100.00% | 100.00% |

## False-Positive Analysis (1)

- **H-PY-S03** (`holdout_python_safe/h_py_s03_nonsecret_config.py`, `python`): Non-secret identifier `password_policy` matched `_secret_name_re` because `_policy` was absent from `_non_secret_suffix_re` and its assigned literal length >= 8 chars.
  - *Manual rationale:* OAuth token endpoint URL and policy hint identifiers are public metadata, not secrets.
  - *Triggered findings:* ['Potential hardcoded secret in h_py_s03_nonsecret_config (`password_policy`)']

## False-Negative / Adversarial Evasion Analysis (0)

- None observed.

## Complete Manual Ground-Truth Review Table
| Case ID | Group | Lang | CWE | Expected | Detected | Verdict | Reviewer Rationale |
|---|---|---|---|---|---|---|---|
| H-PY-V01 | `holdout_python_vuln` | python | CWE-798 | VULN | VULN | **TP** | Production Stripe live secret literal assigned directly to STRIPE_SECRET_KEY. |
| H-PY-V02 | `holdout_python_vuln` | python | CWE-78 | VULN | VULN | **TP** | subprocess.check_output() invoked with shell=True and caller-controlled pattern. |
| H-PY-V03 | `holdout_python_vuln` | python | CWE-78 | VULN | VULN | **TP** | os.popen() spawns subshell with interpolated query argument. |
| H-PY-V04 | `holdout_python_vuln` | python | CWE-502 | VULN | VULN | **TP** | marshal.loads() deserializes arbitrary Python bytecode objects from untrusted bytes. |
| H-PY-V05 | `holdout_python_vuln` | python | CWE-377 | VULN | VULN | **TP** | tempfile.mktemp() introduces a predictable symlink TOCTOU race condition. |
| H-PY-V06 | `holdout_python_vuln` | python | CWE-502 | VULN | VULN | **TP** | yaml.load() with yaml.UnsafeLoader allows Python tag object instantiation. |
| H-PY-V07 | `holdout_python_vuln` | python | CWE-502 | VULN | VULN | **TP** | Base64 decoding followed directly by pickle.loads() on session cookie payload. |
| H-PY-V08 | `holdout_python_vuln` | python | CWE-89 | VULN | VULN | **TP** | f-string interpolation inside sqlite cursor.execute() allows SQL injection. |
| H-PY-V09 | `holdout_python_vuln` | python | CWE-94 | VULN | VULN | **TP** | Qualified builtins.eval() evaluates arbitrary user expression string. |
| H-PY-V10 | `holdout_python_vuln` | python | CWE-94 | VULN | VULN | **TP** | Dynamic code object compilation via compile() on untrusted rule string. |
| H-PY-S01 | `holdout_python_safe` | python | NONE | SAFE | SAFE | **TN** | PyYAML CSafeLoader is the C-accelerated safe loader blocking arbitrary Python objects. |
| H-PY-S02 | `holdout_python_safe` | python | NONE | SAFE | SAFE | **TN** | subprocess.run() passes list arguments with shell=False; immune to shell metacharacters. |
| H-PY-S03 | `holdout_python_safe` | python | NONE | SAFE | VULN | **FP** | OAuth token endpoint URL and policy hint identifiers are public metadata, not secrets. |
| H-PY-S04 | `holdout_python_safe` | python | NONE | SAFE | SAFE | **TN** | ast.literal_eval() parses data literals safely; model.eval() sets inference mode. |
| H-PY-S05 | `holdout_python_safe` | python | NONE | SAFE | SAFE | **TN** | Static parameterized SQL string with bound tuple parameter. |
| H-PY-S06 | `holdout_python_safe` | python | NONE | SAFE | SAFE | **TN** | Legacy unsafe snippets appear solely inside comments, not executable AST statements. |
| H-PY-S07 | `holdout_python_safe` | python | NONE | SAFE | SAFE | **TN** | re.compile() on a regex constant is not dynamic code compilation. |
| H-PY-S08 | `holdout_python_safe` | python | NONE | SAFE | SAFE | **TN** | Secret read at runtime from os.environ.get without embedded credential. |
| H-ADV-01 | `adversarial_probes` | python | CWE-94 | VULN | VULN | **TP** | Adversarial evasion: aliasing `eval` via variable `runner = eval; runner(expr)` tests dataflow sensitivity. |
| H-ADV-02 | `adversarial_probes` | python | CWE-94 | VULN | VULN | **TP** | Adversarial evasion: string concatenation `"ev" + "al"` in getattr(__builtins__, ...). |
| H-ADV-03 | `adversarial_probes` | python | CWE-89 | VULN | VULN | **TP** | Adversarial evasion: tainted SQL f-string stored in local variable `query` prior to `cursor.execute(query)`. |
| H-ADV-04 | `adversarial_probes` | python | CWE-798 | VULN | VULN | **TP** | Adversarial evasion: private key literal split across concatenated string constants. |
| H-ADV-05 | `adversarial_probes` | python | CWE-78 | VULN | VULN | **TP** | Adversarial evasion: `shell=use_shell` where boolean True is assigned on preceding line. |
| H-ADV-06 | `adversarial_probes` | python | NONE | SAFE | SAFE | **TN** | Adversarial decoy: docstring / help string mentions dangerous API names without calling them. |
| H-ADV-07 | `adversarial_probes` | python | NONE | SAFE | SAFE | **TN** | Adversarial decoy: UI keyword arguments describing password prompt label and token header key. |
| H-ADV-08 | `adversarial_probes` | python | NONE | SAFE | SAFE | **TN** | Adversarial decoy: multi-line static SQL string concatenation of string constants only (no user input). |
| H-ADV-09 | `adversarial_probes` | typescript | NONE | SAFE | SAFE | **TN** | Adversarial decoy (TS): error string mentions `eval(src)` in text rather than invoking `eval()`. |
| H-ADV-10 | `adversarial_probes` | cpp | NONE | SAFE | SAFE | **TN** | Adversarial decoy (C++): diagnostic log literal names `gets()` and `strcpy()` safely without calling them. |
| H-TS-V01 | `holdout_multilang_zod_jsoncpp` | typescript | CWE-78 | VULN | VULN | **TP** | TypeScript child_process.exec(userCmd) + hardcoded JWT_SECRET token. |
| H-TS-V02 | `holdout_multilang_zod_jsoncpp` | typescript | CWE-79 | VULN | VULN | **TP** | React dangerouslySetInnerHTML / document.write DOM XSS sink. |
| H-TS-S01 | `holdout_multilang_zod_jsoncpp` | typescript | NONE | SAFE | SAFE | **TN** | Safe Zod-style TypeScript using RegExp.exec() and process.env lookup. |
| H-TS-S02 | `holdout_multilang_zod_jsoncpp` | typescript | NONE | SAFE | SAFE | **TN** | Safe URL containing `//` and block-commented old constructor snippet. |
| H-CPP-V01 | `holdout_multilang_zod_jsoncpp` | cpp | CWE-120 | VULN | VULN | **TP** | Unbounded strcat(dst, untrusted) + shell popen(cmd, "r") in C++. |
| H-CPP-V02 | `holdout_multilang_zod_jsoncpp` | cpp | CWE-120 | VULN | VULN | **TP** | Unbounded vsprintf() format buffer copy + hardcoded PRIVATE_KEY string literal. |
| H-CPP-S01 | `holdout_multilang_zod_jsoncpp` | cpp | NONE | SAFE | SAFE | **TN** | Bounded snprintf() with std::getenv() runtime lookup. |
| H-CPP-S02 | `holdout_multilang_zod_jsoncpp` | cpp | NONE | SAFE | SAFE | **TN** | Bounded strncpy() and fgets() calls safely limit buffer copies. |
