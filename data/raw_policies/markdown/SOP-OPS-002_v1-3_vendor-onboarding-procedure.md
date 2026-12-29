---
document_id: SOP-OPS-002
title: Vendor Onboarding Procedure
version: 1.3
status: Active
effective_date: 2026-02-01
supersedes: SOP-OPS-002 v1.2 (2024 Edition)
owner: Procurement — Vendor Management Office
approver: Vice President, Procurement
approval_date: 2026-01-13
next_review: 2027-02-01
classification: Internal
applies_to: Business Owners, Vendor Managers, Procurement, Information Security, Legal, Accounts Payable, and IT Operations at Alderton Global Services, Inc.
---

# SOP-OPS-002 — Vendor Onboarding Procedure

> **Summary.** This procedure explains how to take a new vendor from intake to an approved, contracted, and paid status in VendorVault. It implements POL-OPS-009 and includes the risk-tier scoring rubric, the step-by-step workflow with owners and service levels, and the onboarding checklist. Standard elapsed time is 3 business days for Tier 3 vendors, 10 business days for Tier 2, and 20 business days for Tier 1 — measured from the moment the vendor's documents are complete.

## Document Control

| Field | Detail |
|---|---|
| Document ID | SOP-OPS-002 |
| Version | 1.3 |
| Status | Active — supersedes v1.2 (2024 Edition) |
| Effective date | February 1, 2026 |
| Process owner | Senior Manager, Procurement (Vendor Management Office) |
| Approved by | Vice President, Procurement on January 13, 2026 |
| System of record | VendorVault (intake, tiering, approvals, reviews); ServicePoint (access requests) |

## 1. Purpose and Scope

This SOP is for anyone at Alderton who needs to engage a new vendor or re-engage an inactive one. It does not cover purchases from vendors already approved in VendorVault (use POL-OPS-014) or employee expense reimbursements (POL-FIN-042).

## 2. Prerequisites

Before starting, the Business Owner must have:

- A confirmed budget and the budget approval required by POL-OPS-014 for the expected annual commitment;
- The vendor's legal name, country of registration, tax identification number, and the bank-account country (do not collect full bank details at intake);
- Answers to the access and data questionnaire in Step 1;
- The name of the Vendor Manager, if different from the Business Owner.

## 3. Workflow Overview

| Step | Activity | Responsible | System | Service level |
|---|---|---|---|---|
| 1 | Submit the New Vendor Request with the access and data questionnaire and conflict-of-interest declaration | Business Owner | VendorVault | — |
| 2 | Check for duplicates and preferred-supplier alternatives; reject if an approved vendor already provides the service | Procurement | VendorVault | 1 business day |
| 3 | Run sanctions and denied-party screening; escalate any hit to Legal | Procurement | Screening tool linked to VendorVault | 1 business day |
| 4 | Assign the risk tier (automatic from the questionnaire; Information Security may raise it) | Procurement | VendorVault | 1 business day |
| 5 | Collect and review due-diligence evidence per tier | Vendor Manager (collection); Procurement and Information Security (review) | VendorVault | Tier 3: 0 days; Tier 2: 5 business days; Tier 1: 10 business days |
| 6 | Obtain tier approvals | Approvers per Section 5 | VendorVault | 2 business days |
| 7 | Negotiate and execute the contract, DPA, and security addendum | Legal / Procurement | Contract management system | Tier 3: 1 business day (order-only); Tier 2: 5 business days; Tier 1: 10 business days |
| 8 | Verify tax details, set up the vendor master, and verify bank details by call-back | Accounts Payable | ERP | 2 business days |
| 9 | Provision named vendor access with MFA and an expiry date | IT Operations | ServicePoint | 2 business days after contract execution |
| 10 | Hold the kickoff and share the vendor code of conduct, security contacts, and invoicing instructions | Vendor Manager | Email | Before first delivery |
| 11 | Set status to Approved and schedule the next review | Procurement | VendorVault | Same day as Step 10 |

The service-level clock pauses while waiting for the vendor to supply documents.

## 4. Risk-Tier Scoring Rubric

