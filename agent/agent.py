"""RAG-enabled Python Coding Agent for the IoT dashboard lab.

Commands
  python agent.py rebuild                 chunk + index the knowledge base (BM25)
  python agent.py query "text" [-k N]     show the top retrieved chunks with scores
  python agent.py develop "request" [--target DIR] [--hide-tests] [--yes-no-prompt]
                                          retrieve -> LLM writes code -> run tests -> retry on
                                          failure -> diff -> ask human -> git commit/push only on "y"

Standard library only (pytest is needed only to run the target project's tests).
"""
import argparse
import difflib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = AGENT_DIR / "agent_config.json"

# ---------------------------------------------------------------- config

def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def agent_path(p):
    """Paths in the config are relative to the agent folder."""
    p = Path(p)
    return p if p.is_absolute() else (AGENT_DIR / p).resolve()

def load_env(path=AGENT_DIR / ".env"):
    """Read KEY=VALUE lines from agent/.env (secrets live only there, git-ignored)."""
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env

# ---------------------------------------------------------------- RAG: chunking

STOPWORDS = set("""a an the and or of to in on for with is are be by it as at from this that use
using into not no do does can if then so than your you we our its was were has have i""".split())


def tokenize(text):
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS and len(t) > 1]


def chunk_markdown(path, max_words):
    """Split one markdown file into chunks: one per '## ' section, long sections split by paragraph.
    Every chunk carries the document title and the section heading so it makes sense on its own."""
    text = path.read_text(encoding="utf-8")
    title = path.stem
    m = re.search(r"^# (.+)$", text, re.M)
    if m:
        title = m.group(1).strip()
    sections = re.split(r"^## ", text, flags=re.M)
    chunks = []
    for i, sec in enumerate(sections):
        if i == 0:
            heading, body = "Overview", re.sub(r"^# .+$", "", sec, flags=re.M).strip()
        else:
            heading, _, body = sec.partition("\n")
            heading, body = heading.strip(), body.strip()
        if not body:
            continue
        # split on blank lines but never inside a ``` code block
        paras, buf, in_code = [], [], False
        for line in body.splitlines():
            if line.strip().startswith("```"):
                in_code = not in_code
            if not line.strip() and not in_code and buf:
                paras.append("\n".join(buf)); buf = []
            else:
                buf.append(line)
        if buf:
            paras.append("\n".join(buf))
        cur = []
        for p in paras:
            if cur and len(" ".join(cur).split()) + len(p.split()) > max_words:
                chunks.append((heading, "\n\n".join(cur))); cur = []
            cur.append(p)
        if cur:
            chunks.append((heading, "\n\n".join(cur)))
    return [{"source": path.name, "title": title, "heading": h, "text": b} for h, b in chunks]

# ---------------------------------------------------------------- RAG: BM25 index

def rebuild(cfg, quiet=False):
    rag = cfg["rag"]
    kb = agent_path(rag["kb_dir"])
    chunks = []
    per_file = {}
    for md in sorted(kb.glob("*.md")):
        cs = chunk_markdown(md, rag.get("chunk_words", 180))
        per_file[md.name] = len(cs)
        chunks.extend(cs)
    df = Counter()
    for c in chunks:
        # title + heading tokens count twice: they say what the chunk is about
        toks = tokenize(c["title"] + " " + c["heading"]) * 2 + tokenize(c["text"])
        c["tf"] = dict(Counter(toks))
        c["len"] = len(toks)
        df.update(c["tf"].keys())
    index = {
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "n": len(chunks),
        "avgdl": sum(c["len"] for c in chunks) / max(len(chunks), 1),
        "df": dict(df),
        "chunks": chunks,
    }
    out = agent_path(rag["index_path"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(index), encoding="utf-8")
    if not quiet:
        for name, n in per_file.items():
            print(f"  {name:32s} {n:3d} chunks")
        print(f"Indexed {len(chunks)} chunks from {len(per_file)} documents "
              f"({len(df)} distinct terms) -> {out.relative_to(AGENT_DIR)}")
    return index


def load_index(cfg):
    rag = cfg["rag"]
    path = agent_path(rag["index_path"])
    kb = agent_path(rag["kb_dir"])
    newest_doc = max((p.stat().st_mtime for p in kb.glob("*.md")), default=0)
    if not path.exists() or path.stat().st_mtime < newest_doc:
        print("[rag] index missing or stale, rebuilding...")
        return rebuild(cfg, quiet=True)
    return json.loads(path.read_text(encoding="utf-8"))


def retrieve(cfg, query, k=None, index=None):
    """Okapi BM25: score(d) = sum over query terms of idf(t) * tf*(k1+1) / (tf + k1*(1-b+b*len/avglen))."""
    index = index or load_index(cfg)
    k = k or cfg["rag"].get("top_k", 4)
    k1, b = 1.5, 0.75
    n, avgdl, df = index["n"], index["avgdl"], index["df"]
    q = set(tokenize(query))
    scored = []
    for c in index["chunks"]:
        s = 0.0
        for t in q:
            tf = c["tf"].get(t)
            if not tf:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * c["len"] / avgdl))
        if s > 0:
            scored.append((s, c))
    scored.sort(key=lambda x: -x[0])
    return scored[:k]

