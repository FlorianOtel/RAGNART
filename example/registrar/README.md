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

| Dimension | Fill in for your instance |
|---|---|
| Service manager | systemd / launchd / ... |
| Model serving location (embeddings) | <URL> |
| Model serving location (reranker) | <URL> |
| Qdrant location | <URL>, native or containerised |
| Network exposure | which ports, bound to which interface |
| Secrets location | <path> |
| Backup target | <path> |
| Config path | wherever RAGNART_CONFIG / --config points |
