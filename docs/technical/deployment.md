# Deployment

How the public API and web app are deployed, and why.

```text
Local pipeline ──► data release (Gold export + SHA-256)
                          │
master ──► CI ──► CD: build the API image with the verified export ──► GHCR
   │                                                                    │ deploy hook
   │                                                                    ▼
   └──► Streamlit Community Cloud (web) ──── HTTP ────► Render (API and /docs)
```

## The API image contains its data

**Problem.** The hosting has no disk that survives a restart, and CI has no real
data.

**Decision.** The Gold export is published as a file of a GitHub release.
`docker/api/Dockerfile` downloads it, checks its SHA-256 and stores it in the
image. Both the release and the checksum are written in the Dockerfile.

**Why.** An image always serves the same data, a cold start downloads nothing, and
new data goes through a pull request. If the published file changes, the build fails.

## Data releases are separate from code releases

**Decision.** Data is published as `data-<YYYYMM>`, marked as a pre-release so that
the latest code version stays first. The name is the data cut-off. If the same
month is published again, add a suffix (`data-202608.1`) instead of replacing
the file.

**Why.** Code and data change at different times. The public data changes only on
purpose, and the web app always shows its cut-off.

**Alternative.** Object storage such as Cloudflare R2 or S3 was considered. It
would hold the same file, of about 100 MB, with one more service to look after. It
makes sense when the pipeline runs in the cloud and publishes without a local
machine, which is planned for v4.0.0.

To publish new data, with an up-to-date export:

```bash
tar --sort=name --owner=0 --group=0 --numeric-owner -czf gold_export.tar.gz -C data/exports gold_bi
sha256sum gold_export.tar.gz
gh release create data-<YYYYMM> gold_export.tar.gz --prerelease --latest=false
```

Then change `GOLD_RELEASE` and `GOLD_SHA256` in `docker/api/Dockerfile`. CI starts the
image and fails if the data lacks a table that the API checks at startup.

A change that needs a new Gold table therefore needs a data release first.

## Every merge to master is deployed

**Decision.** After CI, CD publishes the images, asks Render to deploy the API image
of that commit and waits until `/health` reports it. Streamlit Community Cloud
updates the web app from master by itself.

**Why.** The web app and the API come from the same code. The deploy hook only
queues the deployment, so without the check a failure would go unnoticed.

**Limits.** The web app updates a few minutes before the API. A new page can fail
during that time if it needs a new endpoint.

## Hosting

| | API | Web app |
|---|---|---|
| Service | Render, free plan | Streamlit Community Cloud |
| Runs | GHCR image `cnmv-api` | `app/streamlit_app.py` from master, Python 3.12 |
| Sleeps | After 15 minutes without requests | After 12 hours without visits |
| Settings | Health check path `/health` | Secret `API_URL`, the address of the API |

GitHub Actions needs the secret `RENDER_DEPLOY_HOOK_URL` and the variable `API_URL`.
Without the variable, CD skips the deployment.

The deploy hook lets anyone who has it start a deployment, so it is stored as a
secret. The API only reads public data, so it has no login.
