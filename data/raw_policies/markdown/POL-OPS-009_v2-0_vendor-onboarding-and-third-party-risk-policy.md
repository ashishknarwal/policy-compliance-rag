---
document_id: POL-OPS-009
title: Vendor Onboarding and Third-Party Risk Policy
version: 2.0
status: Active
effective_date: 2026-02-01
supersedes: POL-OPS-009 v1.2 (2024 Edition)
owner: Procurement — Vendor Management Office
approver: Vice President, Procurement; co-approved by the CISO and General Counsel
approval_date: 2026-01-13
next_review: 2027-02-01
classification: Internal
applies_to: All employees, officers, and contractors who select, hire, manage, or pay vendors on behalf of Alderton Global Services, Inc.
---

# POL-OPS-009 — Vendor Onboarding and Third-Party Risk Policy

> **Summary.** This policy requires every new vendor to be screened, risk-assessed, contracted, and approved in VendorVault before it does any work for Alderton or receives any payment. Vendors are assigned to one of three risk tiers (Critical, Moderate, or Low), which determines the due diligence, approvals, contract terms, and ongoing monitoring they require. The step-by-step process is in SOP-OPS-002.

## Document Control

| Field | Detail |
|---|---|
| Document ID | POL-OPS-009 |
| Version | 2.0 |
| Status | Active — supersedes v1.2 (2024 Edition) |
| Effective date | February 1, 2026 |
| Policy owner | Vice President, Procurement (Vendor Management Office) |
| Approved by | VP Procurement on January 13, 2026; co-approved by the CISO and General Counsel |
| Next scheduled review | February 2027 |
| System of record | VendorVault |
| Questions | Vendor Management Office at `vendors@alderton.example` |

## 1. Purpose

Alderton Global Services, Inc. ("Alderton" or "the Company") relies on third parties to deliver services and process information on its behalf. This policy ensures that third parties are trustworthy, financially sound, secure, and contractually bound before they receive Alderton data, money, or access, and that they are monitored for as long as the relationship continues.

## 2. Scope

This policy applies to every third party that provides goods or services to Alderton, accesses Alderton systems or data, processes personal data on Alderton's behalf, or represents Alderton to others, including consultants, agencies, outsourced service providers, cloud providers, and their sub-contractors ("sub-processors").

Excluded: Alderton employees and their use of POL-OPS-014 purchasing authority for catalog items from already-approved vendors; and business travel booked through TravelHub, which is governed by POL-FIN-042.

## 3. Definitions

| Term | Definition |
|---|---|
| Vendor (third party) | Any external organization or individual that supplies goods or services to Alderton. |
| Business Owner | The Alderton employee accountable for the business need, the vendor's performance, and the annual risk review. |
| Vendor Manager | The named Alderton employee who manages the day-to-day relationship (may be the Business Owner). |
| Sub-processor | A vendor's own third party that processes Alderton data or delivers part of the service. |
| Risk tier | The classification (Tier 1 – Critical, Tier 2 – Moderate, Tier 3 – Low) that sets the required controls. |
| DPA | Data Processing Agreement required under GDPR Article 28 when a vendor processes personal data. |
| VendorVault | Alderton's vendor master and third-party risk register. |
| Conditional approval | A time-limited approval for an emergency need, before full due diligence is complete. |

## 4. Risk Tiers

Every vendor is assigned a tier during intake. When in doubt, assign the higher tier. The scoring rubric is in SOP-OPS-002, Section 4.

| Tier | Criteria (any one) | Typical examples | Approval authority | Review frequency |
|---|---|---|---|---|
| Tier 1 — Critical | Access to Restricted data or production systems; processes personal data of 10,000 or more individuals; annual spend of USD 500,000 or more; a failure would halt critical operations; handles payment card data; cloud hosting or payroll | ERP and core SaaS providers, cloud infrastructure, payroll processor, managed security provider | VP Procurement, CISO, and General Counsel | Annually |
| Tier 2 — Moderate | Access to Confidential data or personal data of fewer than 10,000 individuals; non-production system access; annual spend of USD 100,000 to 499,999; business-important services | Travel management, recruiting agencies, marketing platforms, professional services firms | Procurement Manager and Information Security (Third-Party Risk) | Every 2 years |
| Tier 3 — Low | No access to Alderton data or systems beyond business contact details; annual spend under USD 100,000; readily replaceable | Office supplies, catering, office maintenance | Vendor Manager's manager and Procurement | Every 3 years |

## 5. Due Diligence by Tier

| Requirement | Tier 1 | Tier 2 | Tier 3 |
|---|---|---|---|
| Intake form with named Business Owner and Vendor Manager | Required | Required | Required |
| Sanctions and denied-party screening | Required, before any work | Required, before any work | Required, before any work |
| Conflict-of-interest declaration | Required | Required | Required |
| Information security questionnaire | Required | Required (abbreviated) | Not required |
| Independent assurance (SOC 2 Type II report or ISO/IEC 27001 certificate) | Required — SOC 2 Type II with a current bridge letter | Required — SOC 2 or ISO 27001; if unavailable, questionnaire plus compensating controls approved by Information Security | Not required |
| Financial stability check | Required | Required if annual spend is USD 250,000 or more | Not required |
| Data Processing Agreement and privacy review | Required | Required if personal data is processed | Not required |
| Business references | Two | One | Not required |
| Penetration-test summary for internet-facing services | Required | Not required | Not required |
| Cyber insurance of at least USD 5 million | Required | Recommended | Not required |
| Background checks for vendor personnel with Restricted-data access | Required | Not required | Not required |
| On-site or virtual security review | Required within 12 months of onboarding, then annually | Not required | Not required |

