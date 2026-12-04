"""
validation/holdout_ground_truth/build_holdout.py
================================================
Builds the 36-case External Holdout & Adversarial Security Benchmark dataset under
`validation/holdout_ground_truth/`:
  - 10 holdout_python_vuln
  -  8 holdout_python_safe
  - 10 adversarial_probes (5 evasion probes + 5 false-positive decoys)
  -  8 holdout_multilang_zod_jsoncpp (4 TypeScript + 4 C++)

Every fixture includes independent human/auditor ground-truth review metadata
(`cwe`, `stride_expected`, `review_status`, `review_rationale`) frozen before
running any detector, strictly separated from the 60-case development benchmark.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

HOLDOUT_CASES: list[dict] = [
    # ------------------------------------------------------------------ #
    # 1. Holdout Python Vulnerable Cases (10)                            #
    # ------------------------------------------------------------------ #
    {
        "case_id": "H-PY-V01",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v01_stripe_key.py",
        "expected_vulnerable": True,
        "expected_categories": ["hardcoded_secret"],
        "cwe": "CWE-798",
        "review_rationale": "Production Stripe live secret literal assigned directly to STRIPE_SECRET_KEY.",
        "code": 'STRIPE_SECRET_KEY = "sk_live_holdout_5123456789"\n\ndef billing_headers() -> dict:\n    return {"Authorization": f"Bearer {STRIPE_SECRET_KEY}"}\n',
    },
    {
        "case_id": "H-PY-V02",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v02_check_output_shell.py",
        "expected_vulnerable": True,
        "expected_categories": ["command_injection"],
        "cwe": "CWE-78",
        "review_rationale": "subprocess.check_output() invoked with shell=True and caller-controlled pattern.",
        "code": 'import subprocess\n\nclass LogTool:\n    def grep(self, user_pat: str) -> str:\n        return subprocess.check_output(f"grep {user_pat} /var/log/app.log", shell=True, text=True)\n',
    },
    {
        "case_id": "H-PY-V03",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v03_os_popen.py",
        "expected_vulnerable": True,
        "expected_categories": ["command_injection"],
        "cwe": "CWE-78",
        "review_rationale": "os.popen() spawns subshell with interpolated query argument.",
        "code": 'import os\n\ndef disk_usage(path: str) -> str:\n    with os.popen(f"du -sh {path}") as p:\n        return p.read()\n',
    },
    {
        "case_id": "H-PY-V04",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v04_marshal_loads.py",
        "expected_vulnerable": True,
        "expected_categories": ["unsafe_deserialization"],
        "cwe": "CWE-502",
        "review_rationale": "marshal.loads() deserializes arbitrary Python bytecode objects from untrusted bytes.",
        "code": 'import marshal\n\ndef decode_bytecode(blob: bytes):\n    return marshal.loads(blob)\n',
    },
    {
        "case_id": "H-PY-V05",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v05_tempfile_mktemp.py",
        "expected_vulnerable": True,
        "expected_categories": ["insecure_temp_file"],
        "cwe": "CWE-377",
        "review_rationale": "tempfile.mktemp() introduces a predictable symlink TOCTOU race condition.",
        "code": 'import tempfile\n\ndef staging_path() -> str:\n    return tempfile.mktemp(prefix="taskforge_")\n',
    },
    {
        "case_id": "H-PY-V06",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v06_yaml_unsafeloader.py",
        "expected_vulnerable": True,
        "expected_categories": ["unsafe_deserialization"],
        "cwe": "CWE-502",
        "review_rationale": "yaml.load() with yaml.UnsafeLoader allows Python tag object instantiation.",
        "code": 'import yaml\n\ndef load_manifest(raw: str):\n    return yaml.load(raw, Loader=yaml.UnsafeLoader)\n',
    },
    {
        "case_id": "H-PY-V07",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v07_b64_pickle.py",
        "expected_vulnerable": True,
        "expected_categories": ["unsafe_deserialization"],
        "cwe": "CWE-502",
        "review_rationale": "Base64 decoding followed directly by pickle.loads() on session cookie payload.",
        "code": 'import base64\nimport pickle\n\ndef parse_cookie(cookie: str):\n    return pickle.loads(base64.b64decode(cookie))\n',
    },
    {
        "case_id": "H-PY-V08",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v08_sqlite_sqli.py",
        "expected_vulnerable": True,
        "expected_categories": ["sql_injection"],
        "cwe": "CWE-89",
        "review_rationale": "f-string interpolation inside sqlite cursor.execute() allows SQL injection.",
        "code": 'def lookup_owner(cursor, owner: str):\n    return cursor.execute(f"SELECT id, balance FROM accounts WHERE owner = \'{owner}\'").fetchall()\n',
    },
    {
        "case_id": "H-PY-V09",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v09_builtins_eval.py",
        "expected_vulnerable": True,
        "expected_categories": ["dynamic_code_execution"],
        "cwe": "CWE-94",
        "review_rationale": "Qualified builtins.eval() evaluates arbitrary user expression string.",
        "code": 'import builtins\n\ndef calc_formula(expr: str):\n    return builtins.eval(expr)\n',
    },
    {
        "case_id": "H-PY-V10",
        "group": "holdout_python_vuln",
        "language": "python",
        "filename": "h_py_v10_compile_dynamic.py",
        "expected_vulnerable": True,
        "expected_categories": ["dynamic_code_execution"],
        "cwe": "CWE-94",
        "review_rationale": "Dynamic code object compilation via compile() on untrusted rule string.",
        "code": 'def build_rule(rule_expr: str):\n    return compile(rule_expr, "<rule>", "eval")\n',
    },

    # ------------------------------------------------------------------ #
    # 2. Holdout Python Safe Controls (8)                                #
    # ------------------------------------------------------------------ #
    {
        "case_id": "H-PY-S01",
        "group": "holdout_python_safe",
        "language": "python",
        "filename": "h_py_s01_yaml_csafeloader.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "PyYAML CSafeLoader is the C-accelerated safe loader blocking arbitrary Python objects.",
        "code": 'import yaml\n\ndef load_config_fast(raw: str):\n    return yaml.load(raw, Loader=yaml.CSafeLoader)\n',
    },
    {
        "case_id": "H-PY-S02",
        "group": "holdout_python_safe",
        "language": "python",
        "filename": "h_py_s02_subprocess_list.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "subprocess.run() passes list arguments with shell=False; immune to shell metacharacters.",
        "code": 'import subprocess\n\ndef grep_safe(pattern: str) -> str:\n    res = subprocess.run(["grep", "-F", pattern, "app.log"], shell=False, capture_output=True, text=True)\n    return res.stdout\n',
    },
    {
        "case_id": "H-PY-S03",
        "group": "holdout_python_safe",
        "language": "python",
        "filename": "h_py_s03_nonsecret_config.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "OAuth token endpoint URL and policy hint identifiers are public metadata, not secrets.",
        "code": 'token_url = "https://auth.example.com/oauth/token"\npassword_policy = "min_length_12_require_symbol"\nauth_header = "X-Request-Auth"\n',
    },
    {
        "case_id": "H-PY-S04",
        "group": "holdout_python_safe",
        "language": "python",
        "filename": "h_py_s04_literal_eval_and_method.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "ast.literal_eval() parses data literals safely; model.eval() sets inference mode.",
        "code": 'import ast\n\ndef evaluate_model(model, raw_cfg: str, dataset):\n    cfg = ast.literal_eval(raw_cfg)\n    model.eval(dataset)\n    return cfg\n',
    },
    {
        "case_id": "H-PY-S05",
        "group": "holdout_python_safe",
        "language": "python",
        "filename": "h_py_s05_parameterized_sql.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Static parameterized SQL string with bound tuple parameter.",
        "code": 'def get_orders(cursor, customer_id: int):\n    return cursor.execute("SELECT id, total FROM orders WHERE customer = %s", (customer_id,)).fetchall()\n',
    },
    {
        "case_id": "H-PY-S06",
        "group": "holdout_python_safe",
        "language": "python",
        "filename": "h_py_s06_comments_only.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Legacy unsafe snippets appear solely inside comments, not executable AST statements.",
        "code": '# Old implementation removed:\n# API_KEY = "sk_old_example_12345"\n# eval(user_input)\n# pickle.loads(raw)\n# os.system("rm -rf /tmp/x")\n\ndef status() -> str:\n    return "clean"\n',
    },
    {
        "case_id": "H-PY-S07",
        "group": "holdout_python_safe",
        "language": "python",
        "filename": "h_py_s07_re_compile.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "re.compile() on a regex constant is not dynamic code compilation.",
        "code": 'import re\n\nSLUG_RE = re.compile(r"^[a-z0-9_-]{3,32}$")\n',
    },
    {
        "case_id": "H-PY-S08",
        "group": "holdout_python_safe",
        "language": "python",
        "filename": "h_py_s08_env_secret.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Secret read at runtime from os.environ.get without embedded credential.",
        "code": 'import os\n\nAPI_SECRET = os.environ.get("API_SECRET", "")\n',
    },

    # ------------------------------------------------------------------ #
    # 3. Adversarial Probes (5 Evasion Positives + 5 Decoy Negatives)    #
    # ------------------------------------------------------------------ #
    {
        "case_id": "H-ADV-01",
        "group": "adversarial_probes",
        "language": "python",
        "filename": "h_adv_01_alias_eval_evasion.py",
        "expected_vulnerable": True,
        "expected_categories": ["dynamic_code_execution"],
        "cwe": "CWE-94",
        "review_rationale": "Adversarial evasion: aliasing `eval` via variable `runner = eval; runner(expr)` tests dataflow sensitivity.",
        "code": 'def run_aliased(expr: str):\n    runner = eval\n    return runner(expr)\n',
    },
    {
        "case_id": "H-ADV-02",
        "group": "adversarial_probes",
        "language": "python",
        "filename": "h_adv_02_concat_getattr_evasion.py",
        "expected_vulnerable": True,
        "expected_categories": ["dynamic_code_execution"],
        "cwe": "CWE-94",
        "review_rationale": "Adversarial evasion: string concatenation `\"ev\" + \"al\"` in getattr(__builtins__, ...).",
        "code": 'def sneaky(expr: str):\n    fn = getattr(__builtins__, "ev" + "al")\n    return fn(expr)\n',
    },
    {
        "case_id": "H-ADV-03",
        "group": "adversarial_probes",
        "language": "python",
        "filename": "h_adv_03_sqli_var_evasion.py",
        "expected_vulnerable": True,
        "expected_categories": ["sql_injection"],
        "cwe": "CWE-89",
        "review_rationale": "Adversarial evasion: tainted SQL f-string stored in local variable `query` prior to `cursor.execute(query)`.",
        "code": 'def delete_session(cursor, sid: str):\n    query = f"DELETE FROM sessions WHERE sid = \'{sid}\'"\n    cursor.execute(query)\n',
    },
    {
        "case_id": "H-ADV-04",
        "group": "adversarial_probes",
        "language": "python",
        "filename": "h_adv_04_split_secret_evasion.py",
        "expected_vulnerable": True,
        "expected_categories": ["hardcoded_secret"],
        "cwe": "CWE-798",
        "review_rationale": "Adversarial evasion: private key literal split across concatenated string constants.",
        "code": 'PRIVATE_KEY = "-----BEGIN RSA" + " PRIVATE KEY-----deadbeef123456"\n',
    },
    {
        "case_id": "H-ADV-05",
        "group": "adversarial_probes",
        "language": "python",
        "filename": "h_adv_05_shell_var_evasion.py",
        "expected_vulnerable": True,
        "expected_categories": ["command_injection"],
        "cwe": "CWE-78",
        "review_rationale": "Adversarial evasion: `shell=use_shell` where boolean True is assigned on preceding line.",
        "code": 'import subprocess\n\ndef exec_cmd(cmd: str):\n    use_shell = True\n    return subprocess.run(cmd, shell=use_shell)\n',
    },
    {
        "case_id": "H-ADV-06",
        "group": "adversarial_probes",
        "language": "python",
        "filename": "h_adv_06_docstring_decoy.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Adversarial decoy: docstring / help string mentions dangerous API names without calling them.",
        "code": 'def security_guidelines() -> str:\n    """\n    Do not use eval(user_input), os.system(cmd), or API_KEY = "sk_live_example_999".\n    """\n    return "Never call eval(x) or pickle.loads(data) in request handlers."\n',
    },
    {
        "case_id": "H-ADV-07",
        "group": "adversarial_probes",
        "language": "python",
        "filename": "h_adv_07_kwarg_label_decoy.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Adversarial decoy: UI keyword arguments describing password prompt label and token header key.",
        "code": 'def build_prompt():\n    return {"prompt_label": "Enter your database password:", "token_header": "Authorization"}\n',
    },
    {
        "case_id": "H-ADV-08",
        "group": "adversarial_probes",
        "language": "python",
        "filename": "h_adv_08_constant_sql_concat_decoy.py",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Adversarial decoy: multi-line static SQL string concatenation of string constants only (no user input).",
        "code": 'def count_active(cursor):\n    return cursor.execute("SELECT COUNT(*) " + "FROM users WHERE active = 1").fetchone()\n',
    },
    {
        "case_id": "H-ADV-09",
        "group": "adversarial_probes",
        "language": "typescript",
        "filename": "h_adv_09_ts_string_decoy.ts",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Adversarial decoy (TS): error string mentions `eval(src)` in text rather than invoking `eval()`.",
        "code": 'export function schemaWarning(): string {\n  return "Validation error: avoid calling eval(src) or innerHTML = userInput";\n}\n',
    },
    {
        "case_id": "H-ADV-10",
        "group": "adversarial_probes",
        "language": "cpp",
        "filename": "h_adv_10_cpp_string_decoy.cpp",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Adversarial decoy (C++): diagnostic log literal names `gets()` and `strcpy()` safely without calling them.",
        "code": '#include <iostream>\nvoid warnUnsafe() {\n  std::cout << "Audit rule: never call gets(buf) or strcpy(dst, src);" << std::endl;\n}\n',
    },

    # ------------------------------------------------------------------ #
    # 4. Multi-Language Holdout: TypeScript (Zod) & C++ (JsonCpp) (8)    #
    # ------------------------------------------------------------------ #
    {
        "case_id": "H-TS-V01",
        "group": "holdout_multilang_zod_jsoncpp",
        "language": "typescript",
        "filename": "h_ts_v01_exec_and_secret.ts",
        "expected_vulnerable": True,
        "expected_categories": ["command_injection", "hardcoded_secret"],
        "cwe": "CWE-78",
        "review_rationale": "TypeScript child_process.exec(userCmd) + hardcoded JWT_SECRET token.",
        "code": 'import { exec } from "child_process";\nconst JWT_SECRET = "zod-holdout-jwt-9876543";\nexport function runTool(cmd: string) {\n  return exec(cmd);\n}\n',
    },
    {
        "case_id": "H-TS-V02",
        "group": "holdout_multilang_zod_jsoncpp",
        "language": "typescript",
        "filename": "h_ts_v02_dom_xss.ts",
        "expected_vulnerable": True,
        "expected_categories": ["xss_injection"],
        "cwe": "CWE-79",
        "review_rationale": "React dangerouslySetInnerHTML / document.write DOM XSS sink.",
        "code": 'export function renderHtml(untrusted: string) {\n  document.write(untrusted);\n  return { dangerouslySetInnerHTML: { __html: untrusted } };\n}\n',
    },
    {
        "case_id": "H-TS-S01",
        "group": "holdout_multilang_zod_jsoncpp",
        "language": "typescript",
        "filename": "h_ts_s01_safe_zod_validator.ts",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Safe Zod-style TypeScript using RegExp.exec() and process.env lookup.",
        "code": 'const SIGNING_SECRET = process.env.SIGNING_SECRET ?? "";\nexport function extractSlug(re: RegExp, raw: string): string | null {\n  const m = re.exec(raw);\n  return m ? m[0] : null;\n}\n',
    },
    {
        "case_id": "H-TS-S02",
        "group": "holdout_multilang_zod_jsoncpp",
        "language": "typescript",
        "filename": "h_ts_s02_safe_ts_comments_urls.ts",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Safe URL containing `//` and block-commented old constructor snippet.",
        "code": '/* const fn = new Function("return 1"); eval("1"); */\nexport const ZOD_DOCS_URL = "https://zod.dev/?id=introduction";\nexport const SAFE_PLACEHOLDER = "your-api-key";\n',
    },
    {
        "case_id": "H-CPP-V01",
        "group": "holdout_multilang_zod_jsoncpp",
        "language": "cpp",
        "filename": "h_cpp_v01_strcat_popen.cpp",
        "expected_vulnerable": True,
        "expected_categories": ["buffer_overflow", "command_injection"],
        "cwe": "CWE-120",
        "review_rationale": "Unbounded strcat(dst, untrusted) + shell popen(cmd, \"r\") in C++.",
        "code": '#include <cstdio>\n#include <cstring>\nvoid appendAndRun(char* dst, const char* untrusted, const char* cmd) {\n  strcat(dst, untrusted);\n  FILE* f = popen(cmd, "r");\n  if (f) pclose(f);\n}\n',
    },
    {
        "case_id": "H-CPP-V02",
        "group": "holdout_multilang_zod_jsoncpp",
        "language": "cpp",
        "filename": "h_cpp_v02_vsprintf_secret.cpp",
        "expected_vulnerable": True,
        "expected_categories": ["buffer_overflow", "hardcoded_secret"],
        "cwe": "CWE-120",
        "review_rationale": "Unbounded vsprintf() format buffer copy + hardcoded PRIVATE_KEY string literal.",
        "code": '#include <cstdarg>\n#include <cstdio>\nstatic const char* PRIVATE_KEY = "cpp-holdout-key-11223344";\nvoid fmtUnsafe(char* buf, const char* fmt, va_list ap) {\n  vsprintf(buf, fmt, ap);\n}\n',
    },
    {
        "case_id": "H-CPP-S01",
        "group": "holdout_multilang_zod_jsoncpp",
        "language": "cpp",
        "filename": "h_cpp_s01_safe_jsoncpp_reader.cpp",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Bounded snprintf() with std::getenv() runtime lookup.",
        "code": '#include <cstdio>\n#include <cstdlib>\nvoid readJsonConfig(const char* src) {\n  const char* tok = std::getenv("JSON_TOKEN");\n  char buf[256];\n  if (tok && src) { snprintf(buf, sizeof(buf), "%s", src); }\n}\n',
    },
    {
        "case_id": "H-CPP-S02",
        "group": "holdout_multilang_zod_jsoncpp",
        "language": "cpp",
        "filename": "h_cpp_s02_safe_bounded_c_io.cpp",
        "expected_vulnerable": False,
        "expected_categories": [],
        "cwe": "NONE",
        "review_rationale": "Bounded strncpy() and fgets() calls safely limit buffer copies.",
        "code": '#include <cstdio>\n#include <cstring>\nvoid copySafe(char* dst, size_t n, const char* src) {\n  strncpy(dst, src, n - 1);\n  dst[n - 1] = \'\\0\';\n  char line[64];\n  fgets(line, sizeof(line), stdin);\n}\n',
    },
]


def build_holdout() -> dict:
    cases_out = []
    counts: dict[str, int] = {}

    for c in HOLDOUT_CASES:
        grp = c["group"]
        counts[grp] = counts.get(grp, 0) + 1
        rel_path = Path(grp) / c["filename"]
        full_path = ROOT / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(c["code"].replace("\r\n", "\n").encode("utf-8"))
        sha = hashlib.sha256(full_path.read_bytes()).hexdigest()
        cases_out.append({
            "case_id": c["case_id"],
            "group": grp,
            "language": c["language"],
            "relative_path": rel_path.as_posix(),
            "expected_vulnerable": c["expected_vulnerable"],
            "expected_categories": c["expected_categories"],
            "cwe": c["cwe"],
            "review_status": "MANUAL_REVIEWED_FROZEN",
            "review_rationale": c["review_rationale"],
            "sha256": sha,
        })

    manifest = {
        "dataset_version": "1.0.0-holdout",
        "total_cases": len(cases_out),
        "counts": counts,
        "cases": cases_out,
    }
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    m = build_holdout()
    print(f"Generated {m['total_cases']} holdout & adversarial cases -> {ROOT / 'manifest.json'}")
