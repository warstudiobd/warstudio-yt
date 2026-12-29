# How to build and deploy the Blender renderer

Two routes. **Route A needs no token and no GitHub secret** — use it unless you
have a reason not to.

---

## Route A — connect Hugging Face to GitHub (recommended, zero secrets)

Because this repository is **public**, HF Spaces can build straight from it.
No `HF_TOKEN`, no `HF_SPACE_ID`, nothing to copy.

1. Go to <https://huggingface.co/new-space>.
2. **Space name**: `warstudio-blender` (or anything you like).
3. **SDK**: choose **Docker**.
4. **Hardware**: CPU basic (free).
5. **Visibility**: Public.
6. Under **Repository**, instead of starting empty, pick **"Link a repository"**
   and point it at:
   ```
   https://github.com/warstudiobd/warstudio-yt
   ```
   Then set the **build root / folder** to `hf_space`.
   HF reads `hf_space/README.md` for its metadata and builds the
   `hf_space/Dockerfile` from there.
7. Create the Space. First build takes **5–15 minutes** (it downloads the
   Blender tarball, which is a few hundred MB).

After that, **every push to `main` that touches `hf_space/**` rebuilds it
automatically**. You never touch a token.

Test it once the Space says Running:

```bash
curl -s https://<your-username>-warstudio-blender.hf.space/health
# {"status":"ok"}
```

---

## Route B — use the GitHub Action (`deploy-blender-hf.yml`)

Use this if you prefer deploying from GitHub rather than linking the repo, or if
you later make the repository private.

### 1. Create the Space first

<https://huggingface.co/new-space> → name `warstudio-blender`, SDK **Docker**,
Public. An empty Space is enough; the workflow pushes the files into it.

### 2. Get a token

<https://huggingface.co/settings/tokens> → **Create new token** → role
**Write**. Copy it.

### 3. Add it to GitHub

GitHub → **Settings → Secrets and variables → Actions**

- **Secrets** tab → New repository secret
  - Name: `HF_TOKEN`
  - Value: the token from step 2
- **Variables** tab → New repository variable
  - Name: `HF_SPACE_ID`
  - Value: `<your-username>/warstudio-blender`

### 4. Run it

Actions → **Deploy Blender Renderer to Hugging Face** → **Run workflow**.

It copies `hf_space/.` to a temp repo and force-pushes to the Space, which then
rebuilds. The step prints the Space URL as a notice.

---

## Verifying a deploy

The Space's own **Files** tab should show `Dockerfile`, `app.py`, `README.md`
at the root — not inside a `hf_space/` folder. If they are nested one level
deep, the build fails with "Dockerfile not found"; that is the mistake Route A
avoids by setting the build root.

Useful endpoints once it is running:

| URL | What it tells you |
| --- | --- |
| `/health` | `{"status":"ok"}` — the app started |
| `/scenes` | presets, engines, resolution |
| `/docs` | FastAPI's interactive page, where you can try `/render` in a browser |

---

## Local test before deploying (optional)

You can build the same image on your own machine:

```bash
cd hf_space
docker build -t blender-render .
docker run -p 7860:7860 blender-render
curl -s localhost:7860/health
curl -s -X POST localhost:7860/render \
  -H 'content-type: application/json' \
  -d '{"scene":"cube","frames":24}' -o out.mp4
```

The first build is slow (Blender tarball). A 24-frame cube render takes roughly
10–40 seconds on a laptop.

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Space build fails, "no matching manifest" | SDK set to something other than Docker | Recreate the Space with SDK = Docker |
| `Unknown engine BLENDER_EEVEE_NEXT` | Old Blender was installed | Check the build log's `blender --version` line; it must be ≥ 4.2 |
| `/render` returns 500 with a Blender traceback | Scene error | The response body contains the tail of the Blender log |
| `/render` hangs and then 500s | Render exceeded `RENDER_TIMEOUT_SEC` (default 1800) | Fewer frames, or a faster engine (`BLENDER_WORKBENCH`) |
| Two renders at once, second one slow | Expected — renders are serialised | By design; Blender is memory-hungry |
| Action fails on `HF_SPACE_ID` | Variable not set | Add it under Settings → Secrets and variables → Actions → Variables |
