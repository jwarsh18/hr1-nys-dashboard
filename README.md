# HR1 Compliance Dashboard

A static web dashboard that compares client HR1 implementation decisions against the CMS Community Engagement Interim Final Rule (June 3, 2026).

---

## Files

| File | Purpose |
|------|---------|
| `index.html` | Dashboard shell |
| `styles.css` | Styling |
| `app.js` | All interactivity — filters, table, detail panel, export |
| `data/bundle.js` | All decision and comparison data (auto-generated) |
| `scripts/parse-excel.py` | Regenerates `data/` JSON and `bundle.js` from the Excel tracker |
| `staticwebapp.config.json` | Azure Static Web Apps auth and routing config |

---

## Refreshing data when the tracker changes

1. Update the Excel tracker at:
   ```
   c:\Users\Jonathan Warsh\OneDrive - McKinsey & Company\Desktop\Cursor practice\
   20260501_HR1 Eligibility Decisions Tracker_vHUB.MASTER.xlsx
   ```

2. Regenerate the data:
   ```powershell
   python scripts\parse-excel.py
   ```

3. Redeploy (see Deployment section below).

---

## Deployment to Azure Static Web Apps

### Prerequisites

- [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli-windows) installed and logged in (`az login`)
- [SWA CLI](https://azure.github.io/static-web-apps-cli/) installed: `npm install -g @azure/static-web-apps-cli`
- An Azure subscription (McKinsey firm subscription or client co-managed subscription)

### One-time setup

```powershell
# 1. Log in to Azure
az login

# 2. Create a resource group (or use an existing one)
az group create --name rg-hr1-dashboard --location eastus

# 3. Create the Static Web App
az staticwebapp create `
  --name hr1-nys-dashboard `
  --resource-group rg-hr1-dashboard `
  --location eastus2 `
  --sku Free

# 4. Get the deployment token
az staticwebapp secrets list `
  --name hr1-nys-dashboard `
  --resource-group rg-hr1-dashboard `
  --query "properties.apiKey" -o tsv
```

### Deploy

```powershell
# From the hr1-dashboard directory:
swa deploy . `
  --deployment-token <token-from-above> `
  --app-location "." `
  --env production
```

### Enable authentication (Entra ID)

After deploying, go to the [Azure Portal](https://portal.azure.com):

1. Navigate to your Static Web App → **Authentication**
2. Add provider: **Microsoft (Entra ID)**
3. Under **Role management**, add client stakeholder emails and assign the `authenticated` role
4. Save — users not in the list will see a login prompt and be denied access

### Re-deploy after tracker update

```powershell
python scripts\parse-excel.py
swa deploy . --deployment-token <token> --env production
```

---

## Adding a new client

1. Copy this entire `hr1-dashboard` folder
2. In `scripts/parse-excel.py`, update `EXCEL_PATH` to point to the new client's tracker
3. Update `meta.client` in the `main()` function
4. Create a new Azure Static Web App resource with a different name (e.g., `hr1-ohio-dashboard`)
5. Deploy and add that client's stakeholder emails to the auth list

---

## Local preview

Open `index.html` directly in a browser (works offline — all data is embedded in `data/bundle.js`).

---

## Disclaimer

This tool is a decision support aid. It is not legal advice. Alignment determinations require human review by qualified policy and legal staff against current CMS guidance.