## 6. Contract Requirements

No vendor may begin work until a contract is fully executed by a signatory with authority under POL-OPS-014. All vendor contracts must include, as applicable to the tier:

- A statement of work or service description with deliverables and service levels;
- Confidentiality obligations that survive termination;
- For vendors processing personal data, a DPA meeting GDPR Article 28 and equivalent local requirements;
- A security addendum requiring named accounts, MFA, encryption, and a **24-hour notification** to `soc@alderton.example` of any security incident affecting Alderton data;
- For Tier 1 vendors, a right to audit, evidence of business-continuity and disaster-recovery plans, and cyber-insurance requirements;
- Return or certified deletion of Alderton data within 30 days of termination;
- Disclosure and approval of sub-processors, with obligations flowed down to them;
- Anti-bribery and modern-slavery clauses.

Auto-renewal terms and terms deviating from Legal's templates must be flagged to Legal before signature.

## 7. Zero-Tolerance Rules

The following rules apply to every vendor, at every tier, without exception:

1. No work is performed and no payment is made before the vendor is approved in VendorVault.
2. Sanctions and denied-party screening is completed before any engagement; there is no emergency exception.
3. Vendors use named accounts with single sign-on and MFA; shared accounts are prohibited.
4. No Restricted data is shared before the Tier 1 due diligence is complete and a DPA is signed.
5. Payments are made only to the vendor's verified corporate bank account; changes to bank details follow the call-back procedure in POL-OPS-014.
6. Vendor personnel may not accept or offer gifts beyond nominal value (under USD 100), and all gifts must be registered with Procurement.

## 8. Ongoing Monitoring

| Activity | Tier 1 | Tier 2 | Tier 3 |
|---|---|---|---|
| Refresh due-diligence evidence (SOC 2, insurance, financials) | Annually | Every 2 years | Every 3 years |
| Performance review against service levels | Quarterly | Annually | As needed |
| Sub-processor list review | Annually | Annually | Not applicable |
| Incident and SLA tracking | Continuous (Vendor Management Office) | Continuous (Vendor Manager) | Vendor Manager |

A vendor must be re-assessed immediately when it suffers a security incident, is acquired or merges, begins processing new categories of data, changes its sub-processors materially, or when its contract value grows by more than 25%.

## 9. Vendor Offboarding

When a vendor relationship ends or a contract expires:

- The Vendor Manager records the termination in VendorVault and notifies IT Operations and Accounts Payable the same day.
- Vendor access to Alderton systems is revoked within 1 business day under SOP-IT-006; vendor accounts also expire automatically at the contract end date.
- The vendor returns all Alderton data and certifies deletion within 30 days.
- Alderton assets, badges, and devices are returned and recorded.
- Accounts Payable processes the final invoice and deactivates the vendor for payment.
- For Tier 1 vendors, the Business Owner documents lessons learned in VendorVault.

Vendor records are retained for 7 years after offboarding.

## 10. Conditional (Emergency) Approval

When an urgent business need cannot wait for full due diligence — for example, emergency facilities repair or incident-response support — the VP of Procurement and the CISO may grant a conditional approval for up to **30 days**. Sanctions screening and the conflict-of-interest declaration are still required. A vendor under conditional approval may not access Restricted data or production systems. Full due diligence must be completed within the 30 days or the approval lapses and payment is suspended.

## 11. Roles and Responsibilities

| Role | Responsibilities |
|---|---|
| Business Owner | Defines the need, completes intake, confirms the tier with Procurement, owns the annual review, ensures the vendor meets contractual obligations |
| Vendor Manager | Manages day-to-day performance, tracks incidents and service levels, initiates offboarding |
| Procurement (Vendor Management Office) | Runs the onboarding process, performs screening and tiering, negotiates commercial terms, maintains VendorVault |
| Information Security (Third-Party Risk) | Reviews security questionnaires and assurance reports, approves compensating controls, raises tiers where warranted |
| Legal | Negotiates contracts, DPAs, and security addenda; resolves screening hits |
| Accounts Payable | Verifies tax and bank information before the first payment; applies the call-back procedure for bank changes |
| IT Operations | Provisions and revokes vendor access under SOP-IT-006 |
| Internal Audit | Tests compliance with this policy and reports findings to the Audit Committee |

## 12. Compliance

Engaging a vendor outside this policy is an unauthorized commitment under POL-OPS-014. Consequences may include suspension of payment, termination of the vendor relationship, and disciplinary action up to termination of employment.

## 13. Related Documents

| Document | Relationship |
|---|---|
| SOP-OPS-002 | Vendor Onboarding Procedure — step-by-step process and scoring rubric |
| POL-OPS-014 | Procurement and Purchasing Authority Policy — signature authority and payment rules |
| SOP-IT-006 | Access Provisioning and Deprovisioning Procedure — vendor account creation and expiry |
| POL-IT-017 / POL-IT-021 | Security requirements vendors must meet and the incident-notification duty |
| POL-FIN-042 | Travel and Expense Reimbursement Policy — business travel outside vendor onboarding |

## 14. Revision History

| Version | Date | Change | Approved by |
|---|---|---|---|
| 1.0 | April 1, 2021 | Initial policy with two risk tiers | VP Procurement |
| 1.2 | April 1, 2024 | Added sub-processor disclosure and 24-hour incident notification | VP Procurement |
| 2.0 | February 1, 2026 | Introduced three-tier model, scoring rubric, zero-tolerance rules, and 30-day conditional approval | VP Procurement, CISO, General Counsel |
