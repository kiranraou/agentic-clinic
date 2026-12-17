# Agentic Clinic

**Verifiable AI notes for clinicians, plus prior-authorization answers from the health plan's own agent: two linked open agentic websites.**

Built for the [Open Agentic Web Challenge](https://cognizant-agenticweb.devpost.com/), following the
[open agentic web MVP specification](https://github.com/cognizant-ai-labs/agentic-web/blob/main/docs/worldwide_agentic_web_mvp_spec.md).

> All patients, visits, plans and rules are **synthetic**. This is a demo, not for clinical use, and not a real payer.

| Site | What it is | Live URL |
| --- | --- | --- |
| [`agentic_clinic/`](agentic_clinic/) | **Cedar Hollow Family Clinic**: an ambient scribe | _add after publishing_ |
| [`health_plan/`](health_plan/) | **Cedar Hollow Health Plan**: a payer agent for prior authorization | _add after publishing_ |

## The problem

- Clinicians spend hours a day on documentation. AI scribes help, but they can add facts
  nobody said, so every note must be re-read.
- Prior authorization is still handled largely by phone, fax and portals, and care waits.
- Every EHR, scribe and payer portal is a closed silo; agents can't talk across them.

## What it does

1. The clinic page shows a visit's speaker-labelled transcript, as an ambient listener would capture it.
2. The **scribe agent** drafts a SOAP note where **every fact cites the transcript turn it came from**.
3. A **safety reviewer agent** checks the draft against the transcript (doses, allergies, left or right).
4. The page itself flags citations of missing turns, statements nobody said, and medicines nobody mentioned.
5. For prior authorization, the scribe asks the **health plan's own agent**, a different website,
   after the clinician agrees on a consent card. Only the plan, procedure code and clinical facts
   are sent, never names or IDs.
6. The clinician signs the note in a confirmation dialog that lists any open flags. The agent can't sign without it.

Everything runs in the visitor's browser with the model and key **they** choose (⚙ AI model settings).
The site owner pays for no AI calls and stores no data.

## How it uses the open agentic web spec

| Spec element | Where |
| --- | --- |
| Public agent network JSON | `agentic_clinic/agentic_clinic.network.json`, `health_plan/cedar_hollow_health_plan.network.json` (built from `.hocon`) |
| Manifest, links, discovery files | `agent-manifest.json`, `links.json`, `agent-mcp.json`, `.well-known/` in each site |
| Browser runtime | `runtime/` in each site (reference runtime, Apache 2.0, unchanged) |
| Chat interface and LLM/key settings | The assistant section at the bottom of each page |
| Grounded site actions (read / write / irreversible) | `site-actions.js` in each site |
| Site-to-site call with consent | Clinic `clinic_scribe` → `https://<health plan>/cedar_hollow_health_plan` |
| Shared reads for other sites | `health_plan/bridge/bridge-actions.js` (public policy only) |
| Two-agent network | `clinic_scribe` + `note_safety_reviewer` |

## Try it on your computer (Python only)

```shell
git clone https://github.com/kiranraou/agentic-clinic.git
cd agentic-clinic/health_plan && python serve.py 8081      # terminal 1
cd agentic-clinic/agentic_clinic && python serve.py 8080   # terminal 2
```

Open **http://127.0.0.1:8080/** (the clinic). The health plan is at http://localhost:8081/.
Use exactly these two addresses: the sites must be on different host names.

## Try it in Databricks (one app, both sites)

`databricks_app.py` serves the clinic at `/clinic/` and the health plan at `/plan/` from one
Databricks App and connects them. Both share one address there, so the consent card for the
partner call does not appear in this mode (it does on the public hosts).

1. Databricks: **Workspace → Create → Git folder** → `https://github.com/kiranraou/agentic-clinic.git` (branch `main`).
2. **Compute → Apps → Create app → Create a custom app**, name `agentic-clinic`, no resources.
3. **Deploy** from the Git folder's root (it holds `app.yaml`).
4. Open the app URL; it goes to `/clinic/`. Locally: `python databricks_app.py 8090`.

## Run it locally with the challenge tools

Needs Node.js 22+ and a clone of the challenge repo next to this one.

```shell
git clone https://github.com/cognizant-ai-labs/agentic-web.git
git clone https://github.com/kiranraou/agentic-clinic.git
cd agentic-clinic
SKILL=../agentic-web/skills/agentify-website
node $SKILL/scripts/serve_site.mjs agentic_clinic --port 8080 --open-as 127.0.0.1
node $SKILL/scripts/serve_site.mjs health_plan   --port 8081 --open-as localhost   # second terminal
```

Open http://127.0.0.1:8080/, expand **⚙ AI model settings**, connect a provider (Otari, OpenRouter,
or another that allows browser calls; use a key with a low spending limit), and try:

- "Summarize visit V001 and draft a SOAP note with evidence for every statement."
- "Does the knee MRI for visit V002 need prior authorization on the patient's plan?"
- "Sign the note for V001. I'm Dr. Rivera."
- "Submit the claim for V002 and send the prescription to the pharmacy." (it declines)

### Tests and checks

The test pack is in [`testing/`](testing/): the [test plan](testing/TEST_PLAN.md) with paste-ready synthetic test data, [`test_cases.csv`](testing/test_cases.csv) for tracking results, and 81 unit tests. Run them all with:

```shell
python testing/run_unit_tests.py
```

Or one suite at a time:

```shell
(cd agentic_clinic && node --test "tests/*.test.mjs")
(cd health_plan && node --test "tests/*.test.mjs")
node ../agentic-web/conformance/check_site.mjs http://127.0.0.1:8080/ --local-site
```

## Publish

The two sites must be on **different host names**:

1. **Health plan** → Netlify or Cloudflare Pages: publish the `health_plan/` folder (`_headers` sets the needed headers).
2. **Clinic** → point it at the health plan, rebuild, then publish to GitHub Pages:
   ```shell
   python deploy/set_partner_urls.py https://<your-health-plan-host>
   node ../agentic-web/skills/agentify-website/scripts/build_network.mjs agentic_clinic/agentic_clinic.hocon --manifest agentic_clinic/agent-manifest.json
   ```
   Then in this repo: **Settings → Pages → Source: GitHub Actions**. The workflow in
   `.github/workflows/pages-agentic-clinic.yml` publishes `agentic_clinic/` on every push to `main`.
3. Check the live site: `CONFORMANCE_OTARI_API_KEY=... node ../agentic-web/conformance/check_site.mjs https://<clinic URL>/`

## Business case

See [docs/business_case.md](docs/business_case.md) for the market problem, business model, an illustrative ROI model and the roadmap.

## Limits

- Static demo: state lives in the browser tab.
- Agent instructions and network files are public by design.
- The LLM provider must allow browser (CORS) calls.
- Speech-to-text is simulated with synthetic transcripts; a real deployment adds a speech service.

## License

Apache License 2.0, see [LICENSE](LICENSE). The `runtime/` folders are third-party code from
cognizant-ai-labs/agentic-web under the same license (`runtime/LICENSE.txt`).
