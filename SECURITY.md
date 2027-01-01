# Security policy

## Reporting

Please report security problems privately to the repository owner (GitHub: @aliloay) rather than in a public issue.

## What is never in this repository

`.env` files, `secrets.h` (Wi-Fi and device keys), `camera*.env` (camera accounts), `tools/knowledge/config.json`, the PC install kit's enrolment key, face enrolment data and models, unblurred camera images, database dumps and the n8n data volume. All are git-ignored; templates (`*.example*`) contain placeholders only.

## Practices in the code

- Passwords hashed with Argon2id (bcrypt hashes upgraded on sign-in); JWT sessions; role checks per route.
- Device, automation and knowledge keys compared in constant time; services bound to 127.0.0.1 where they need no LAN access.
- HTTPS with a local CA (the CA private key is kept outside the nginx folder); strict security headers and a CSP that allows only the portal itself.
- Firewall rules limited to 192.168.1.0/24 and exact ports.
- No endpoint can command a robot; assistants cannot act on hardware.

## Known exposure

Earlier public versions of the project contained three start passwords. They are not in this repository, neither in the files nor in the history, but they count as disclosed: change every live account that still uses one. New accounts take their start password from `.env` (`SEED_ADMIN_PASSWORD`, `SEED_STAFF_PASSWORD`, `SEED_STUDENT_PASSWORD`) or get a random one. The daily briefing warns about them when the old values are listed in the local `.env` (`PUBLISHED_DEFAULT_PASSWORDS`).

Details: [docs/SECURITY.md](docs/SECURITY.md), [docs/release/REPOSITORY_PRE_UPDATE_AUDIT.md](docs/release/REPOSITORY_PRE_UPDATE_AUDIT.md).
