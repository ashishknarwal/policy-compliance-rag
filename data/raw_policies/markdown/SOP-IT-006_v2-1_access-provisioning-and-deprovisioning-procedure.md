---
document_id: SOP-IT-006
title: Access Provisioning and Deprovisioning Procedure
version: 2.1
status: Active
effective_date: 2026-02-16
supersedes: SOP-IT-006 v2.0 (2024 Edition)
owner: IT Operations — Identity and Access Management
approver: Chief Information Security Officer
approval_date: 2026-02-03
next_review: 2027-02-01
classification: Internal
applies_to: IT Operations, People Operations, people managers, and system owners at Alderton Global Services, Inc.
---

# SOP-IT-006 — Access Provisioning and Deprovisioning Procedure

> **Summary.** This procedure defines how Alderton grants, changes, reviews, and removes access to its systems. It covers new hires, role changes, departures, contractors and vendors, and emergency "break-glass" access, with a service-level target for each. The headline rule: involuntary leavers are locked out within 15 minutes of the termination notice.

## Document Control

| Field | Detail |
|---|---|
| Document ID | SOP-IT-006 |
| Version | 2.1 |
| Status | Active — supersedes v2.0 (2024 Edition) |
| Effective date | February 16, 2026 |
| Process owner | Director, IT Operations (Identity and Access Management) |
| Approved by | Chief Information Security Officer on February 3, 2026 |
| Systems of record | PeopleHub (hire, move, and termination events), ServicePoint (requests and tickets), VendorVault (vendor engagements) |

## 1. Purpose and Scope

This SOP implements Section 4 of POL-IT-017 (Information Security Policy). It applies to every Alderton system reachable through the corporate identity provider (IdP), including email and collaboration tools, PeopleHub, ExpenseHub, the ERP, Customer Relationship Management (CRM), source control, cloud environments, ServicePoint, and VendorVault. Application-specific steps for Restricted systems are maintained by the system owner and referenced from this SOP.

## 2. Access Bundles

Access is granted in role-based bundles defined in the IdP. Managers request bundles; they do not request individual applications unless no bundle fits.

| Bundle | Includes | Approval required |
|---|---|---|
| Baseline — all workforce | Email and collaboration suite, PeopleHub, ExpenseHub, ServicePoint, VPN, password manager | Automatic (no approval) |
| Finance | Baseline + ERP (finance role), ExpenseHub approver, VendorVault read | Finance Director |
| Sales | Baseline + CRM (full), sales analytics | Sales VP |
| Engineering | Baseline + source control, cloud development environment, CI/CD | Engineering Director |
| IT Operations | Baseline + MDM administration, ServicePoint admin, network tools | Director, IT Operations |
| Executive | Baseline + ERP (read-only), executive dashboards | CEO or CFO |
| Restricted | Production data, credential vault, HR records with national ID numbers | Data owner **and** CISO |

Elevated administrative access (production, security tooling, identity administration) is time-bound and expires after 90 days unless renewed with CISO approval.

## 3. Trigger Events and Service-Level Targets

| Trigger | Access action | Target |
|---|---|---|
| New hire | Create account and assign bundles | Account ready by 09:00 local time on the start date, provided the request is submitted 5 business days before |
| Role change (mover) | Add new bundle, remove old bundle | Add on the effective date; remove old access within 1 business day |
| Involuntary termination | Disable all access | Within **15 minutes** of the People Operations termination notice |
| Voluntary resignation | Disable all access | At 17:00 local time on the last working day |
| Contractor or vendor engagement | Create named, expiring account | Before start date; automatic expiry at contract end (maximum 12 months) |
| Lost or stolen device | Revoke device certificates and sessions | Within 15 minutes of report (POL-IT-021) |

## 4. Procedure A — New Hire

| Step | Action | Responsible | Timing |
|---|---|---|---|
| 1 | Complete the "New Hire" workflow in PeopleHub, selecting the access bundle and start date. Restricted bundles require a separate ServicePoint request. | Hiring manager | At least 5 business days before start date |
| 2 | Approve bundle requests (director or data owner as per Section 2). | Approver | Within 2 business days |
| 3 | Provision the account, assign bundles, and create the MFA enrollment record. | IT Operations (automated from PeopleHub) | By 09:00 local time, 1 business day before start date |
| 4 | Hand over equipment and the temporary password (delivered to the manager, never by email) and help the employee enroll in MFA. | Manager / IT Service Desk | Start date, before first login |
| 5 | Confirm in ServicePoint that the account is active and MFA is enrolled. | IT Operations | End of the start date |

Accounts for new hires are created in a disabled state and activated on the start date.

## 5. Procedure B — Role Change (Mover)

1. The manager submits the new bundle request in ServicePoint **before** the effective date.
2. IT Operations adds the new bundle on the effective date.
3. IT Operations removes the old bundle within 1 business day and lists any retained access in the ticket.
4. For moves into or out of a Restricted bundle, the Identity and Access Management team confirms the data owner's approval before the change.

