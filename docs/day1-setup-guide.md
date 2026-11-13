# Day 1 setup guide (step by step, no CS background assumed)

Follow the parts in order. Each part says **which tool** to use and **what you should see**.
If what you see differs, check the "If it goes wrong" box at the end of that part. If you're still stuck,
copy the exact error text into the Claude project chat.

Time: about 2–3 hours, mostly waiting for downloads.

---

## Part 0 — Basic skills (read once, 5 minutes)

**The Terminal.** An app where you type commands instead of clicking.
Open it: press **Cmd + Space**, type `Terminal`, press **Enter**. You'll get a window with a line ending in `%`.
That `%` is the **prompt**. It means "ready, type a command".

**How to run a command from this guide:**
1. Copy the command from a grey box. Copy **one box at a time**, not the whole page.
2. Click into the Terminal window and paste (**Cmd + V**).
3. Press **Enter**.
4. Wait until you see the `%` prompt again. Until it comes back, the command is still running.

**Things that look scary but are normal:**
- **Password prompts.** When it asks for `Password:`, type your **Mac login password**. Nothing shows while you type,
  not even dots. That's normal. Type it and press Enter.
- **Lots of scrolling text** while installing. That's normal. Only the last few lines matter.
- Lines starting with `#` in this guide are comments for you. They're ignored if you paste them.

**Useful keys:**
- **Ctrl + C** (Control, not Cmd) stops whatever is running and gives you the prompt back.
- **Up arrow** brings back the previous command.

**Folders.** The Terminal is always "standing in" one folder. `cd` means "change directory" (go to a folder).
The project folder is `AI bench debugging agent` in your home folder. The name has spaces, so it must be
in quotes: `cd ~/"AI bench debugging agent"`. `~` means your home folder (`/Users/ahmed`).

---

## Part 1 — Install the tools (Tool: Terminal, ~30 min)

### 1a. Check which kind of Mac you have
```bash
uname -m
```
- `arm64` means an Apple Silicon Mac (M1/M2/M3/M4). This guide assumes this.
- `x86_64` means an Intel Mac. Everything still works, but wherever this guide says `/opt/homebrew`, use `/usr/local` instead.

Also check your memory: Apple menu (top-left) → **About This Mac** → write down the **Memory** value (e.g. 16 GB).
You'll need it in Part 3.

