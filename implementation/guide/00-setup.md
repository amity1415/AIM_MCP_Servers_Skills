# Step 0: Install the tools and set up your workspace

**Time:** 30–45 minutes, once. **You need:** a Mac or a Windows PC and an internet connection.

By the end of this step you will have:

- Python 3.12 and VS Code installed
- an empty folder, `implementation/learner-mcplab`, where you'll type the whole project
- a Python *virtual environment* (`.venv`) inside it, switched on
- a VS Code window open on that folder, with a terminal ready

> **How to read the commands in this guide.** Every command is shown twice: once for **macOS** (the Terminal app or the VS Code terminal, which runs *zsh*) and once for **Windows** (*PowerShell*, which is what the VS Code terminal runs on Windows). Run only the one for your computer. Type or paste **one command at a time** and press **Enter** after each.

---

## 0.1 Find the course folder

The course folder is the one called `MCP-Servers-Agent-Skills` that contains `README.md`, `project/` and `implementation/`. These guides assume it's in your **Downloads** folder:

| | Path |
|---|---|
| macOS | `/Users/<your-name>/Downloads/MCP-Servers-Agent-Skills` (short form: `~/Downloads/MCP-Servers-Agent-Skills`) |
| Windows | `C:\Users\<your-name>\Downloads\MCP-Servers-Agent-Skills` (short form: `~\Downloads\MCP-Servers-Agent-Skills`) |

If you put it somewhere else, use your path wherever you see `Downloads/MCP-Servers-Agent-Skills`.

> Important: **don't edit anything inside `project/`.** That's the finished answer key. You'll compare your work with it.

---

## 0.2 Install Python 3.12

The project uses only Python's built-in standard library, so Python itself is the only thing to install. There's no `pip install` anywhere in this course.

### macOS

1. Go to <https://www.python.org/downloads/macos/> and download the latest **Python 3.12.x macOS 64-bit universal2 installer**.
2. Open the downloaded `.pkg` file and click **Continue → Agree → Install**.
3. When it finishes, a Finder window opens. Double-click **Install Certificates.command** (this lets Python make HTTPS calls to OpenAI).
4. Open the **Terminal** app (press **Cmd+Space**, type `Terminal`, press **Enter**) and check:

```bash
python3.12 --version
```

You should see `Python 3.12.x` (any number for x).

### Windows

1. Go to <https://www.python.org/downloads/windows/> and download the latest **Python 3.12.x Windows installer (64-bit)**.
2. Run it. On the first screen, **tick "Add python.exe to PATH"** at the bottom, then click **Install Now**.
3. Open **PowerShell** (press the **Windows** key, type `PowerShell`, press **Enter**) and check:

```powershell
py -3.12 --version
```

You should see `Python 3.12.x`.

> If you already have a newer Python (3.13 or later), it will most likely work too, but the course was verified on 3.12. Installing 3.12 alongside it is safe.

---

## 0.3 Install VS Code

VS Code is the editor (IDE) used in the videos. It's free and looks the same on Mac and Windows.

### macOS

1. Download it from <https://code.visualstudio.com/>, unzip it, and drag **Visual Studio Code** into **Applications**.
2. Open VS Code. Press **Cmd+Shift+P** to open the *Command Palette*, type `shell command`, and choose **Shell Command: Install 'code' command in PATH**. This lets you type `code .` in a terminal to open a folder.

### Windows

