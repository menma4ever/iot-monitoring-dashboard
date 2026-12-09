# RAG-enabled Python Coding Agent (lab tasks 2 and 3)

One file, `agent.py`, standard library only. It helps develop the IoT dashboard in the parent folder (`..`).

## Quick start (PowerShell, from this folder)
```powershell
python -m venv .venv; .\.venv\Scripts\python.exe -m pip install pytest   # once
.\.venv\Scripts\python.exe agent.py rebuild
.\.venv\Scripts\python.exe agent.py query "how do I subscribe to MQTT topics with paho"
.\.venv\Scripts\python.exe agent.py develop "Add a /health endpoint" # works on the dashboard in ..
.\.venv\Scripts\python.exe agent.py develop "<request>" --target sandbox_demo --hide-tests   # demo
```

## Task 2: how the RAG part works
RAG = Retrieval-Augmented Generation: before asking the LLM to write code, the agent looks up
the most relevant pieces of our own documentation and pastes them into the prompt, so the LLM
follows our conventions (paho-mqtt 2.x API, broker address, thread-safe store, pytest style).

1. **Knowledge base**: `knowledge_base/*.md`, six short technical notes we wrote:
   MQTT with paho-mqtt 2.x, Flask, JSON processing, concurrency/thread safety,
   real-time visualization (SSE, polling, Chart.js), testing with pytest.
2. **Chunking** (`rebuild`): each file is cut into chunks, one per `##` section (long sections are
   split by paragraph, never inside a code block, about 180 words max). Each chunk keeps its
   document title and section heading. Result: 33 chunks.
3. **Indexing**: every chunk is turned into word counts (lower-case words, stop-words removed;
   title/heading words count double). We store these counts and how many chunks contain each word
   in `index/index.json`.
4. **Retrieval** (`query`, and step 1 of `develop`): we score every chunk with **BM25**, the
   classic search-engine formula: a chunk scores high when it contains the query's words many
   times, the words are rare in the whole collection (rare words carry more meaning), and the chunk
   is not just long. The top 4 chunks go into the prompt. No neural model or download is needed;
   the index rebuilds itself if a doc is newer than the index.

## Task 3: the coding agent and its configuration
`agent_config.json` holds everything the agent needs:
| key | what it is |
|---|---|
| `project.root`, `project.source_globs` | the application source files it reads and edits (the dashboard in `..`) |
| `mqtt` | broker 192.168.232.253:1883, keepalive, the five `arduino/...` topics, QoS |
| `prompts_dir`, `develop_prompt`, `fix_prompt` | development prompt templates in `prompts/` (plus ready feature requests) |
| `dependencies` | application dependencies (flask, paho-mqtt, pytest) told to the LLM |
| `testing` | test command (`python -m pytest -q`), which Python to use, max attempts |
| `git` | publication procedure: human approval required, remote, branch, commit message |
| `llm` | default backend `openrouter`: `qwen/qwen-2.5-coder-32b-instruct` (the Qwen 2.5 Coder family used in class; the 7B is not on OpenRouter), fallback `--model mistralai/ministral-3b-2512`, OpenAI-style chat API, key read from `agent/.env` (`OPENROUTER_API_KEY`, git-ignored, never in the config). Other options: `claude` (Claude Code CLI) or `ollama` (local) |

### The `develop` loop
```
request -> [1] retrieve top docs (BM25)
        -> [2] build prompt: template + docs + current source files + request
        -> [3] LLM answers with full files in "FILE: path + code block" format; agent writes them
               (refuses paths outside the project or inside .git)
        -> [4] run the tests (pytest)
               failed? -> put the test errors into the prompt (prompts/fix.txt) and go back to [3]
                          (at most testing.max_attempts times)
        -> [5] print a unified diff of every changed file + test result
        -> [6] tests passed? ask the human "Approve and publish? [y/N]"
               only an explicit "y" runs git add -> git commit -> git push; anything else = nothing published
```
If the tests still fail after the last attempt, publishing is blocked and no question is asked.

`--hide-tests` = "hidden acceptance tests": the LLM is not shown `tests/`, like a grader's tests.
The LLM must learn the requirements from the test failures, which demonstrates the fix loop.
`--target DIR` runs the loop on another folder (used for `sandbox_demo`).
`--model <name>` switches the model for one run (e.g. `--model mistralai/ministral-3b-2512`); `--backend claude|ollama` switches the engine.

## Demo that was run (sandbox_demo)
`sandbox_demo/tests/test_sensors.py` has 5 hidden tests. The request only said "parse an MQTT
payload into a dict + get the sensor name". Attempt 1: the LLM's code passed 19 tests but failed
`test_empty_payload_rejected` (a rule it could not know). The error was fed back; attempt 2 passed
all 22 tests; the agent showed the diff and asked for approval; answer "n" -> nothing committed.
Full output: `demo_run.log` (first run, Claude engine).

Run again with the default ~3B OpenRouter model (`mistralai/ministral-3b-2512`): attempt 1 failed
`test_empty_payload_rejected` (4/5 passed), attempt 2 passed 5/5, approval answered "n". 7 seconds total.
Output: `demo_run_ministral3b.log`.

Default engine run (`qwen/qwen-2.5-coder-32b-instruct` on OpenRouter): attempt 1 failed `test_empty_payload_rejected`
(4/5 passed), attempt 2 passed 5/5, approval answered "n". 10 seconds total. Output: `demo_run_qwen25coder32b.log`.