### 1b. Install Homebrew (the Mac "app store" for developer tools)
Skip this if `brew --version` already prints a version number.
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```
- It asks for your Mac password (invisible typing), then "Press RETURN to continue". Press Enter.
- It may install Apple's "Command Line Tools" first. That takes 5–15 minutes. Wait.
- **Important:** at the very end it prints a section called **"Next steps"** with 2–3 commands.
  Copy and run those exactly as shown. They usually look like this:
  ```bash
  echo >> ~/.zprofile
  echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
  eval "$(/opt/homebrew/bin/brew shellenv)"
  ```
  This tells the Terminal where Homebrew lives. Without it you'll get `brew: command not found`.

Check it worked:
```bash
brew --version
```
You should see `Homebrew 4.x.x` or similar.

### 1c. Install uv, ngspice, git and the GitHub tool
```bash
brew install uv ngspice git gh
```
What these are:
- **uv** installs Python and the project's packages into a private folder (`.venv`) so nothing clashes.
- **ngspice** is the circuit simulator.
- **git** saves versions of your code.
- **gh** is GitHub's command-line tool. It creates the online repo and handles login.

Check:
```bash
uv --version
ngspice -v
git --version
gh --version
```
Each should print a version. (`ngspice -v` prints a few lines starting with `ngspice-4x`.)

### 1d. Install Ollama (runs AI models on your laptop)
1. Go to **https://ollama.com/download**, download the macOS version, open the downloaded file.
2. Drag **Ollama** into **Applications**, then open it from Applications. Click through the welcome screens.
3. A small **llama icon** appears in the menu bar (top-right). That means the Ollama server is running.

Check:
```bash
ollama --version
```

> **If it goes wrong (Part 1)**
> - `command not found: brew` → you skipped the "Next steps" commands in 1b. Close Terminal, reopen it, run them.
> - `ngspice -v` hangs at a `ngspice 1 ->` prompt → type `quit` and Enter. It's installed fine.
> - `command not found: ollama` → open the Ollama app once from Applications, then retry.

---

## Part 2 — Put the project on GitHub (Tool: Terminal, ~20 min)

**Why:** GitHub keeps an online copy of your code. Every time you upload ("push"), GitHub automatically runs
the tests on its own computer. That's **CI** (continuous integration). A green tick means everything passed.

### 2a. Make a GitHub account
Skip if you have one. Sign up at **https://github.com/signup**.

### 2b. Tell git your name (once per computer)
Replace the parts in quotes. Use the **same email as your GitHub account**.
```bash
git config --global user.name "Ahmed YourLastName"
git config --global user.email "the-email-you-use-on-github@example.com"
git config --global init.defaultBranch main
```
These commands print nothing. That's success.

### 2c. Go into the project folder
```bash
cd ~/"AI bench debugging agent"
ls
```
`ls` lists the files. You should see `AGENTS.md  CLAUDE.md  README.md  STATUS.md  docs  pyproject.toml  scripts  src  tests …`.
If you don't, you're in the wrong folder.

**Every later command in Parts 2 and 3 assumes you're in this folder.** If you close Terminal, run the `cd` line again.

### 2d. Install the project's Python packages and run the tests
```bash
uv sync --extra dev
```
The first time, this downloads Python 3.11 and the test tools. It ends with lines like `Installed N packages`.
It also creates `uv.lock`, a file that records exact package versions.

```bash
uv run pytest
```
Expect a green line like `1 passed`.

```bash
uv run ruff check .
```
Expect `All checks passed!`. Ruff is a "spell checker" for code style and common mistakes.

### 2e. Save the first version (a "commit")
```bash
git init
git add -A
git commit -m "Day 1 skeleton"
```
- `git init` turns the folder into a git project (once only).
- `git add -A` marks all files to be saved. (Files listed in `.gitignore`, like `.venv`, are skipped on purpose.)
- `git commit` saves a snapshot with a message. It prints a list of files.

### 2f. Log in to GitHub from the Terminal
```bash
gh auth login
```
It asks questions. Use the arrow keys and Enter:
1. *Where do you use GitHub?* → **GitHub.com**
2. *Preferred protocol?* → **HTTPS**
3. *Authenticate Git with your GitHub credentials?* → **Yes**
4. *How would you like to authenticate?* → **Login with a web browser**
5. It shows an 8-character code like `ABCD-1234`. Copy it, press Enter, and a browser opens.
   Paste the code there and click **Authorize**.
6. Back in Terminal: `✓ Logged in as <your-username>`.

### 2g. Create the online repo and upload
```bash
gh repo create benchagent --private --source=. --push
```
- `benchagent` is the repo name. `--private` means only you can see it. `--source=.` means "this folder".
- `--push` uploads it.
- It prints a URL like `https://github.com/<you>/benchagent`.

### 2h. Check that CI goes green
```bash
gh repo view --web
```
This opens the repo in your browser. Click the **Actions** tab. You'll see one run named "Day 1 skeleton".
- Yellow dot means running (1–2 minutes).
- **Green tick** means done. ✅
- Red cross: click it, click the failed step, and copy the red text into the Claude chat.

> **If it goes wrong (Part 2)**
> - `uv run pytest` says `No module named benchagent` → run `uv sync --extra dev` again, from the project folder.
> - `ruff` complains → paste the output to Claude. Don't "fix" it by hand.
> - `gh repo create` says the name already exists → use another name, e.g. `benchagent-ahmed`.
> - `git commit` says "Please tell me who you are" → redo step 2b.