Movers who retain access from their previous role for more than 1 business day are flagged in the daily mover report and reported to their VP.

## 6. Procedure C — Departure (Leaver)

| Step | Action | Responsible | Involuntary termination | Voluntary resignation |
|---|---|---|---|---|
| 1 | Record the termination in PeopleHub with the last working time. | People Operations | Immediately after the decision | At least 5 business days before the last day |
| 2 | Disable the IdP account, revoke sessions and tokens, revoke MFA devices, and block device certificates. | IT Operations (automated) | Within 15 minutes | 17:00 local on the last working day |
| 3 | Set the out-of-office message with the manager's contact details and transfer ownership of mailboxes and files to the manager. | IT Operations | Within 1 business day | Within 1 business day |
| 4 | Remove the user from teams, groups, mailing lists, and external vendor portals. | IT Operations | Within 1 business day | Within 1 business day |
| 5 | Recover laptop, phone, badge, and security keys. | Manager / IT Asset Management | Same day | Within 5 business days after the last day |
| 6 | Retain the mailbox for 90 days, then delete it, unless Legal places a hold. | IT Operations | 90 days | 90 days |
| 7 | Verify completion and close the ticket; the Identity and Access Management team reviews the daily leaver report. | IT Operations | Daily | Daily |

The manager must not inform an employee of an involuntary termination before People Operations has recorded it, because the 15-minute lockout starts from that record.

## 7. Procedure D — Contractors and Vendors

- Accounts are created only after the engagement is approved in VendorVault under POL-OPS-009 and SOP-OPS-002. Each account has a named Alderton sponsor (the Business Owner).
- Accounts use the `contractor@alderton.example` domain and expire automatically on the contract end date, at most 12 months after creation. Renewal requires a new VendorVault approval.
- Contractors use single sign-on with MFA and may not share accounts. Access to Restricted data requires CISO approval.
- Sponsors confirm quarterly that each contractor still needs access and must notify IT Operations through ServicePoint within 1 business day if an engagement ends early.

## 8. Procedure E — Break-Glass Access

Two break-glass accounts exist for the IdP. Their credentials are sealed in the credential vault, and any use automatically opens a SEV-1 incident under POL-IT-021.

1. Obtain approval from the CISO and the CIO (verbal approval is acceptable only during a declared emergency).
2. Check out the credentials from the vault, which records the user and time.
3. Perform only the necessary action and document it in the incident ticket.
4. The Security Operations Center reviews the use within 24 hours and rotates the credentials.

## 9. Access Reviews

| Systems | Frequency | Reviewer | Evidence |
|---|---|---|---|
| Restricted | Quarterly | Data owner and CISO | Signed review record in ServicePoint |
| Confidential | Every 6 months | Data owner | Review record in ServicePoint |
| Internal | Annually | System owner | Review record in ServicePoint |
| Elevated administrative access | Monthly | Director, IT Operations | Export of active accounts |

Reviewers must remove access that is no longer required within 5 business days of the review. Evidence is retained for 7 years.

## 10. Monitoring Metrics

| Metric | Target |
|---|---|
| Involuntary leavers disabled within 15 minutes | 100% |
| Movers with previous-role access removed within 1 business day | At least 98% |
| Access reviews completed on schedule | 100% |
| Accounts without a named owner (orphaned accounts) | 0 |
| Break-glass uses reviewed within 24 hours | 100% |

The Identity and Access Management team reports these metrics monthly to the CISO.

## 11. Handling Problems

| Problem | Action | Responsible |
|---|---|---|
| New hire account not ready on day one | Manager calls the IT Service Desk (P1 ticket); ServiceDesk provisions within 2 business hours | IT Service Desk |
| Departed user still appears in a group after 1 business day | Open a P2 ticket; the Identity and Access Management team removes access the same day | IT Operations |
| Manager is unavailable to approve a Restricted request | The data owner may approve; the CISO approves if the data owner is also unavailable | Data owner / CISO |
| Contractor's contract extended | Sponsor updates the end date in VendorVault before expiry; IT extends the account | Sponsor |

## 12. Related Documents

| Document | Relationship |
|---|---|
| POL-IT-017 | Information Security Policy — access rules this procedure implements |
| POL-IT-021 | Security Incident Response Policy — break-glass use and lost-device response |
| POL-OPS-009 / SOP-OPS-002 | Vendor onboarding — prerequisite for contractor accounts |
| POL-HR-023 | Flexible and Remote Work Policy — equipment for remote employees |

## 13. Revision History

| Version | Date | Change | Approved by |
|---|---|---|---|
| 1.0 | June 1, 2021 | Initial procedure | CISO |
| 2.0 | February 1, 2024 | Added break-glass procedure and metrics | CISO |
| 2.1 | February 16, 2026 | Reduced involuntary lockout target to 15 minutes; added role-change and vendor account rules | CISO |
