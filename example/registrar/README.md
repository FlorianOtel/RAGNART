# registrar example

A template, not a runnable instance. A real instance's configuration and
deployment files live in their own private repository, named
`RAGNART-<role>-<name>` (role is one of `registrar`, `source`, `client`;
name identifies the particular instance). The design is in
`docs/RAGNART-design.md` §2.4. The split between this public repository and the private instance
repositories is decision D60 (`docs/RAGNART-design.md` §14).

Files in this folder:

- `ragnart.yaml.example`: the registrar's configuration, with placeholder values. It loads with
  `ragnart/config.py`'s `load_config()`, so a copy with its placeholders filled in passes the same check.
- `ragnart-example.service`: one representative systemd unit, showing the `RAGNART_CONFIG` and
  `RAGNART_PYTHON` variables every unit must set.
- `ragnart-example.plist`: the launchd counterpart of the service unit (`KeepAlive`, loopback bind).
- `ragnart-example-timer.plist`: the launchd counterpart of a `.service` plus `.timer` pair (`StartCalendarInterval`).

| Dimension | Fill in for your instance |
|---|---|
| Service manager | systemd (`.service` and `.timer`) / launchd (one plist per job) / ... |
| Model serving location (embeddings) | <URL> |
| Model serving location (reranker) | <URL> |
| Qdrant location | <URL>, native or containerised |
| Network exposure | which ports, bound to which interface |
| Secrets location | <path> |
| Backup target | <path> |
| Config path | wherever RAGNART_CONFIG / --config points |

## launchd (macOS)

On macOS the same two roles are written as launchd property lists instead of systemd units. The templates are
`ragnart-example.plist` (the search service, kept alive) and `ragnart-example-timer.plist` (the scheduled
ingestion run).

- **One plist replaces a unit pair.** A systemd `.service` plus its `.timer` becomes one plist. The schedule
  lives in the same file as the command it starts: `StartCalendarInterval` (local times) or `StartInterval`
  (seconds), with no separate timer unit.
- **`KeepAlive` for services.** The search service sets `KeepAlive` and `RunAtLoad`, so launchd restarts it when
  it exits, as `Restart=on-failure` does under systemd. The scheduled job sets neither and runs only at its times.
- **Install.** Copy the filled-in plist to `~/Library/LaunchAgents/`, then load it with
  `launchctl bootstrap gui/$UID <plist>`. `launchctl bootout gui/$UID <plist>` unloads it.
- **Logs.** launchd has no journal. Each plist names its output in `StandardOutPath` and `StandardErrorPath`.
- **Bind address.** The search template listens on loopback (`127.0.0.1`, not `localhost`: on macOS `localhost` can resolve to `::1` only, and clients connect to `127.0.0.1`). Bind wider only on purpose.
- **Where the real plists live.** As with the systemd units, a real instance's filled-in plists belong in its own
  private repository, `RAGNART-<role>-<name>`, never in this public folder.