# ---------------------------------------------------------------- LLM backends

def call_llm(cfg, prompt):
    llm = cfg["llm"]
    backend = llm.get("backend", "claude")
    if backend == "claude":
        c = llm["claude"]
        exe = shutil.which(c.get("command", "claude"))
        if not exe:
            sys.exit("[llm] Claude Code CLI not found on PATH")
        cmd = [exe] + c.get("args", ["-p"])
        if c.get("model"):
            cmd += ["--model", c["model"]]
        env = dict(os.environ)
        env.pop("CLAUDECODE", None)  # allow running from inside a Claude Code session too
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                           timeout=c.get("timeout_s", 600), env=env)
        if r.returncode != 0:
            sys.exit(f"[llm] claude exited {r.returncode}: {r.stderr.strip()[:500]}")
        return r.stdout
    if backend == "openrouter":
        o = llm["openrouter"]
        key = load_env().get(o.get("api_key_env", "OPENROUTER_API_KEY")) or os.environ.get(
            o.get("api_key_env", "OPENROUTER_API_KEY"))
        if not key:
            sys.exit("[llm] OPENROUTER_API_KEY missing: put it in agent/.env (never in the config)")
        body = json.dumps({"model": o["model"], "temperature": o.get("temperature", 0.2),
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(o["url"], data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {key}",
            "X-Title": "iot-dashboard-coding-agent"})
        try:
            with urllib.request.urlopen(req, timeout=o.get("timeout_s", 300)) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            sys.exit(f"[llm] openrouter HTTP {e.code}: {e.read().decode(errors='replace')[:300]}")
        except urllib.error.URLError as e:
            sys.exit(f"[llm] cannot reach openrouter: {e.reason}")
        if "choices" not in data:
            sys.exit(f"[llm] openrouter error: {str(data)[:300]}")
        u = data.get("usage") or {}
        print(f"[llm] openrouter model={data.get('model', o['model'])} "
              f"tokens in/out={u.get('prompt_tokens')}/{u.get('completion_tokens')}")
        return data["choices"][0]["message"]["content"] or ""
    if backend == "ollama":
        o = llm["ollama"]
        body = json.dumps({"model": o["model"], "prompt": prompt, "stream": False,
                           "options": {"temperature": o.get("temperature", 0.2),
                                       "num_ctx": o.get("num_ctx", 8192)}}).encode()
        req = urllib.request.Request(o["url"].rstrip("/") + "/api/generate", data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=o.get("timeout_s", 600)) as resp:
                return json.loads(resp.read())["response"]
        except urllib.error.HTTPError as e:
            sys.exit(f"[llm] ollama HTTP {e.code}: {e.read().decode()[:300]} "
                     f"(is the model '{o['model']}' pulled? `ollama pull {o['model']}`)")
        except urllib.error.URLError as e:
            sys.exit(f"[llm] cannot reach ollama at {o['url']}: {e.reason}")
    sys.exit(f"[llm] unknown backend {backend!r}")

# ---------------------------------------------------------------- develop loop helpers

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", "agent"}


def collect_files(root, globs, hide_tests=False):
    files = {}
    for g in globs:
        for p in sorted(root.glob(g)):
            rel = p.relative_to(root)
            if not p.is_file() or any(part in SKIP_DIRS for part in rel.parts[:-1]):
                continue
            if hide_tests and rel.parts[0] == "tests":
                continue
            files[rel.as_posix()] = p.read_text(encoding="utf-8", errors="replace")
    return files


def read_prompt_template(cfg, name):
    return (agent_path(cfg["prompts_dir"]) / name).read_text(encoding="utf-8")


def build_prompt(cfg, request, chunks, files, feedback=None, hidden_tests=False):
    docs = "\n\n".join(f"[{i}] ({c['source']} / {c['heading']})\n{c['text']}"
                       for i, (_, c) in enumerate(chunks, 1))
    budget = cfg["project"].get("max_context_chars", 60000)
    src_parts, used = [], 0
    for path, text in files.items():
        if used + len(text) > budget:
            src_parts.append(f"--- {path} (omitted, context budget reached)")
            continue
        used += len(text)
        src_parts.append(f"--- {path}\n{text}")
    m = cfg["mqtt"]
    tmpl = read_prompt_template(cfg, cfg["develop_prompt"])
    prompt = tmpl.format(
        docs=docs or "(no relevant documents)",
        sources="\n".join(src_parts) or "(no files yet)",
        request=request,
        broker=f"{m['host']}:{m['port']}",
        topics=", ".join(m["topics"]),
        dependencies=", ".join(cfg["dependencies"]),
        test_command=" ".join(cfg["testing"]["command"]),
    )
    if hidden_tests:
        prompt += ("\n\nNOTE: the project also has hidden acceptance tests in tests/ that you cannot see. "
                   "They are authoritative. Do not create or edit files under tests/. If you write your own "
                   "tests, name them test_<module>_own.py in the project root, and when they disagree "
                   "with the hidden tests' failures, change your own tests to match.")
    if feedback:
        prompt += "\n\n" + read_prompt_template(cfg, cfg["fix_prompt"]).format(errors=feedback)
    return prompt


FILE_RE = re.compile(r"^FILE:\s*`?([^\s`]+)`?\s*\n```[^\n]*\n(.*?)^```\s*$", re.M | re.S)


def parse_files(answer):
    return [(p.strip(), body) for p, body in FILE_RE.findall(answer)]


def safe_path(root, rel):
    p = (root / rel).resolve()
    if root != p and root not in p.parents:
        raise ValueError(f"refusing to write outside the project: {rel}")
    if ".git" in p.relative_to(root).parts:
        raise ValueError(f"refusing to write inside .git: {rel}")
    return p


def run_tests(cfg, root, python):
    cmd = [python if a == "{python}" else a for a in cfg["testing"]["command"]]
    print(f"[test] $ {' '.join(cmd)}   (cwd={root})")
    try:
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=cfg["testing"].get("timeout_s", 300))
    except subprocess.TimeoutExpired:
        return False, "tests timed out"
    out = (r.stdout + r.stderr).strip()
    last = out.splitlines()[-1] if out else ""
    print(f"[test] exit={r.returncode}  {last}")
    return r.returncode == 0, out


