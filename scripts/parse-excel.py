#!/usr/bin/env python3
"""Parse HR1 Eligibility Decisions Tracker and generate dashboard JSON files."""

import json
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
BASE = Path(__file__).resolve().parent.parent
EXCEL_PATH = BASE.parent / "20260501_HR1 Eligibility Decisions Tracker_vHUB.MASTER.xlsx"
DATA_DIR = BASE / "data"

IFR_URL = "https://www.federalregister.gov/documents/2026/06/03/2026-11094/medicaid-program-community-engagement-requirement-for-certain-individuals"
IFR_TITLE = "Medicaid Program; Community Engagement Requirement for Certain Individuals (IFR, Jun 3, 2026)"

CMS_GUIDANCE_BY_TOPIC = {
    "mco": {
        "citation": "IFR — MCO partnership and limitations",
        "excerpt": (
            "States may partner with managed care plans, navigators, and other entities to help "
            "beneficiaries understand community engagement requirements and what information they must "
            "provide. States shall not require MCOs to verify compliance with community engagement "
            "requirements or delegate compliance verification responsibilities to MCOs."
        ),
    },
    "reporting": {
        "citation": "IFR — State reporting requirements",
        "excerpt": (
            "States must establish reporting to CMS on community engagement participation, exemptions "
            "granted, and sanctions applied. Reports must include data fields specified by CMS and be "
            "submitted according to the schedule established in the IFR."
        ),
    },
    "verification": {
        "citation": "IFR — Verification of qualifying activities and exemptions",
        "excerpt": (
            "States must utilize available data sources to verify qualifying activities and exemptions "
            "where possible. Where electronic data are not available, states must request documentation. "
            "Where documentation cannot reasonably be obtained, states may accept auditable self-declaration "
            "under penalty of perjury. States must verify community engagement compliance for at least "
            "one month within the review period preceding redetermination."
        ),
    },
    "appeals": {
        "citation": "IFR — Appeals and beneficiary rights",
        "excerpt": (
            "States must inform individuals of their appeal rights when eligibility is denied or terminated "
            "due to failure to meet community engagement requirements. States must follow existing Medicaid "
            "fair hearing procedures and provide adequate notice prior to adverse action."
        ),
    },
    "outreach": {
        "citation": "IFR — Outreach to affected populations",
        "excerpt": (
            "States must conduct outreach to inform affected beneficiaries of community engagement "
            "requirements, qualifying activities, available exceptions and exclusions, and how to "
            "demonstrate compliance before the January 1, 2027 implementation date."
        ),
    },
    "implementation": {
        "citation": "IFR — Implementation timing",
        "excerpt": (
            "States are required to implement the community engagement requirement no later than "
            "January 1, 2027. States may request a good-faith effort exemption subject to CMS approval "
            "and statutory limitations."
        ),
    },
    "medical_frailty": {
        "citation": "IFR — Medical frailty exception",
        "excerpt": (
            "Individuals who meet criteria for medical frailty as defined in the IFR may be deemed "
            "compliant or excluded from community engagement requirements. States must specify criteria "
            "consistent with IFR definitions and establish verification procedures."
        ),
    },
    "hardship": {
        "citation": "IFR — Hardship exemptions",
        "excerpt": (
            "The IFR specifies criteria for short-term and long-term hardship exemptions from community "
            "engagement requirements. States may define additional hardship categories within statutory "
            "flexibility but must document verification standards for each exemption type."
        ),
    },
    "qualifying_activities": {
        "citation": "IFR — Qualifying community engagement activities",
        "excerpt": (
            "Qualifying activities include employment, education, job training, and volunteer service "
            "meeting the minimum hour threshold. States must specify how hours are calculated and verified "
            "for self-employed individuals, students, and caregivers."
        ),
    },
    "noncompliance": {
        "citation": "IFR — Noncompliance procedures",
        "excerpt": (
            "When states determine an individual is noncompliant, they must follow specified notice "
            "periods, provide opportunity to cure, and apply sanctions consistent with the IFR before "
            "terminating eligibility."
        ),
    },
    "redetermination": {
        "citation": "IFR / Statute — Redetermination and review period",
        "excerpt": (
            "States must verify community engagement for at least one month within the eligibility "
            "review period. States may require verification for additional months within the review period "
            "but must meet statutory minimum requirements for redetermination frequency."
        ),
    },
    "general": {
        "citation": "IFR — General requirements",
        "excerpt": (
            "This interim final rule interprets and implements the community engagement requirement "
            "under section 1902(xx) of the Social Security Act, specifying requirements for affected "
            "populations, qualifying activities, exceptions, exclusions, verification, outreach, "
            "noncompliance procedures, and state reporting."
        ),
    },
    "pending": {
        "citation": "IFR — Area requiring further CMS guidance",
        "excerpt": (
            "The IFR addresses this topic at a high level but does not provide sufficient operational "
            "detail for state implementation. Additional CMS guidance, technical assistance, or rulemaking "
            "may be needed before the state can finalize its approach."
        ),
    },
}

