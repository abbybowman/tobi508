"""Server configuration loaded from environment variables or a .env file.

Every field can be overridden by an environment variable of the same name,
prefixed with nothing (e.g. `HEADLESS=true`, `DEV_MODE=true`). Copy
`.env.example` to `.env` in the repository root for local development; it is
read from there whatever the working directory.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
# The server's own .env, wherever the client launches it from. Never the
# working directory's: an MCP client may start the server in another project,
# whose .env could change ALLOWED_DOMAINS or DEV_MODE.
ENV_FILE = REPO_ROOT / ".env"


# Each test's own time for collecting its evidence, inside the run limit
# (roadmap step 6c, Abby 2026-11-14). PROVISIONAL until step 9 measures
# round 1's pages too: about twice the longest collect on round 2's ten
# frozen pages (Linux headless, judge off; in brackets), at
# least 60 s. Ceilings: a test gets its budget or TEST_BUDGET_SHARE of what
# is left of the run, whichever is smaller (checks.base.time_for).
TEST_BUDGETS_DEFAULT: dict[str, int] = {
    "2.A": 120,  # (1 s: waits on pass T, which runs beside the walk)
    "2.B": 120,
    "2.C": 120,
    "2.D": 120,
    "3.A": 240,  # (62 s; 117 s with its stepped capture)
    "4.A": 300,  # (112 s, 5144; 1.17.0: up to 160 hovered stops)
    "4.B": 60,  # (10 s)
    "4.C": 180,  # (65 s, 5340)
    "4.D": 120,  # (9 s; 1.11.0: up to 5 replays of about 9-17 s for before images)
    "4.E": 60,  # (0 s)
    "4.F": 540,  # (270 s, 4914)
    "5.A": 60,  # (11 s)
    "5.B": 60,
    "5.C": 60,
    "5.D": 600,  # (483 s, search: 98 fields)
    "5.F": 120,
    "5.G": 120,
    "5.H": 120,
    "9.A": 180,  # (56 s, home)
    "9.B": 180,  # (41.5 s longest in step 9a; ran out of 60 s once in a dry run)
    "9.C": 320,  # (160 s, search: 9 other pages, 49 clicks)
    "19.A": 460,  # 20 loads of 20 s: 10 suggested, 5 listed, 3 aliases, 2 searches
}


class Settings(BaseSettings):
    """MCP server settings. Override any field via environment variables."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Transport ─────────────────────────────────────────────────────────────
    mcp_transport: str = "stdio"
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8000

    # ── Sign-in (HTTP only) ───────────────────────────────────────────────────
    # "none": HTTP listens on loopback only. "oidc": every MCP request needs a
    # token from the OIDC provider (VAST's Keycloak app realm), through
    # FastMCP's OIDC proxy; only then may MCP_HOST be a public interface.
    # docs/plans/2026-11-06-hosted-auth.md.
    auth: Literal["none", "oidc"] = "none"
    # This server's public URL (https), e.g. https://tobi.example.gov.
    # Keycloak's redirect URI is {PUBLIC_BASE_URL}/auth/callback, and only
    # this host passes the Host check.
    public_base_url: str | None = None
    # .../realms/<realm>/.well-known/openid-configuration
    oidc_config_url: str | None = None
    oidc_client_id: str | None = None
    oidc_client_secret: SecretStr | None = None
    # Expected `aud` of upstream access tokens (Keycloak needs an audience
    # mapper for this); unset skips the audience check.
    oidc_audience: str | None = None
    # Signs the tokens this server gives MCP clients, and encrypts its stored
    # client registrations. Keep it stable, or every client signs in again.
    oidc_jwt_signing_key: SecretStr | None = None
    # Where MCP clients may ask to be sent back after sign-in. Claude Code
    # uses a localhost port; add e.g. a web client's callback here.
    oidc_client_redirect_uris: list[str] = Field(
        default_factory=lambda: ["http://localhost:*", "http://127.0.0.1:*"]
    )
    # Optional gate: a caller needs one of these values in the token claim
    # `group_claim` (VAMS groups such as VAST--<client>--<slug>, or NAMS
    # groups). Empty: any signed-in NASA user who passes NAMS.
    required_groups: list[str] = Field(default_factory=list)
    group_claim: str = "claim_groups"

    # ── Live log (demos only; off by default) ─────────────────────────────────
    # When on, livelog.py keeps the last events in memory (never on disk):
    # every MCP call with its full arguments and response, pictures included,
    # and every run's steps and progress lines, for every caller. GET /live
    # shows them, only with LIVE_LOG_TOKEN (it answers 404 otherwise). It
    # holds page text and answers, which the audit lines never do (Abby,
    # 2026-11-18): for a demo, then off again.
    live_log: bool = False
    live_log_token: SecretStr | None = None

    # ── Admin commands (admin.py) ───────────────────────────────────────
    # Over HTTP the server writes a fresh random token here at start (mode
    # 600, inside its container); `tobi508-admin` reads it to list and
    # cancel every caller's runs. Nothing outside the container can read it.
    admin_token_file: Path = Path(tempfile.gettempdir()) / "tobi508-admin.token"

    # ── Navigation policy ─────────────────────────────────────────────────────
    # Entries starting with "." match that suffix (".gov" matches "www.nasa.gov"
    # and "nasa.gov"). Other entries match a hostname exactly. Enforced on every
    # top-level navigation, including each redirect hop.
    allowed_domains: list[str] = Field(default_factory=lambda: [".gov", ".mil"])
    # file:// is allowed only when dev_mode is on (for local fixtures).
    dev_mode: bool = False
    max_redirects: int = Field(default=10, ge=0, le=50)
    # Every browser connection goes through egress.EgressProxy, which refuses
    # any host that resolves to a private, loopback, link-local, multicast,
    # reserved or cloud-metadata address, and any port not listed here.
    egress_ports: list[int] = Field(default_factory=lambda: [80, 443])
    # Dev mode only (ignored otherwise): addresses (CIDRs) the proxy lets
    # through, at any port, for the local fixture server. Exact match: an
    # IPv4-mapped form of a listed address is still refused.
    dev_allowed_addresses: list[str] = Field(default_factory=list)
    # Where a host's direct connections are re-signed by a gateway that
    # browsers do not trust (a cloud container: its HTTPS_PROXY), the proxy
    # checks each address as usual, then tunnels by name through this
    # http:// proxy, which resolves the name again (weaker against DNS
    # rebinding than connecting to the checked address). Off by default.
    upstream_proxy: str | None = None

    # ── Browser ───────────────────────────────────────────────────────────────
    # "chrome" = installed Google Chrome. "chromium" = Playwright's bundled build
    # (used in CI/containers where Chrome is not installed).
    browser_channel: str = "chrome"
    headless: bool = False
    # Extra Chromium flags. Empty for real runs; tests serve cross-origin
    # fixtures from two loopback hosts and turn off Local Network Access checks,
    # which block intercepted loopback requests (they never apply to public hosts).
    browser_args: list[str] = Field(default_factory=list)
    viewport_width: int = 1280
    viewport_height: int = 900
    # Every browser context ignores the page's Content-Security-Policy
    # (Playwright bypass_csp), so ANDI's injected script runs on pages whose
    # policy forbids inline scripts. Every load
    # of a run (recording, replays, pass T) uses the same setting, so the
    # page behaves the same in each; the report records it
    # (Versions.run_settings). Set false to test pages under their policy.
    bypass_csp: bool = True
    navigation_timeout_ms: int = 30_000
    # A replay loads from its recording, with no network, but serving a page
    # of large images or video from it is slow when loads overlap: round 2's
    # SVS pages (71-95 MB recordings) took 37 s with 4 loads at once and 79 s
    # with 8, so 30 s left two pages and their other-page reads untested
    # (2026-11-08). Replays wait longer; a page that never loads still fails.
    # Every report records it (Versions.run_settings).
    replay_navigation_timeout_ms: int = 120_000

    # ── Evidence ──────────────────────────────────────────────────────────────
    # The Tab press cap is not a setting: it comes from the 4.C spec
    # (3 x DOM inventory + 50, max 3,000; see traverse.tab_press_cap).
    # 4.C spec run limits; every report records them (Versions.run_settings).
    # settle_quiet_ms: the settle rule's DOM-quiet window after each key press.
    settle_quiet_ms: int = Field(default=150, ge=50, le=1000)
    record_scroll_passes: int = Field(default=1, ge=0, le=50)
    # Scroll down one window at a time before the passes above, so images
    # and content that load when they come into view (loading="lazy",
    # IntersectionObserver) are recorded; a jump to the bottom skips them
    # (roadmap step 6c: round 2's 14194, 14592 and 4914 lacked 16 lazy
    # images). The freeze turns it on (evals/agent/freeze.py).
    record_scroll_steps: bool = False
    # Extra milliseconds a recording waits after the page loads, and again
    # after its scroll, before the network-idle check, for apps that fetch
    # their data late (round 3's /data-governance-community/home recorded
    # 27 of 152 lines at 0). 0 keeps the old behaviour.
    record_extra_wait_ms: int = Field(default=0, ge=0, le=120_000)
    # The media store keeps the file each player chose (currentSrc) before
    # any alternative <source> (the freeze: those are the files a replay
    # plays; the alternatives can be gigabytes of ProRes).
    media_chosen_first: bool = False
    # The media store (2.A-2.D plan Q9): media saved in full while recording
    # so its byte ranges replay. None lifts the cap (a run with
    # no_time_limit, the user's choice when a file was over it).
    media_cap_mb: float | None = Field(default=50, gt=0)
    # Each test's budget in seconds (TEST_BUDGETS_DEFAULT above; JSON in the
    # environment replaces the whole table, a test not in it gets
    # test_budget_default_s), and the share of the run left that one test
    # may take at most.
    test_budgets_s: dict[str, int] = Field(
        default_factory=lambda: dict(TEST_BUDGETS_DEFAULT)
    )
    test_budget_default_s: int = Field(default=60, ge=1)
    test_budget_share: float = Field(default=0.5, gt=0, le=1)
    media_cap_s: float | None = Field(default=15, gt=0)
    # Wall clock for one run. Tests not finished in time are NEEDS_REVIEW
    # with the reason. 600 s since long polling: a call
    # no longer waits for the whole run (call_wait_s), so the limit no
    # longer has to fit client and proxy timeouts; it was 120 s, and the
    # time limit was the largest loss left after the post-round 1 fixes.
    run_limit_s: int = Field(default=600, ge=10)
    # Seconds the run limit grows by for each other page of the same site the
    # caller names (9.A-9.C: recording it and reading it).
    other_page_s: int = Field(default=20, ge=5)
    # Extra time for a page with content that keeps changing by itself (a
    # ticker, a carousel), added once pass T finds it (Abby, 2026-11-04, T1
    # (a)): every key press waits longer there, and 2.A-2.C probe it.
    moving_allowance_s: int = Field(default=45, ge=0, le=300)
    # A run is not held to run_limit_s unless the caller asks (Abby,
    # 2026-11-07: every development run left a large page's test undone
    # because the agent never put the no_time_limit choice to the user, and
    # long polling keeps the user informed while it runs). max_run_s still
    # stops a run that never ends.
    no_time_limit_default: bool = True
    max_run_s: int = Field(default=1800, ge=60)
    # How long one tool call waits for its run before it returns the job id
    # and progress (post-round 1 fixes 2 and 5, option C): under the common
    # 60 s MCP client timeout. The run goes on; tobi_run_status waits again.
    call_wait_s: int = Field(default=45, ge=1, le=600)
    # Browser runs one server does at once. A run waiting for a slot does not
    # use its own time limit (round1-answers: 12 at once overloaded 4 CPUs).
    max_concurrent_runs: int = Field(default=2, ge=1, le=32)
    # Controls one run of 9.C clicks at once, each on its own load of the
    # recording (3: 1.5 s a click against 2.5 s one at a time, on 4 CPUs).
    clicks_at_once: int = Field(default=3, ge=1, le=10)
    # Finished jobs kept in memory for tobi_run_status (the run folder is kept
    # for run_ttl_hours either way).
    job_keep_s: int = Field(default=86400, ge=60)
    # An other page's recording, and its reads, reused for this long within
    # one server session (pagecache.py); 0 turns the cache off.
    page_cache_s: int = Field(default=1800, ge=0)
    runs_dir: Path = REPO_ROOT / "runs"
    # Runs are working files, not an archive: deleted after this many hours.
    # Durable results belong in the user's codebase (saved from tool output).
    run_ttl_hours: float = Field(default=24, gt=0)

    # ── Frozen pages (evals only) ─────────────────────────────────────────────
    # A folder of recordings made once (evals/agent/freeze.py). When set, the
    # server replays a URL's recording instead of loading it live: the tested
    # page, other pages and 19.A's site search. "replay" refuses a URL with no
    # recording (a tool error, nothing fetched live); "tested_frozen" (the
    # agent eval) requires a recording of the tested page, and records other
    # pages of the same host live as usual (other pages, 19.A's search);
    # "record_missing" records a URL live and adds it (the freeze step). A
    # server setting, never a tool input: neither the caller nor page content
    # chooses a recording.
    frozen_pages_dir: Path | None = None
    frozen_pages_mode: Literal["replay", "tested_frozen", "record_missing"] = "replay"

    # ── Vendored tools ────────────────────────────────────────────────────────
    third_party_dir: Path = REPO_ROOT / "third_party"

    # ── Rules specs ───────────────────────────────────────────────────────────
    # One spec per TT test. Each spec's version comes from its own front matter
    # (spec_version) and is recorded in every report; it is not configurable.
    rules_dir: Path = REPO_ROOT / "specs" / "rules"

    # ── Versions recorded in every report ─────────────────────────────────────
    # "api": the server answers the question types in JUDGE_TYPES itself
    # (apijudge.py; the rest still go to the calling agent). "client": open
    # questions go to the calling agent (tobi_answer_questions). "auto" (the
    # default; Abby, 2026-11-18): "api" when JUDGE_BASE_URL and JUDGE_API_KEY
    # are both set, otherwise "client", resolved at startup, so a server
    # given a gateway judges and one without still runs. The report records
    # the resolved value. Settings come from the environment only; startup
    # fails if an explicit "api" lacks what its route needs.
    judge_backend: Literal["auto", "client", "api"] = "auto"
    # "anthropic-messages": a Messages API gateway (Luna; production).
    # "cli": `claude -p` (development and the gate; not in the image).
    judge_route: Literal["cli", "anthropic-messages"] = "anthropic-messages"
    judge_base_url: str | None = None
    judge_api_key: SecretStr | None = None
    judge_auth_header: str = "x-api-key"
    judge_model: str = "claude-sonnet-5-5"
    # Test ids whose questions the server answers, comma separated (for
    # example "4.A,4.D"), or "all": every implemented test (the default;
    # Abby, 2026-11-18: a pinned server judge, unsure included, beats the
    # calling agent's answers). Empty: none.
    judge_types: str = "all"
    judge_concurrency: int = Field(default=3, ge=1, le=16)
    judge_call_timeout_s: int = Field(default=300, ge=10)
    # A run's whole judging phase stops here; what is left stays open.
    judge_cap_s: int = Field(default=900, ge=30)
    # Identifier of the model that answers open questions, if any. With the
    # api backend it is set from the model and prompt (versions.py).
    judging_model: str = "none"

    @property
    def judge_types_set(self) -> set[str]:
        types = {t.strip() for t in self.judge_types.split(",") if t.strip()}
        if "all" in {t.lower() for t in types}:
            from tobi508.checks import REGISTRY

            return {t.value for t in REGISTRY}
        return types

    @model_validator(mode="after")
    def _judge_is_complete(self) -> Settings:
        if self.judge_backend == "auto":
            have_gateway = bool(self.judge_base_url and self.judge_api_key)
            self.judge_backend = "api" if have_gateway else "client"
            return self
        if self.judge_backend == "api" and self.judge_route == "anthropic-messages":
            missing = [
                n
                for n, v in (
                    ("JUDGE_BASE_URL", self.judge_base_url),
                    ("JUDGE_API_KEY", self.judge_api_key),
                )
                if not v
            ]
            if missing:
                raise ValueError(
                    "JUDGE_BACKEND=api with JUDGE_ROUTE=anthropic-messages "
                    f"needs {', '.join(missing)}"
                )
        return self


settings = Settings()
