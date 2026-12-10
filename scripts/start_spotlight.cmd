@echo off
rem Sentry Spotlight: local trace viewer, no account needed.
rem Then open http://localhost:8969 (it redirects to the Spotlight UI, which reads events from this machine).
npx --yes @spotlightjs/spotlight@5.0.0 serve --port 8969