ID_TOPIC_MAP = {
    "CER 020": "mco",
    "CER 023": "mco",
    "CER 021": "verification",
    "CER 052": "reporting",
    "CER 050": "reporting",
    "CER 051": "reporting",
    "CER 053": "reporting",
    "CER 022": "appeals",
}

SUBCATEGORY_TOPIC = {
    "MCO / provider engagement": "mco",
    "Reporting, Analytics, and Monitoring": "reporting",
    "Verification": "verification",
    "Post-eligibility engagement": "appeals",
    "Outreach": "outreach",
    "Medical frailty": "medical_frailty",
    "Short-term hardship": "hardship",
    "Long-term hardship": "hardship",
    "Qualifying activities": "qualifying_activities",
    "Noncompliance": "noncompliance",
    "Implementation timing": "implementation",
}


def read_sheet(z, sst, name_part):
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rid = {r.get("Id"): r.get("Target") for r in rels}
    for s in wb.findall(".//m:sheet", NS):
        if name_part not in s.get("name", ""):
            continue
        t = rid[s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")]
        if not t.startswith("xl/"):
            t = "xl/" + t
        rows = ET.fromstring(z.read(t)).findall(".//m:sheetData/m:row", NS)

        def vals(row):
            out = []
            for c in row.findall("m:c", NS):
                el = c.find("m:v", NS)
                if el is None:
                    continue
                out.append(sst[int(el.text)] if c.get("t") == "s" else el.text)
            return out

        hdr_idx = next(i for i, r in enumerate(rows) if "ID Number" in vals(r))
        header = vals(rows[hdr_idx])
        data = []
        for row in rows[hdr_idx + 1 :]:
            v = vals(row)
            if len(v) < 2:
                continue
            rec = dict(zip(header, v + [""] * (len(header) - len(v))))
            if rec.get("ID Number"):
                data.append(rec)
        return data
    return []


def normalize_status(raw):
    if not raw or not str(raw).strip():
        return "Not Started", ""
    text = str(raw).strip()
    lower = text.lower()
    if lower in ("complete", "in progress", "not started", "requires attention"):
        return text.title() if lower != "in progress" else "In Progress", ""
    if lower.startswith("fact base") or lower.startswith("rationale") or "rationale:" in lower:
        return "Complete", text
    if lower.startswith("fact base:") or "\nfact base:" in lower or "\nrationale:" in lower:
        return "Complete", text
    if re.match(r"^\d+\.\d+\.\d+$", text):
        return "Complete", text
    if any(name in text for name in ("Gabby", "Kathy", "Jim", "Melissa", "Mara", "Sara", "Shannon")):
        return "In Progress", text
    if text in ("Medical frailty", "Short-term hardship"):
        return "Complete", text
    if text.isdigit() and len(text) == 5:
        return "In Progress", text
    if "fact base" in lower or "rationale" in lower:
        return "Complete", text
    return text[:80], text if len(text) > 80 else ""


def infer_topic(decision):
    did = decision.get("id", "")
    if did in ID_TOPIC_MAP:
        return ID_TOPIC_MAP[did]
    sub = decision.get("subCategory", "")
    if sub in SUBCATEGORY_TOPIC:
        return SUBCATEGORY_TOPIC[sub]
    desc = (decision.get("description", "") + decision.get("category", "")).lower()
    if "mco" in desc or "navigator" in desc:
        return "mco"
    if "report" in desc or "cms reporting" in desc:
        return "reporting"
    if "verif" in desc or "lookback" in desc or "look back" in desc:
        return "verification"
    if "appeal" in desc:
        return "appeals"
    if "outreach" in desc or "notice" in desc:
        return "outreach"
    if "frailty" in desc or "frail" in desc:
        return "medical_frailty"
    if "hardship" in desc or "exemption" in desc:
        return "hardship"
    if "80 hour" in desc or "qualifying activ" in desc or "employment" in desc:
        return "qualifying_activities"
    if "noncompliance" in desc or "sanction" in desc or "disenroll" in desc:
        return "noncompliance"
    if "renewal" in desc or "redetermination" in desc or "6-month" in desc:
        return "redetermination"
    if "january" in desc or "2027" in desc or "implement" in desc:
        return "implementation"
    return "general"


def compute_alignment(decision):
    did = decision["id"]
    status = decision["decisionStatus"]
    source = decision.get("source", "eligibility")
    text = (
        decision.get("decisionDetails", "")
        + decision.get("rationale", "")
        + decision.get("description", "")
    ).lower()

    if source == "pending_guidance":
        return "pending_guidance", (
            "Decision is explicitly on hold pending additional CMS guidance on this topic. "
            "The IFR does not yet provide sufficient operational detail for final state action."
        )

    if status in ("Not Started", "In Progress") or not status:
        return "needs_clarification", (
            "Client decision is not yet finalized. Alignment cannot be confirmed until "
            "the state completes its decision and compares against IFR requirements."
        )

    inconsistent_patterns = [
        (
            r"self.?attest.*before|before.*self.?attest",
            "IFR requires use of available data sources and documentation before self-attestation.",
        ),
        (
            r"delegate.*mco.*verif|mco.*verify.*compliance|require.*mco.*compliance",
            "IFR prohibits requiring MCOs to verify community engagement compliance.",
        ),
        (
            r"after january 1, 2027|after 2027|delay.*2027",
            "IFR requires implementation no later than January 1, 2027 absent approved exemption.",
        ),
    ]
    for pattern, reason in inconsistent_patterns:
        if re.search(pattern, text):
            return "inconsistent", reason

    consistent_patterns = [
        r"education only|understand.*requirement|cannot ask mco|not verify compliance",
        r"data source|electronic data|ex parte|documentation.*self.?declar",
        r"report.*cms|mandatory.*report|reporting field",
        r"appeal right|fair hearing",
        r"one month|1-month|1 month.*lookback|statutory minimum",
        r"january 1, 2027|1/1/27|2027.*implement",
    ]
    if status == "Complete":
        for pattern in consistent_patterns:
            if re.search(pattern, text):
                return "consistent", (
                    "Client decision appears aligned with IFR requirements based on documented "
                    "rationale and approach described in the tracker."
                )

    if "community engagement" in decision.get("provision", "").lower() and status == "Complete":
        return "consistent", (
            "Completed community engagement decision; review recommended against specific IFR "
            "provisions but no obvious conflict identified from tracker content."
        )

    if status == "Complete":
        return "needs_clarification", (
            "Decision marked complete but requires manual review against IFR to confirm alignment. "
            "No automated conflict detected from available tracker fields."
        )

    return "needs_clarification", (
        "Insufficient information to determine alignment. Review client decision details against IFR."
    )


def parse_decisions():
    with zipfile.ZipFile(EXCEL_PATH) as z:
        sst = []
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(".//m:si", NS):
            sst.append("".join([(t.text or "") for t in si.findall(".//m:t", NS)]))
        elig_rows = read_sheet(z, sst, "Elig")
        pending_rows = read_sheet(z, sst, "Pending")

    decisions = []
    for row in elig_rows:
        status, extra = normalize_status(row.get("Current status", ""))
        rationale = row.get("Rationale/fact base", "") or extra
        decisions.append(
            {
                "id": row.get("ID Number", "").strip(),
                "provision": row.get("Provision", "").strip(),
                "category": row.get("Category", "").strip(),
                "subCategory": row.get("Sub-category", "").strip(),
                "description": row.get("Decision description", "").strip(),
                "additionalContext": row.get("Additional context", "").strip(),
                "decisionStatus": status,
                "decisionOwner": row.get("Decision Owner", "").strip(),
                "decisionDate": row.get("Decision date", "").strip(),
                "decisionDetails": row.get("Decision details ", "").strip()
                or row.get("Decision details", "").strip(),
                "rationale": rationale.strip(),
                "hlvSubcomponent": row.get("HLV Subcomponent", "").strip(),
                "source": "eligibility",
                "askedCms": "",
            }
        )

    for row in pending_rows:
        status, extra = normalize_status(row.get("Current status", ""))
        decisions.append(
            {
                "id": row.get("ID Number", "").strip(),
                "provision": "Pending CMS guidance",
                "category": row.get("Category", "").strip(),
                "subCategory": row.get("Sub-category", "").strip(),
                "description": row.get("Decision description", "").strip(),
                "additionalContext": "",
                "decisionStatus": status or "On hold pending CMS guidance",
                "decisionOwner": "",
                "decisionDate": row.get("Decision date", "").strip(),
                "decisionDetails": row.get("Decision details ", "").strip()
                or row.get("Decision details", "").strip(),
                "rationale": extra,
                "hlvSubcomponent": row.get("HLV Subcomponent", "").strip(),
                "source": "pending_guidance",
                "askedCms": row.get("Has the State directly asked this question to CMS?", "").strip(),
            }
        )

    return decisions


def build_comparisons(decisions):
    comparisons = []
    for d in decisions:
        topic = "pending" if d["source"] == "pending_guidance" else infer_topic(d)
        guidance = CMS_GUIDANCE_BY_TOPIC.get(topic, CMS_GUIDANCE_BY_TOPIC["general"])
        alignment, reason = compute_alignment(d)
        comparisons.append(
            {
                "id": d["id"],
                "alignment": alignment,
                "cmsCitation": guidance["citation"],
                "cmsExcerpt": guidance["excerpt"],
                "rationale": reason,
                "topic": topic,
                "ifrUrl": IFR_URL,
                "ifrTitle": IFR_TITLE,
            }
        )
    return comparisons


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    decisions = parse_decisions()
    comparisons = build_comparisons(decisions)

    meta = {
        "client": "NYS Medicaid",
        "trackerDate": "2026-05-01",
        "ifrTitle": IFR_TITLE,
        "ifrUrl": IFR_URL,
        "totalDecisions": len(decisions),
        "alignmentCounts": dict(Counter(c["alignment"] for c in comparisons)),
    }

    (DATA_DIR / "decisions.json").write_text(
        json.dumps({"meta": meta, "decisions": decisions}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (DATA_DIR / "comparisons.json").write_text(
        json.dumps({"comparisons": comparisons}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (DATA_DIR / "cms-guidance.json").write_text(
        json.dumps(CMS_GUIDANCE_BY_TOPIC, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    bundle = {
        "decisions": {"meta": meta, "decisions": decisions},
        "comparisons": {"comparisons": comparisons},
    }
    (DATA_DIR / "bundle.js").write_text(
        "window.DASHBOARD_DATA = " + json.dumps(bundle, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )

    print(f"Wrote {len(decisions)} decisions to {DATA_DIR / 'decisions.json'}")
    print("Alignment counts:", meta["alignmentCounts"])


if __name__ == "__main__":
    main()
