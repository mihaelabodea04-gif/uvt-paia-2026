# Phase 1 — UI evidence

Captured from the running stack (PostgreSQL 17 + FastAPI + Vite) with headless Chrome after the
end-to-end script (`.tools/qa/phase1-e2e.mjs`) passed. These are the screens a Phase 1 reviewer needs.

## Clients list

![Clients list](clients.png)

Signed in as the seeded demo freelancer. Shows the workspace in the sidebar, the role badge, the client
table with inherited-vs-explicit currencies (`EUR` + "inherited"), payment terms, and row actions.

## New client drawer

![Client drawer](client-drawer.png)

The create/edit form. The header stays fixed while the fields scroll, and the footer (Cancel / Create)
stays reachable — the overlay is a `position: fixed` drawer over a dimmed backdrop.

## Business profile

![Workspace settings](workspace-settings.png)

Workspace profile: legal identity, address, reporting currency and fiscal-year start (day limited to
1–28), plus bank details. Saving uses a merge patch, so untouched fields are not sent.
