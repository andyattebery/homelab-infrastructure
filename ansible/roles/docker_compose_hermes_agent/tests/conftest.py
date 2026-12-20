"""Keep pytest out of tests/roles/: its docker_compose_hermes_agent is a link to ../../, so pytest would recurse through
it and collect the same tests dozens of times (ansible/tests/README.md, "Role resolution")."""

collect_ignore = ["roles"]