---

## Part 3 — Download models and run the checker (Tool: Terminal, ~30–60 min)

**What a "model" is here:** a big file (2–10 GB) containing the AI's weights. Ollama loads it into memory and
answers questions. Bigger is smarter but slower and needs more memory. On a Mac, the model has to fit in
your RAM together with everything else you have open.

### 3a. Pick two models using your memory from step 1a

| Your Memory | Small model | Mid model |
|---|---|---|
| 8 GB  | `qwen3:1.7b` (~1.4 GB) | `qwen3:4b` (~2.5 GB) |
| 16 GB | `qwen3:4b` (~2.5 GB)   | `qwen3:8b` (~5 GB) |
| 32 GB or more | `qwen3:8b` (~5 GB) | `qwen3:14b` (~9 GB) |

Example for 16 GB:
```bash
ollama pull qwen3:4b
ollama pull qwen3:8b
```
Each shows a progress bar and ends with `success`. If it says the model is not found, look at
**https://ollama.com/search?c=tools**, which lists models that support tool calling, and pick a similar size.

Check what you have:
```bash
ollama list
```

Optional quick try. This lets you chat with the model in the Terminal:
```bash
ollama run qwen3:4b
```
Type a question and press Enter. Type `/bye` to leave.

### 3b. Close heavy apps, then run the checker
Close browsers with many tabs, video calls and the like, so the speed numbers are fair. Then:
```bash
uv run python scripts/check_setup.py
```
It takes a few minutes, because each model is loaded and asked several questions. Here is how to read the output:

```
Hardware: Darwin arm64, Apple M2, 16 GB RAM
1. Basic tools
  [ OK ] python3 3.x ...
  [ OK ] git: ...
  [ OK ] uv: ...
2. ngspice
  [ OK ] ...: divider v(out) = 2.5 V (expected 2.5)     <- simulator works
3. Ollama
  [ OK ] server up, models: qwen3:4b, qwen3:8b
  [ OK ] qwen3:4b: 35.2 tok/s, tool calls 3/3 correct, 4.1 s/call
  [FAIL] qwen3:8b: 8.3 tok/s, tool calls 2/3 correct, 9.8 s/call
--- paste into docs/decisions.md, D-004 ---
...
```
- **tok/s** (tokens per second) is the generation speed. A token is roughly ¾ of a word. Under 10 is painfully slow for 50+ scenarios.
- **tool calls N/3** counts how often the model correctly asked to `measure_voltage` on node `out`.
  This is the skill the whole project depends on.
- `[FAIL]` on a model isn't a disaster. It's data. Copy the whole output for Part 5.

> **If it goes wrong (Part 3)**
> - `Ollama not reachable` → the llama icon isn't in the menu bar. Open the Ollama app.
> - The Mac gets very slow or the fan screams → the model is too big. Remove it with `ollama rm qwen3:8b` and pick a smaller one.
> - `python3 3.9 [FAIL]` → ignore it. That's the Mac's built-in Python. The project uses uv's 3.11.

---

## Part 4 — MCP smoke test (Tools: Codex CLI, then Claude Desktop)

**What MCP is:** a standard "plug" that lets an AI app call tools living on your computer.
`scripts/mcp_hello.py` is a tiny fake instrument with one tool, `measure_voltage`, that always answers 2.5 V.
We're testing whether Codex and Claude can plug into it. In Week 6 the real instrument layer will use the same plug,
so knowing now whether it works decides the Week 6 plan.