1. Download the **User Installer** from <https://code.visualstudio.com/> and run it.
2. Keep **"Add to PATH"** ticked (it's on by default). Also tick **"Add 'Open with Code' action"** if you like.

### Both

1. In VS Code, click the **Extensions** icon in the left bar (four squares), search for **Python**, and install the one by **Microsoft**. It includes **Pylance**, which underlines typing mistakes.
2. Optional: install **Claude Code** if your organisation approves it (<https://docs.claude.com/en/docs/claude-code>). Module 5 connects it to your server as a second client. Everything else works without it.
3. Strongly recommended: **turn off AI code suggestions** (GitHub Copilot or similar). The point of the course is that *you* type the code.

---

## 0.4 Open a terminal in the course folder

### macOS (Terminal app)

```bash
cd ~/Downloads/MCP-Servers-Agent-Skills
```
```bash
ls
```

### Windows (PowerShell)

```powershell
cd ~\Downloads\MCP-Servers-Agent-Skills
```
```powershell
dir
```

You should see `README.md`, `project`, `implementation` and the other course files. If you see *"cannot find path"* or *"no such file"*, your folder is somewhere else: go back to 0.1.

---

## 0.5 Create your workspace folder

This is the folder where you'll type the whole project. It sits inside `implementation/`, next to these guides.

### macOS

```bash
cd implementation
```
```bash
mkdir learner-mcplab
```
```bash
cd learner-mcplab
```
```bash
pwd
```

`pwd` should print a path ending in `MCP-Servers-Agent-Skills/implementation/learner-mcplab`.

### Windows

```powershell
cd implementation
```
```powershell
mkdir learner-mcplab
```
```powershell
cd learner-mcplab
```
```powershell
Get-Location
```

It should print a path ending in `MCP-Servers-Agent-Skills\implementation\learner-mcplab`.

> If `mkdir` says the folder already exists, that's fine: just `cd` into it.

---

## 0.6 Create and switch on the virtual environment

A *virtual environment* is a private copy of Python for this one project. You create it once and switch it on (**activate** it) every time you open a new terminal.

Make sure you're still inside `learner-mcplab` (step 0.5).

### macOS

```bash
python3.12 -m venv .venv
```
```bash
source .venv/bin/activate
```

### Windows

```powershell
py -3.12 -m venv .venv
```
```powershell
.\.venv\Scripts\Activate.ps1
```

**If Windows says "running scripts is disabled on this system"**, PowerShell is blocking the activation script. Run this once (it only affects your own user account), answer `Y` if asked, then run the activate command again:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### How to tell it worked (both)

Your prompt now starts with **`(.venv)`**, for example:

- macOS: `(.venv) you@Mac learner-mcplab %`
- Windows: `(.venv) PS C:\Users\you\Downloads\MCP-Servers-Agent-Skills\implementation\learner-mcplab>`

From now on, the command is just **`python`** on both Mac and Windows. Check it:

```bash
python --version
```
```bash
python -c "import sqlite3, json, urllib.request; print('ready', sqlite3.sqlite_version)"
```

Expected: `Python 3.12.x`, then `ready 3.x.x`. (These two commands are identical on Mac and Windows.)

---

## 0.7 Open the workspace in VS Code

Still in the same terminal, inside `learner-mcplab`:

```bash
code .
```

(The same on Mac and Windows. The `.` means "this folder".) A VS Code window opens on `learner-mcplab`. Its file list (the **Explorer**, on the left) shows only `.venv` for now. **This is your coding window.** Do all your typing and running in it.

If `code` isn't found: on Mac, repeat the *Install 'code' command in PATH* step in 0.3; on Windows, close and reopen PowerShell. Or open VS Code yourself and use **File → Open Folder…** and choose `implementation/learner-mcplab`.

### Tell VS Code to use your virtual environment

1. Press **Cmd+Shift+P** (Mac) or **Ctrl+Shift+P** (Windows).
2. Type `Python: Select Interpreter` and press **Enter**.
3. Choose the entry that mentions **`.venv`** (often marked *Recommended*).

### Open the terminal inside VS Code

Use the menu **Terminal → New Terminal** (shortcut: **Ctrl+`** on both Mac and Windows; the ` key is under Esc). A terminal opens at the bottom, already inside `learner-mcplab`.

- Its prompt should start with `(.venv)`. If it doesn't, run the activate command from 0.6 (`source .venv/bin/activate` on Mac, `.\.venv\Scripts\Activate.ps1` on Windows).
- On Windows, check the terminal says **powershell** in its top-right drop-down, not *cmd*. If it says cmd, click the drop-down arrow next to **+** and choose **PowerShell**.

### Where to read the guide while you type

Pick whichever is comfortable:

- **Easiest:** open the guide file in VS Code: **File → Open File…**, choose `implementation/guide/01-module-1-mcp-basics.md`, then press **Cmd+Shift+V** (Mac) or **Ctrl+Shift+V** (Windows) to see it nicely formatted. Drag its tab to the right half of the window to see the guide and your code side by side.
- Or open a **second** VS Code window on the whole `MCP-Servers-Agent-Skills` folder (**File → New Window**, then **File → Open Folder…**) and keep it on another screen.

---

## 0.8 How to create files and folders in VS Code

You'll create every file the same way:

1. In the **Explorer** on the left, hover over the `LEARNER-MCPLAB` title and click the **New File…** icon (a page with a +).
2. Type the file's path **including its folder**, for example `mcplab/server.py`, and press **Enter**. VS Code creates the `mcplab` folder for you if it doesn't exist yet.
3. The empty file opens. Type the code.
4. Save with **Cmd+S** (Mac) or **Ctrl+S** (Windows). An unsaved file shows a dot ● on its tab. Unsaved files don't run!

> Tip: **File → Auto Save** saves for you automatically.

**Typing Python code: three rules that prevent most beginner errors**

1. **Indentation matters.** Python uses the spaces at the start of a line to know which code belongs together. Use **4 spaces** per level (VS Code inserts 4 spaces when you press **Tab** in a `.py` file). Copy the indentation in the guide exactly.
2. **Spelling and punctuation matter.** `:` at the end of `def`, `if`, `for`, `with`, `try`, `class` lines; matching `( )`, `[ ]`, `{ }` and quotes.
3. **Each guide shows a file in small blocks, in order.** Type the blocks one after another in the same file, with a blank line between them (two blank lines before each line that starts with `def` or `class` at the far left). At the end of each file there's a **"Show the complete file"** section you can open to compare.

> You can also use the copy button on a code block instead of typing it. Typing teaches more; copying gets you to a working project faster. Either way, read the explanation under each block.

---

## 0.9 The progress checker

The course includes a helper, `implementation/check.py`, that tells you whether what you've typed is correct. After each module you run, from inside `learner-mcplab`:

```bash
python ../check.py 1
```

(Same on Mac and Windows; replace `1` with the module number.) For every file it prints `[ OK ]` or `[FAIL]` with the first line that differs, and then it runs the module's programs offline to prove they work. It never needs your API key and never reads `.env`.

Try it now. Nothing exists yet, so you'll see a list of `[FAIL] ... file not found`. That's expected. Every `[FAIL]` will turn into `[ OK ]` as you work through Module 1.

---

## 0.10 Your OpenAI API key (needed from Module 1)

The project calls a real OpenAI model.

1. Sign in at <https://platform.openai.com/>, open **API keys**, and create a new secret key. Copy it somewhere safe for a moment.
2. You'll paste it into a file called `.env` in Module 1. Never paste it into a guide, a chat, a screenshot or a commit.
3. The key is used only by the host, to ask the model for the assistant's next action. The MCP server never receives it.

**No key, or no budget?** Everything still works offline: add `--model replay-v1` to any `python -m mcplab.host` or `python -m mcplab.benchmark` command. `replay-v1` replays recorded assistant sessions deterministically; you'll write it in Module 1. The MCP server, client, service and interoperability commands never need a model at all.

---

## 0.11 Your routine every time you come back

1. Open VS Code. It usually reopens `learner-mcplab` by itself; if not, use **File → Open Recent**.
2. Open the terminal: **Terminal → New Terminal**.
3. Check two things in the prompt:
   - it **starts with `(.venv)`**. If not, activate (0.6);
   - it **ends with `learner-mcplab`**. If not, `cd` to `Downloads/MCP-Servers-Agent-Skills/implementation/learner-mcplab`.
4. Run the checker for the last module you finished, to confirm everything is still fine.

**Next:** [Module 1: MCP roles, tools, resources and transport](01-module-1-mcp-basics.md)
