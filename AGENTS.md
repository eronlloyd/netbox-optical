# Instructions for coding agents

This repository is a NetBox plugin for modeling and planning optical networks. It is part of the ictdesign family: the library
([eronlloyd/ictdesign](https://github.com/eronlloyd/ictdesign)) holds calculations and
reference data, and this plugin models them in NetBox.

- Work on a short-lived branch and open a pull request against `main`; Eron merges. One open
  pull request per branch.
- Before starting an issue, check its assignee and the `claimed` label; claim it (assign it
  and add the label) and don't start on an issue someone else has claimed.
- Put calculations and reference data in `ictdesign`, not here; the plugin stores and shows
  them.
- Put the unit in every quantity's name (`length_m`, `area_m2`).
- Use American spelling (*fiber*, *meter*, *color*).
- Cite a standard's document and clause; never quote its text or reproduce its tables.
- Never put private claude.ai links (sessions, projects, threads, artifacts) in commits, pull
  requests, issues, comments or repo files: they open only for the owner and leak IDs. Leave
  out the `Claude-Session:` trailer and the session footer, write *Requested by* without a
  link, and describe a private document in words instead of linking it.
  `python3 scripts/private_links.py` checks the files; the *Hygiene* workflow checks each pull
  request's commits and description.
- Never put an issue number in a pull request's title; write "Closes #N" in the description.
