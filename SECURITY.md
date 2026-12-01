# Security policy

## Reporting a vulnerability

Write to **tordagaz@gmail.com** with a short description and, if you can, a reproduction. Please do not
open a public issue and do not test against other people's accounts.

We answer within 3 business days. If the report is valid we fix it, credit you if you want, and publish
a note in [CHANGELOG.md](CHANGELOG.md).

## In scope

- The hosted endpoint `https://fundingscope.tech/mcp` and `/v1/*`: authentication bypass, quota or
  billing circumvention, injection, response-splitting, SSRF.
- This repository: the stdio bridge (`src/fundingscope_mcp/`) — command execution, credential leaks,
  unexpected outbound requests.
- The site and checkout: `https://fundingscope.tech/pay/*`, `/auth/*`, `/me`.

## Out of scope

- Denial of service, load testing, spam.
- Reports produced only by automated scanners with no explanation of impact.
- Missing headers on endpoints that return no user data.
- Social engineering, physical access, third-party services (GitHub, Glama, exchanges).

## What we already do

- The service is read-only: no exchange API keys, no order placement, no custody of funds.
- API keys are stored as hashes with a server-side pepper; the plaintext is shown once at creation.
- Payments are verified on-chain by amount and recipient; the checkout never asks for a seed phrase or
  a wallet connection.
- Secrets live in `.env` on the server and are never committed. The repository contains placeholders only.
- This public repository contains the bridge, tool schemas and documentation — no server code, no
  credentials, no customer data.
