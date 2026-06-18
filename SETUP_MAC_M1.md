# Setup on MacBook Air (M1 / Apple Silicon)

Rasa 3.6 needs **Python 3.8–3.10**. macOS ships an incompatible newer Python, so we
install 3.10 via Homebrew. Run these in the macOS **Terminal** app.

## 0. Install Homebrew (skip if you already have it)
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```
After it finishes, follow the on-screen "Next steps" to add brew to your PATH, then
close and reopen Terminal.

## 1. Install Python 3.10
```bash
brew install python@3.10
python3.10 --version          # should print Python 3.10.x
```

## 2. Go to the project folder
```bash
cd "/Users/sibinbabu/Claude/Projects/chatbot design using Rasa"
```

## 3. Create + activate a virtual environment (using 3.10 specifically)
```bash
python3.10 -m venv venv
source venv/bin/activate
python --version              # must now say 3.10.x
pip install --upgrade pip
```

## 4. Install Rasa (large download, 5–15 min — be patient)
```bash
pip install rasa==3.6.21
pip install -r requirements-actions.txt
```

## 5. Validate + train
```bash
rasa data validate            # should pass with no errors
rasa train                    # builds model into models/ (a few minutes)
```

## 6. Run the bot — TWO terminal tabs (both with venv activated)
Open a second tab with Cmd+T, then `cd` to the folder and `source venv/bin/activate` again.

```bash
# Tab 1 — custom action server
rasa run actions

# Tab 2 — chat with the bot
rasa shell
```

## 7. Test these flows + screenshot each (for the report)
1. `hi` → `help me plan a sustainable trip` → answer the 4 questions → see ranked hotels
2. `what's the carbon footprint of flying to Tokyo`
3. `connect me to a human advisor`
4. type gibberish twice → two-stage fallback

The bot works with NO API keys (uses the curated database + fallback factors).

---

## If `pip install rasa` FAILS on M1 (TensorFlow error)
This is the only common M1 snag. Use Miniforge (conda) instead — it has solid
Apple-Silicon support:
```bash
brew install miniforge
conda create -n rasa python=3.10 -y
conda activate rasa
pip install rasa==3.6.21
pip install -r requirements-actions.txt
```
Then continue from Step 5. (Use `conda activate rasa` instead of `source venv/bin/activate`
in every terminal tab.)

## Daily reminder
Every new Terminal tab needs the environment activated first:
`source venv/bin/activate`  (or `conda activate rasa`)
```
