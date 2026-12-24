# Installation and candidate validation

## Safest: standalone skill ZIPs (ChatGPT and Claude)
1. Get India-Trader-AI-Individual-Skills-v1.3.0-rc6.zip and extract it.
2. Upload each inner skill ZIP separately (never upload the outer collection as one skill).
3. ChatGPT: Plugins > Skills > Add > Upload from your computer, where available.
4. Claude: Plugins/Skills > create/upload skill, with code execution enabled.
5. Disable old duplicate skills/plugins while testing (do not delete the stable baseline).
6. In a new chat, ask the chosen skill to locate its own SKILL.md directory, run the Python script --help
   and scripts/india-common/diagnose.py. Require exit code 0 and engine version 1.3.0 / build 1.3.0-rc6; if scripts are missing,
   report the observed path and stop. Do not reconstruct missing files.

## Writable state directory (RC6)
Set one explicit absolute directory **outside** the installed plugin, skill and source checkout in all
five script calls. Do not silently start a new live risk ledger if you already have state.
For a new isolated historical run, select a fresh directory and copy the reviewed config/reference files.
Use the same directory for all stages of that run; a different as-of or repeated output requires a new directory.
A historical run cannot be reused for live state writes. A state path inside installed code fails closed.
Examples for a new test run (not a live ledger):
```powershell
$env:TRADER_DIR = Join-Path $HOME "Trade-Ai-QA/run-001"
```
```bash
export TRADER_DIR="$HOME/Trade-Ai-QA/run-001"
```
For an existing live setup, point TRADER_DIR to the reviewed external state directory containing its
config and ledger; back up and manually migrate any old state inside installed code before use.
diagnose.py prints the resolved state path. A diagnostic does not create result files.

## OpenAI plugin ZIPs
Use openai-india-trader-ai-v1.3.0-rc6.zip for the complete collection, or an openai-india-*-v1.3.0-rc6.zip
individual plugin, if Plugins > Add ZIP File is offered. Do not install collection AND individual plugins at once.
The manifest version and OpenAI display names contain 1.3.0-rc6 (plugin IDs remain stable).
Select this exact build and confirm it with diagnose.py. RC6 retains RC5's required listing metadata and fixes theoretical Time Machine P&L;
local validation does not guarantee hosted import.
The native root layout is .codex-plugin/plugin.json and skills/<name>/scripts/...
For workspace admins: Admin Console > Plugins > Add > Import marketplace, repo URL, candidate branch/tag,
empty Path for repository root. The native catalog is .agents/plugins/marketplace.json.
GitHub workspace import is not guaranteed to be available in personal/free web accounts.
For local desktop/Codex repo use, clone the reviewed branch locally and use its repo marketplace.
Do NOT claim marketplace import delivers the runtime resources until diagnostics run there.

## Claude plugins
Claude web/desktop: use local skill ZIPs, or the Claude plugin ZIP import option if offered.
Claude Code (in a session, after the branch exists on GitHub):
```
/plugin marketplace add ashwinp0798/Trade-Ai#develop/v1.3.0
/plugin install india-trader-ai@india-trader-marketplace
```
Alternatively use `/plugin install india-scanner@india-trader-marketplace`, etc., for individual plugins.
Use `claude plugin validate .` from the repo and each plugin root to validate with the installed official CLI.
For an extracted local repository, `/plugin marketplace add ./` is available in Claude Code.
Check installed version and reload plugins through the client. Do not install the same skill twice.

## Windows source update (manual alternative)
In PowerShell, use a fresh clone of your existing repository. Never initialize an unrelated remote history.
```powershell
git clone https://github.com/ashwinp0798/Trade-Ai.git
cd Trade-Ai
git switch -c develop/v1.3.0
# Extract the supplied candidate source ZIP into a separate folder. Copy its contents,
# including dot-directories, over this clone, excluding .git. Review diff first.
git status --short
git diff
py -3 tools/build_skills.py --zip-dir dist
py -3 -m unittest discover -s tests -v
py -3 tools/validate_archives.py dist
git add .
git commit -m "Prepare Trade-Ai v1.3.0 candidate"
git push -u origin develop/v1.3.0
```
If branch already exists, fetch/checkout it instead of creating it again. Do not force-push.
After manual review and approval, create a versioned tag and GitHub release attaching the generated ZIPs and SHA256SUMS.
The supplied CI does not publish automatically.

## Official references (verified 2026-12-24)
- https://help.openai.com/en/articles/20001066-skills-in-chatgpt
- https://help.openai.com/en/articles/20001256-plugins-in-chatgpt
- https://help.openai.com/en/articles/20001504-importing-and-syncing-plugin-marketplaces-from-github
- https://developers.openai.com/plugins/build/plugins
- https://support.claude.com/en/articles/12512180-use-skills-in-claude
- https://code.claude.com/docs/en/plugins/install

## RC6 versioned skill identity (recommended for ChatGPT/Claude local test)
If your existing unversioned names load engine 1.2.0 after upload, use
India-Trader-AI-Versioned-Skills-v1.3.0-rc6.zip. Extract this outer ZIP and upload
india-scanner-v130-rc6.zip, india-news-v130-rc6.zip, india-options-v130-rc6.zip,
india-plan-v130-rc6.zip and india-timemachine-v130-rc6.zip separately. Disable unversioned
skills and india-scanner-v130-check during testing to avoid accidental fallback.
In a new chat, explicitly invoke the -v130-rc6 identities. Each diagnostic must show
engine 1.3.0 and build 1.3.0-rc6. The source script directories retain their canonical
names; do not rename them. The uniquely named scanner check was reported as passing
on the user's Claude account; all five RC2 identities subsequently passed local installation on the user’s test host. RC6 actual hosted installation remains pending.
