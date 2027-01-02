# Get started

You can use TOBI with or without a large language model (LLM):

- **Without an LLM:** run a command to test a page yourself. TOBI's own rules
  decide the results, and anything they can't decide is left for a person.
- **With an LLM agent:** connect TOBI to an agent, such as Claude Code, and ask
  the agent to test pages for you.

You don't need Keycloak or a TOBI account for any of the options on this page.

| What you want to do | What you need |
| --- | --- |
| [Test a page without an LLM](#test-a-page-without-an-llm) | git, uv, and Chrome or Chromium |
| [Use Claude Code with TOBI on your computer](#connect-to-tobi-on-your-computer) | git, uv, Chrome or Chromium, and Claude Code |
| [Use Claude Code with TOBI in Docker](#run-tobi-in-docker), without downloading the code | Docker or Podman, and Claude Code |
| [Use Claude Code with TOBI on a remote server](#run-tobi-on-a-remote-server), to try it there before you deploy it | Docker or Podman on a Linux server, and Claude Code |

To set up a server that other people sign in to, see
[deploy-on-vast.md](deploy-on-vast.md).

TOBI's results are not certified Trusted Tester results, and you must not
report them as certified.

## Install TOBI

Follow these steps to test pages without an LLM, or to connect Claude Code
to TOBI on your computer. They work on Windows, macOS and Linux. If you
plan to use Docker, skip this section.

1. Install [git](https://git-scm.com/downloads) and
   [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Download TOBI and install what it needs:

   ```bash
   git clone https://github.com/abbybowman/tobi508.git
   cd tobi508
   cp .env.example .env
   uv sync
   ```

3. Choose a browser. TOBI uses Google Chrome by default, and opens a window
   you can watch. If you have Chrome installed, you're done.

   If you don't have Chrome, or your computer has no display (for example, a
   server or WSL), install Chromium:

   ```bash
   uv run playwright install chromium
   ```

   On Linux, add `--with-deps` to also install the system libraries Chromium
   needs. This uses `sudo`.

   Then change these two settings in the `.env` file:

   ```bash
   BROWSER_CHANNEL=chromium
   HEADLESS=true
   ```

## Test a page without an LLM

You run TOBI from the command line. You don't need an agent, an LLM account
or an API key, and TOBI doesn't send the page to an LLM.

[Install TOBI](#install-tobi), then run this command in the `tobi508` folder:

```bash
uv run tobi508 test https://www.section508.gov/
```

A run usually takes several minutes. TOBI shows its progress as it works. To
stop it, press Ctrl+C.

When the run finishes, TOBI prints a short summary. To read the full results in
your browser, run this command and open the address it prints:

```bash
uv run tobi508 results
```

The page explains each result, shows screenshots, and lists what a person
needs to check. Only you can open it: the address is different each time you
run the command.

TOBI deletes results older than 24 hours when you start a new run. To keep
everything, with its screenshots, save the newest results as a Markdown file:

```bash
uv run tobi508 results --format markdown
```

TOBI saves the file in the run's folder, next to the screenshots it links to,
and prints where that is. Copy the whole folder. To choose an older run, add
`--run` and the run's ID.

You can also download these files from the run's page. They don't include the
screenshots or the questions as the page words them:

- **Pre-SCRT file:** the results in the same rows as DHS's SCRT report. You
  can open it in the [pre-SCRT viewer](../../demo/prescrt-viewer/README.md).
- **Full record:** everything TOBI found, and the versions it used.

### Options for testing a page

You can add these options to `tobi508 test`:

- `--other-pages` compares the page with 2 to 4 other pages on the same site.
  Tests 9.A, 9.B and 9.C need these pages. If you leave this out, a person
  has to do those three tests.
- `--tests` runs only the tests you list, for example `--tests 4.C 5.A`.
- `--no-time-limit` lets TOBI finish testing very large pages and media files.

For example, this command compares the page with two others:

```bash
uv run tobi508 test https://www.section508.gov/ --other-pages https://www.section508.gov/test/ https://www.section508.gov/create/
```

Some tests need human judgment. TOBI marks these NEEDS REVIEW so that a
person can decide. If you would rather have an LLM answer them, you can
[set one up](#optional-have-an-llm-answer-judgment-questions).

## Use TOBI with an LLM agent

These steps use Claude Code. Choose one of the three ways to connect it, then
[check that it works](#check-that-it-works).

### Connect to TOBI on your computer

[Install TOBI](#install-tobi), then run this command. Replace
`/full/path/to/tobi508` with the location of your `tobi508` folder:

```bash
claude mcp add tobi508 -- uv --directory /full/path/to/tobi508 run tobi508
```

Or add TOBI to your project's `.mcp.json` file:

```json
{"mcpServers": {"tobi508": {"command": "uv", "args": ["--directory", "/full/path/to/tobi508", "run", "tobi508"]}}}
```

Next, [check that it works](#check-that-it-works).

### Run TOBI in Docker

The Docker image includes TOBI and its browser, so you don't need to install
anything else. The download is about 1.2 GB and takes up 2.8 GB on disk.

```bash
docker pull ghcr.io/abbybowman/tobi508:latest
claude mcp add tobi508 -- docker run -i --rm -e MCP_TRANSPORT=stdio ghcr.io/abbybowman/tobi508:latest
```

If you use Podman, replace `docker` with `podman`.

Keep `-e MCP_TRANSPORT=stdio` in the command. It lets Claude Code start TOBI
and talk to it directly. Without it, TOBI tries to start as a shared server
and stops with an error that begins `MCP_HOST must be one of`.

To change other settings, add more `-e` options before the image name
(`ghcr.io/...`). For example, this one also allows `.edu` pages:

```bash
-e ALLOWED_DOMAINS='[".gov",".mil",".edu"]'
```

TOBI saves results inside the container, and Docker deletes them when the
container stops. Ask Claude to save any reports you want to keep before you
close it.

Next, [check that it works](#check-that-it-works).

### Run TOBI on a remote server

Use this option to try TOBI on a remote Linux server, such as a VAST dev
environment, before you deploy it for other people.

This setup has no sign-in, so TOBI accepts connections only from the server
it runs on. You connect from your own computer through an SSH tunnel.

1. On the server, start TOBI and check that it is running:

   ```bash
   docker run -d --name tobi --network host -e MCP_HOST=127.0.0.1 ghcr.io/abbybowman/tobi508:latest
   curl http://127.0.0.1:8000/health
   ```

   The second command should print
   `{"status":"healthy","service":"tobi508"}`.

   Use `--network host` as shown. Docker's usual `-p 8000:8000` option does
   not work here, because TOBI accepts connections only from inside its own
   network.

2. On your own computer, open the tunnel, and keep this window open. Replace
   `<you>-dev` with the name of your server:

   ```bash
   ssh -L 8000:127.0.0.1:8000 <you>-dev
   ```

3. In another window on your own computer, connect Claude Code:

   ```bash
   claude mcp add --transport http tobi508 http://127.0.0.1:8000/mcp
   ```

4. [Check that it works](#check-that-it-works).

To stop TOBI, run `docker rm -f tobi` on the server.

### Check that it works

1. Restart Claude Code.
2. Type `/mcp` and check that `tobi508` is connected.
3. Ask Claude:

   > Run TT test 4.C on https://www.section508.gov/

You should get a result for test 4.C (No keyboard trap) in a minute or two.
TOBI may ask a question about what it found, which Claude answers.

If you ask for every test, Claude first asks you for a few other pages from
the same site. Tests 9.A, 9.B and 9.C compare the page with them. If you
don't have any, say so, and TOBI runs the other tests.

TOBI tests only `.gov` and `.mil` pages unless you change the
`ALLOWED_DOMAINS` setting.

#### If TOBI can't reach the internet

You can test a sample page that comes with TOBI. First, turn on `DEV_MODE`,
which lets TOBI open files on your computer. Use it only to try TOBI out, not
for real testing.

- **If you installed TOBI on your computer:** set `DEV_MODE=true` in the
  `.env` file. Then ask Claude to test
  `file:///full/path/to/tobi508/tests/fixtures/4c/f06-script-loop.html`,
  using the location of your `tobi508` folder.
- **If you use Docker:** add `-e DEV_MODE=true` to the `docker run` command,
  before the image name.
  Then ask Claude to test
  `file:///app/tests/fixtures/4c/f06-script-loop.html`.

Test 4.C should come back as NEEDS REVIEW. The page has three links that
keep the keyboard in a loop, and TOBI asks whether the page tells people how
to get out.

## Optional: have an LLM answer judgment questions

Some tests need judgment, such as whether a label makes sense. Without an
LLM, TOBI leaves these questions for a person. With Claude Code, Claude
answers them.

You can instead give TOBI its own model, which then answers them in both
cases. TOBI sends the model the evidence for each question, including text
and screenshots from the page. When the model is unsure, the question still
goes to a person.

You need access to a service that supports the Anthropic Messages API, such
as Luna. Add these settings to your `.env` file. With Docker, put them in a
file and add `--env-file` and the file's name to the `docker run` command,
before the image name.

- `JUDGE_BASE_URL`: the address of the service, without `/v1`
- `JUDGE_API_KEY`: your key
- `JUDGE_MODEL`: the service's name for the model, if it differs from TOBI's
  default

For details, see
[the deployment guide](deploy-on-vast.md#open-questions-the-judge).

## Troubleshooting

| Problem | Cause | What to do |
| --- | --- | --- |
| `MCP_HOST must be one of 127.0.0.1, ::1 without sign-in` | The Docker image tried to start as a shared server. You don't need Keycloak to fix this. | Add `-e MCP_TRANSPORT=stdio` to [run it on your computer](#run-tobi-in-docker), or `--network host -e MCP_HOST=127.0.0.1` to [run it on a remote server](#run-tobi-on-a-remote-server) |
| `AUTH=oidc: ... must be set` | Sign-in is turned on, but its settings are missing | Remove the `AUTH` setting, unless you are [deploying TOBI for other people](deploy-on-vast.md) |
| Chrome isn't found, or the browser doesn't start | Chrome isn't installed, or the computer has no display | [Install Chromium](#install-tobi) and change the two browser settings |
| `421 Misdirected Request` | You connected with the server's name | Connect to `http://127.0.0.1:8000/mcp` through the [SSH tunnel](#run-tobi-on-a-remote-server) |
| TOBI says a URL is "not allowed" | The page isn't on a domain TOBI may test | Test a `.gov` or `.mil` page, or add the domain to `ALLOWED_DOMAINS` |
| `/mcp` shows that `tobi508` failed | TOBI didn't start | Run the command you gave `claude mcp add` in a terminal, and read the error |

## What we have tested

On 2026-11-16, in a Linux container, we ran test 4.C on the sample page three
ways: installed from the code with Chromium, in Docker 29.9.2, and over HTTP
as on a remote server. All three worked. We also confirmed that TOBI
refuses connections that use another host name (error 421), and that the
Docker image shows the `MCP_HOST` error when started without the settings
above.

On 2026-12-31, in a Linux container with Chromium, `tobi508 test` gave the
same results on the sample page as the MCP tool (`tests/test_cli.py`).

On 2026-11-17, we ran TOBI with Podman in a VAST dev environment, and used it from
Claude Code on a laptop through the SSH tunnel. Test 4.C passed on
https://www.section508.gov/ ([details](deploy-on-vast.md)).

We have not yet tested:

- the `claude mcp add` commands that start TOBI on your computer, from the
  code or with Docker
- Windows or macOS
- `tobi508 test` on a live site