The intake questionnaire produces a score. Information Security may raise a tier but may not lower one without the VP of Procurement's written agreement.

| Factor | Points | Options |
|---|---|---|
| Data sensitivity | 0 / 3 / 6 / 10 | None 0; Internal 3; Confidential 6; Restricted 10 |
| System access | 0 / 5 / 10 | None 0; non-production 5; production 10 |
| Annual spend (USD) | 1 / 3 / 5 | Under 100,000 = 1; 100,000 – 499,999 = 3; 500,000 or more = 5 |
| Personal data of identifiable individuals | 0 / 2 / 5 | None 0; fewer than 10,000 individuals 2; 10,000 or more 5 |
| Operational criticality | 0 / 4 / 10 | Readily replaceable 0; important 4; a failure halts critical operations 10 |

| Total score | Tier |
|---|---|
| 25 or more | Tier 1 — Critical |
| 7 to 24 | Tier 2 — Moderate |
| 6 or less | Tier 3 — Low |

**Automatic Tier 1 regardless of score:** any vendor that handles payment card data, hosts Restricted data, provides payroll or cloud infrastructure, or acts as a sub-processor for Restricted data.

Worked examples: an ERP provider scores 40 (Tier 1); a travel agency with access to traveler passport data scores 15 (Tier 2); a recruiting agency handling candidate data scores 9 (Tier 2); an office-supplies vendor scores 1 (Tier 3).

## 5. Approval Matrix

| Tier | Approvers | Additional budget approval |
|---|---|---|
| Tier 3 | Vendor Manager's manager and a Procurement analyst | Per POL-OPS-014 spend thresholds |
| Tier 2 | Procurement Manager and an Information Security Third-Party Risk analyst | Per POL-OPS-014 spend thresholds |
| Tier 1 | VP Procurement, CISO, and General Counsel | CFO approval for commitments of USD 100,000 or more |

## 6. Detailed Steps

### Step 1 — Intake

1. In VendorVault, select "New Vendor Request" and complete every field: legal name, registration number, country, tax ID, service category, expected annual spend, contract term, and the access and data questionnaire.
2. Name the Vendor Manager and complete the conflict-of-interest declaration, disclosing any family or financial relationship with the vendor.
3. Attach any quote, proposal, or scope of work already received.

### Step 2 — Duplicate and Preferred-Supplier Check

Procurement returns the request if the vendor already exists in VendorVault (use the existing record) or if a preferred supplier with contracted pricing offers an equivalent service.

### Step 3 — Screening

Procurement runs the legal name and the vendor's directors against sanctions, denied-party, and politically-exposed-person lists. A potential hit is reviewed by Legal within 2 business days; a confirmed match results in rejection and is recorded in VendorVault.

### Step 4 — Tiering

VendorVault calculates the score from the questionnaire and assigns the tier using Section 4. The Business Owner is notified of the tier and the evidence required.

### Step 5 — Due Diligence

The Vendor Manager requests the evidence listed in POL-OPS-009, Section 5, from the vendor and uploads it to VendorVault. Procurement and Information Security review it against the following acceptance criteria:

| Evidence | Accepted when | If not met |
|---|---|---|
| SOC 2 Type II report | Covers the relevant services, issued within the last 12 months, with no unresolved exceptions in security or availability | Vendor submits a remediation plan with due dates; CISO approves any compensating control |
| ISO/IEC 27001 certificate | Current, issued by an accredited body, scope covers the services | Treated as no independent assurance |
| Security questionnaire | No answer below the minimum control set; encryption and MFA mandatory | Vendor remediation within 90 days or rejection |
| Financial statements | No going-concern qualification; positive or explainable trend | CFO review for Tier 1 vendors |
| Cyber insurance (Tier 1) | Certificate showing at least USD 5 million coverage | Coverage required before contract execution |

### Step 6 — Approval

Approvals are recorded in VendorVault. An approver who declines must state the reason; the Business Owner may revise the request or choose another vendor.

### Step 7 — Contracting

