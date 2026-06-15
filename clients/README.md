# Pointing agents at Mnemo

Mnemo is a memory **proxy**: any OpenAI-compatible agent that targets the Person A
proxy (`:8100/v1`) instead of vLLM directly gets Capture + Recall + Guard with no
code changes. The agent scope/repo travels on the `X-Mnemo-Repo` header.

## OpenClaw (the hackathon's required agent) — verified working

OpenClaw ships as a standalone npm CLI (`openclaw`, needs Node >= 22.19). It does
**not** require the NemoClaw/OpenShell sandbox to talk to a custom provider.

```bash
# 1. Install (Node 22+). Example with a conda node env:
conda create -n node22 -c conda-forge "nodejs>=22.19" -y
npm install -g openclaw            # or: npx openclaw ...

# 2. Register the Mnemo provider (sends X-Mnemo-Repo):
openclaw config patch --stdin < clients/openclaw.mnemo.json5

# 3. Run a turn through Mnemo (recall steers it, guard checks it, capture logs it):
OPENAI_API_KEY=local openclaw agent --local --session-id demo \
  --model "mnemo/meta-llama/Llama-3.1-8B-Instruct" \
  --message "I'm in the payments service. Should I wrap the payment call in a retry loop?"
```

Observed end-to-end: the proxy injected ~910 chars of recalled memory, the model
answered "no — that's a naive approach, it double-charges; use an idempotency key",
the guard fired (`fire=True`), and capture wrote new chunks. `executionTrace` shows
`winnerProvider: "mnemo"`.

## Any other OpenAI-compatible tool

Set the base URL and send the repo header:

```bash
export OPENAI_BASE_URL=http://127.0.0.1:8100/v1
export OPENAI_API_KEY=local
# the tool must send header:  X-Mnemo-Repo: <your-repo>
```

If a tool **cannot** set custom headers, start the proxy with a default scope
(env, no code change), and it will stamp the repo for header-less requests:

```bash
MNEMO_DEFAULT_REPO=payments-svc uvicorn app.main:app --port 8100   # in person-a/
```

When `MNEMO_DEFAULT_REPO` is unset (the default), the proxy still rejects
header-less requests with 400 — no implicit scope leakage.

## NemoClaw / OpenShell (sandbox layer) — blocked on this box

NemoClaw (`curl … nvidia.com/nemoclaw.sh | bash`) installs the **OpenShell**
sandbox runtime and runs the agent inside a Docker container. On this machine that
is **not currently possible**: the user is not in the `docker` group and there is
no passwordless `sudo`, and the installer is an interactive wizard expecting
Docker 28.x + the NVIDIA container runtime (`sudo nemoclaw setup-spark`).

This does not block the demo: OpenClaw runs un-sandboxed against the same Mnemo
proxy. To add the sandbox later, grant docker access, then run the NemoClaw
installer and set the same `mnemo` provider inside the sandbox config.