def git(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    print(f"[git] $ git {' '.join(args)}\n{(r.stdout + r.stderr).strip()}")
    return r.returncode == 0


def publish(cfg, root, changed, request):
    g = cfg["git"]
    if subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root,
                      capture_output=True).returncode != 0:
        print(f"[git] {root} is not a git repository; nothing published.")
        return
    msg = g["commit_message_template"].format(request=request[:72])
    if not (git(root, "add", "--", *changed) and git(root, "commit", "-m", msg)):
        print("[git] commit failed; not pushing.")
        return
    if g.get("push", True):
        git(root, "push", g["remote"], g["branch"])


def develop(cfg, request, target=None, hide_tests=False):
    proj = cfg["project"]
    if target:
        root = Path(target).resolve()
        globs = ["**/*.py", "**/*.txt", "**/*.md"]
        python = sys.executable
    else:
        root = agent_path(proj["root"])
        globs = proj["source_globs"]
        python = cfg["testing"].get("python") or sys.executable
        python = str(agent_path(python)) if Path(agent_path(python)).exists() else sys.executable
    root.mkdir(parents=True, exist_ok=True)
    print(f"[agent] project root : {root}")
    print(f"[agent] llm backend  : {cfg['llm']['backend']}")

    # 1. retrieve
    chunks = retrieve(cfg, request)
    print(f"[rag] retrieved {len(chunks)} chunks:")
    for s, c in chunks:
        print(f"      {s:6.2f}  {c['source']} / {c['heading']}")

    before = {}  # original content of every file we touch (None = did not exist)
    attempt = 0
    feedback, passed, attempts = None, False, cfg["testing"].get("max_attempts", 3)
    for attempt in range(1, attempts + 1):
        files = collect_files(root, globs, hide_tests)
        prompt = build_prompt(cfg, request, chunks, files, feedback, hide_tests)
        print(f"\n[llm] attempt {attempt}/{attempts}: sending {len(prompt)} chars...")
        t0 = time.time()
        answer = call_llm(cfg, prompt)
        written = parse_files(answer)
        print(f"[llm] answered in {time.time() - t0:.0f}s with {len(written)} file(s)")
        if not written:
            feedback = "Your answer contained no FILE: blocks. Use exactly the required format."
            print("[llm] no files parsed; first 400 chars of answer:\n" + answer[:400])
            continue
        # 2. write files
        for rel, body in written:
            p = safe_path(root, rel)
            key = p.relative_to(root).as_posix()
            if key not in before:
                before[key] = p.read_text(encoding="utf-8") if p.exists() else None
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body if body.endswith("\n") else body + "\n", encoding="utf-8")
            print(f"[write] {key} ({len(body.splitlines())} lines)")
        # 3. test
        passed, out = run_tests(cfg, root, python)
        if passed:
            break
        # 4. feed errors back (tail of output is where pytest puts the failures)
        feedback = out[-cfg["testing"].get("feedback_chars", 6000):]
        print("[test] FAILED -> feeding the errors back to the LLM\n" +
              "\n".join("       | " + l for l in out.splitlines()[-15:]))

    # 5. diff / summary
    print("\n================ SUMMARY ================")
    changed = []
    for key, old in before.items():
        new = (root / key).read_text(encoding="utf-8")
        if old == new:
            continue
        changed.append(key)
        diff = difflib.unified_diff((old or "").splitlines(), new.splitlines(),
                                    "a/" + key if old is not None else "/dev/null", "b/" + key, lineterm="")
        print("\n".join(diff))
    print(f"\nChanged files: {', '.join(changed) or 'none'}")
    print(f"Tests: {'PASSED' if passed else 'FAILED'} after {attempt} attempt(s)")
    if not changed:
        return 0 if passed else 1
    if not passed:
        print("Tests are failing, so publishing is blocked. Files are left on disk for review.")
        return 1

    # 6. human approval -> git
    try:
        ans = input("\nApprove and publish (git add/commit/push)? [y/N]: ").strip().lower()
    except EOFError:
        ans = ""
    if ans == "y":
        publish(cfg, root, changed, request)
    else:
        print("Not approved: nothing committed or pushed. Changed files are left on disk.")
    return 0