Legal or Procurement generates the contract from an approved template. Only a signatory with authority under POL-OPS-014 may sign. The executed contract is attached to the vendor record, and the contract end date is entered because it drives the automatic expiry of vendor accounts.

### Step 8 — Payment Setup

1. Accounts Payable collects the tax form (W-9 or W-8BEN-E) directly from the vendor through the secure portal.
2. AP verifies the tax ID against IRS records and creates the vendor master record.
3. Bank details are entered by one AP specialist and verified by a second through a call-back to a phone number independently confirmed from the vendor's official website — never from the email that supplied the bank details.

### Step 9 — Access

If the vendor needs access to Alderton systems, the Vendor Manager opens a ServicePoint request following SOP-IT-006, Section 7, attaching the executed contract. IT Operations creates named single sign-on accounts with MFA and an expiry date matching the contract end date.

### Step 10 — Kickoff

The Vendor Manager holds a kickoff meeting covering the statement of work, invoicing instructions, the vendor code of conduct, and the requirement to report security incidents to `soc@alderton.example` within 24 hours.

### Step 11 — Activation

Procurement sets the vendor to "Approved," which unlocks purchase orders and invoices in the ERP, and schedules the next review by tier (1, 2, or 3 years).

## 7. Onboarding Checklist

| Done | Item | Owner |
|---|---|---|
| ☐ | Budget approval obtained (POL-OPS-014) | Business Owner |
| ☐ | New Vendor Request and questionnaire submitted | Business Owner |
| ☐ | Conflict-of-interest declaration completed | Business Owner |
| ☐ | Duplicate and preferred-supplier check cleared | Procurement |
| ☐ | Sanctions and denied-party screening cleared | Procurement |
| ☐ | Risk tier assigned and confirmed | Procurement |
| ☐ | Due-diligence evidence reviewed and accepted | Procurement / Information Security |
| ☐ | Tier approvals recorded | Approvers |
| ☐ | Contract, DPA, and security addendum executed | Legal |
| ☐ | Tax ID verified; bank details verified by call-back | Accounts Payable |
| ☐ | Vendor access provisioned with MFA and expiry date | IT Operations |
| ☐ | Kickoff held; code of conduct shared | Vendor Manager |
| ☐ | Status set to Approved; next review scheduled | Procurement |

## 8. Rejection, Remediation, and Conditional Approval

| Situation | Action | Owner |
|---|---|---|
| Vendor fails a mandatory control (for example, no MFA or no encryption) | Request a remediation plan; approve only with CISO-approved compensating controls; otherwise reject | Information Security |
| Vendor cannot provide SOC 2 or ISO 27001 (Tier 2) | Accept a completed questionnaire plus compensating controls approved by Information Security | Information Security |
| Confirmed sanctions hit | Reject; record in VendorVault; notify Legal | Legal |
| Urgent need before due diligence is complete | Request conditional approval (maximum 30 days) from the VP of Procurement and the CISO; screening and conflict declaration still required | Business Owner |

## 9. Records and Metrics

VendorVault is the system of record. Records are retained for 7 years after offboarding. The Vendor Management Office reports monthly: onboarding cycle time by tier, percentage of active vendors with overdue reviews (target 0), and percentage of vendors screened before first payment (target 100%).

## 10. Related Documents

| Document | Relationship |
|---|---|
| POL-OPS-009 | Vendor Onboarding and Third-Party Risk Policy — the policy this procedure implements |
| POL-OPS-014 | Procurement and Purchasing Authority Policy — budget and signature authority |
| SOP-IT-006 | Access Provisioning and Deprovisioning Procedure — vendor accounts (Section 7) |
| POL-IT-017 / POL-IT-021 | Security requirements and the vendor incident-notification duty |

## 11. Revision History

| Version | Date | Change | Approved by |
|---|---|---|---|
| 1.0 | April 1, 2021 | Initial procedure | VP Procurement |
| 1.2 | April 1, 2024 | Added call-back verification for bank details | VP Procurement |
| 1.3 | February 1, 2026 | Added three-tier scoring rubric, service levels, and conditional approval path | VP Procurement |
