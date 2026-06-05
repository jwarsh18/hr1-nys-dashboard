# How to Share This Dashboard with Clients

## Option A — 2 minutes, fully secure (recommended)

### One-time setup

Run this in PowerShell from the `hr1-dashboard` folder:

```powershell
.\deploy.ps1
```

This will:
1. Refresh the data from your Excel tracker
2. Open a browser to log into Azure (use your McKinsey account)
3. Create an Azure Static Web App and deploy the dashboard
4. Print the live **HTTPS URL**
5. Save the URL to `site-url.txt` and the deploy token to `deploy-token.txt`

### After the first deploy — lock down access

1. Go to [portal.azure.com](https://portal.azure.com)
2. Search: **Static Web Apps** → open `hr1-nys-dashboard`
3. Click **Authentication** in the left menu
4. Add provider: **Microsoft**
5. Under **Role management**, click **Add** and enter each client stakeholder's work email
6. Assign role: `authenticated`
7. Save

Now only invited emails can view the dashboard.

### Update the dashboard (when tracker changes)

```powershell
$token = Get-Content deploy-token.txt
.\deploy.ps1 -DeploymentToken $token
```

---

## Option B — 30 seconds, link-accessible (no login required)

For a quick demo or internal review without waiting for Azure auth:

1. Go to **[netlify.com/drop](https://app.netlify.com/drop)** in your browser
2. Drag the entire `hr1-dashboard` folder onto the page
3. You get a URL immediately — e.g. `https://random-name-abc123.netlify.app`

**Note:** This URL is publicly accessible to anyone who has it. Do not use for final client delivery. Use Option A for anything with real client data.

---

## What the client sees at the URL

- Summary KPI cards: Consistent / Inconsistent / Needs Clarification / Pending CMS Guidance
- Filterable table of all 131 decisions
- Click any row for side-by-side: Client Decision vs CMS IFR excerpt
- Filters by provision, category, alignment, status
- Export to CSV

---

## Updating for a new client / new state

1. Copy this `hr1-dashboard` folder and rename it (e.g. `hr1-ohio-dashboard`)
2. In `scripts/parse-excel.py`, update `EXCEL_PATH` to the new client's tracker
3. Update the `meta.client` name in the `main()` function
4. Run `deploy.ps1 -SiteName hr1-ohio-dashboard` to deploy separately
