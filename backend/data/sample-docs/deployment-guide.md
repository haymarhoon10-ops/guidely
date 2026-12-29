# Production Deployment and CI/CD Guide

## Release Schedule
Standard production releases run Monday through Thursday between 09:00 and 16:00 UTC. Friday deployments are frozen except for approved SEV-1 hotfixes signed off by an Engineering Director.

## Automated CI Pipeline
Every pull request runs GitHub Actions checks including Ruff linting, Pytest unit tests, ESLint, Vite production build validation, and container vulnerability scanning via Trivy. Any high or critical CVE blocks deployment until patched or formally waived by Security.

## Canary Rollout Strategy
Production deployments use a progressive canary rollout:
- Stage 1: Route 5% of live traffic to the new build and monitor for 15 minutes.
- Stage 2: Increase traffic to 25% if HTTP 5xx error rate stays below 0.2% and p95 latency stays under 350ms.
- Stage 3: Promote to 100% of traffic after 30 minutes of clean metrics.

## Database Migrations
All schema migrations must be backward compatible using the expand-and-contract pattern so older application pods continue running safely during rolling updates. Destructive column drops must occur in a separate release at least one week after the application stops reading the old column.

## Post-Deployment Verification
After reaching 100% traffic, the release engineer runs the smoke test suite against production health endpoints (`/health` and `/metrics`) and verifies zero anomalous alerts in the #prod-alerts Slack channel for 20 minutes.