# ---------------------------------------------------------------- CLI

def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    ap = argparse.ArgumentParser(description="RAG-enabled Python coding agent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("rebuild", help="rebuild the knowledge-base index")
    q = sub.add_parser("query", help="retrieve chunks for a question")
    q.add_argument("text")
    q.add_argument("-k", type=int, default=None)
    d = sub.add_parser("develop", help="generate code, test it, ask before publishing")
    d.add_argument("request")
    d.add_argument("--target", help="work on this folder instead of the configured project")
    d.add_argument("--hide-tests", action="store_true",
                   help="do not show existing tests to the LLM (hidden acceptance tests)")
    d.add_argument("--backend", choices=["openrouter", "claude", "ollama"], help="override llm.backend")
    d.add_argument("--model", help="override the model of the chosen backend, "
                   "e.g. mistralai/ministral-3b-2512")
    a = ap.parse_args()
    cfg = load_config()

    if a.cmd == "rebuild":
        rebuild(cfg)
    elif a.cmd == "query":
        hits = retrieve(cfg, a.text, a.k)
        print(f'Query: "{a.text}"  ->  {len(hits)} hits (BM25)\n')
        for i, (s, c) in enumerate(hits, 1):
            snippet = " ".join(c["text"].split())[:260]
            print(f"#{i}  score={s:.3f}  {c['source']} / {c['heading']}\n    {snippet}...\n")
    elif a.cmd == "develop":
        if a.backend:
            cfg["llm"]["backend"] = a.backend
        if a.model:
            cfg["llm"][cfg["llm"]["backend"]]["model"] = a.model
        sys.exit(develop(cfg, a.request, a.target, a.hide_tests))


if __name__ == "__main__":
    main()