### 4a. Pre-download the MCP library (Tool: Terminal)
```bash
cd ~/"AI bench debugging agent"
uv run --with "mcp>=2,<3" scripts/mcp_hello.py
```
The first run downloads the library and then **looks frozen with no output**. That's correct: the server is
waiting for an AI app to talk to it. Press **Ctrl + C** to stop it. (Doing this once makes later starts fast enough
that Codex/Claude don't time out.)

Find uv's full address. Apps launched outside the Terminal need it:
```bash
which uv
```
Usually `/opt/homebrew/bin/uv`. If yours differs, use yours everywhere below.

### 4b. Codex CLI (Tool: Codex)
Install it and sign in with your ChatGPT Plus account:
```bash
brew install --cask codex
codex
```
If `brew install --cask codex` fails, use: `brew install node` and then `npm install -g @openai/codex`.
When `codex` starts, choose **Sign in with ChatGPT** and finish the login in the browser. Then quit Codex with **Ctrl + C**.

Register the test server with Codex. This is **one long command**; copy all of it:
```bash
codex mcp add benchagent-hello -- /opt/homebrew/bin/uv run --with "mcp>=2,<3" "/Users/ahmed/AI bench debugging agent/scripts/mcp_hello.py"
```
Then start Codex and test it:
```bash
codex
```
1. Type `/mcp` and press Enter. You should see `benchagent-hello` with the tool `measure_voltage`.
2. Type: `Use the benchagent-hello tool to measure the voltage at node out.`
3. Codex may ask permission to run the tool. Allow it.
4. **Success:** the answer mentions **2.5 V**.

Write down: worked / didn't work, plus any error text.

### 4c. Claude Desktop (Tool: the Claude app you're using now)
1. In the Claude app's top menu bar: **Claude → Settings… → Developer → Edit Config**.
   A Finder window opens showing `claude_desktop_config.json`.
   - **If there's no Developer section**, your Enterprise admin has probably turned custom MCP off.
     That's a valid result. Write it down and skip to Part 5.
2. **Before editing:** open the **TextEdit** app → menu **TextEdit → Settings** → untick **Smart quotes**.
   (Otherwise TextEdit swaps `"` for curly quotes and the file breaks.)
3. Right-click `claude_desktop_config.json` → **Open With → TextEdit**.
4. If the file is empty or only has `{}`, replace everything with:
   ```json
   {
     "mcpServers": {
       "benchagent-hello": {
         "command": "/opt/homebrew/bin/uv",
         "args": [
           "run",
           "--with",
           "mcp>=2,<3",
           "/Users/ahmed/AI bench debugging agent/scripts/mcp_hello.py"
         ]
       }
     }
   }
   ```
   If the file already has content, **don't delete it**. Paste what's there into the Claude chat and I'll merge it for you.
5. Save (**Cmd + S**). Quit Claude completely (**Cmd + Q**, not just closing the window) and reopen it.
6. Start a new chat. Look in the tools/connectors menu (the **+** or slider icon in the message box) for **benchagent-hello**.
7. Ask: `Use benchagent-hello to measure the voltage at node out.` Allow the tool when asked. **Success:** 2.5 V.

> **If it goes wrong (Part 4)**
> - Claude shows "MCP server failed" → open Terminal and run
>   `tail -n 30 ~/Library/Logs/Claude/mcp-server-benchagent-hello.log`, then paste the output to Claude.
> - Codex says "spawn … ENOENT" or "not found" → the uv path is wrong. Re-check `which uv`, then
>   `codex mcp remove benchagent-hello` and redo the `add` command with the right path.
> - Timeout on first use → redo 4a (the pre-download), then try again.

---

## Part 5 — Report back (Tool: Claude, this project chat)

Paste into the chat:
1. The **whole output** of `check_setup.py` (Part 3b).
2. The CI result: green or red (Part 2h).
3. MCP results: Codex worked yes/no, Claude Desktop worked yes/no/blocked, plus any error text.
4. Your answer on **D-006** (use plain ngspice calls instead of PySpice): accept or reject.

Claude will then fill in D-004 and D-005 in `docs/decisions.md`, pick the two models, and update `STATUS.md`.

### Small housekeeping (2 minutes)
Your Claude project instructions contain "Tools available…" and "Challenge my decisions" twice.
Open the project's settings in the Claude app, edit the instructions, and delete the duplicate lines.
