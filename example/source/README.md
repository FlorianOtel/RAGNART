# source example

A template, not a runnable instance. A real instance's configuration and
deployment files live in their own private repository, named
`RAGNART-<role>-<name>` (role is one of `registrar`, `source`, `client`;
name identifies the particular instance). The design is in
`docs/RAGNART-design.md` §2.4. The split between this public repository and the private instance
repositories is decision D60 (`docs/RAGNART-design.md` §14).

Files in this folder:

- `endpoint.yaml.example`: an endpoint's (source-side) configuration, with placeholder values.
- `com.ragnart.ingest.plist`: a macOS LaunchAgent that runs the endpoint runner on a schedule.
- `ragnart-ingest-app/`: a small macOS launcher app. The LaunchAgent starts the runner through it, so
  macOS charges Local Network access to the app rather than to a shared Python. Build it on the Mac with
  its `build.sh`.

Every path and host in the macOS files is a placeholder: `YOUR_USERNAME`, `YOUR_HOST`, `YOUR_HOME`.
Replace them with your own before use.

| Dimension | Fill in for your instance |
|---|---|
| Service manager | systemd / launchd / ... |
| Registrar the endpoint submits to | <URL> |
| Network exposure | which ports, bound to which interface |
| Secrets location | <path> |
| Config path | wherever `--config` points |
