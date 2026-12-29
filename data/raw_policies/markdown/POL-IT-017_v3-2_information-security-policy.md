---
document_id: POL-IT-017
title: Information Security Policy
version: 3.2
status: Active
effective_date: 2026-01-15
supersedes: POL-IT-017 v3.1 (2024 Edition)
owner: Information Security — Office of the CISO
approver: Chief Information Security Officer
approval_date: 2025-12-19
next_review: 2027-01-15
classification: Internal
applies_to: All employees, officers, contractors, and third parties with access to Alderton systems, data, or facilities
---

# POL-IT-017 — Information Security Policy

> **Summary.** This policy sets the security rules everyone at Alderton must follow to protect Company and customer information: how data is classified, who may access it, which devices and networks may be used, how data must be handled, and how to report a suspected incident within 1 hour. It is aligned with the NIST Cybersecurity Framework 2.0 and ISO/IEC 27001:2022.

## Document Control

| Field | Detail |
|---|---|
| Document ID | POL-IT-017 |
| Version | 3.2 |
| Status | Active — supersedes v3.1 (2024 Edition) |
| Effective date | January 15, 2026 |
| Policy owner | Chief Information Security Officer (CISO) |
| Approved by | CISO on December 19, 2025; endorsed by the Executive Committee |
| Next scheduled review | January 2027 |
| Report an incident | Security Operations Center, `soc@alderton.example`, hotline +1-512-555-0199 (24/7), or ServicePoint "Report Security Incident" |

## 1. Purpose

Alderton Global Services, Inc. ("Alderton" or "the Company") depends on the confidentiality, integrity, and availability of its information. This policy establishes the minimum security controls that all workforce members must apply to protect Alderton's information assets, customers, and employees.

## 2. Scope

This policy applies to all employees, officers, contractors, interns, and third parties who access Alderton systems, networks, devices, facilities, or data, regardless of location (office, home, or travel) and regardless of device ownership.

## 3. Data Classification

All Alderton information is classified into one of four tiers. If information is not labeled, treat it as Internal.

| Tier | Examples | Storage and transmission | Sharing rules |
|---|---|---|---|
| Public | Marketing materials, published job postings, press releases, public documentation | Company-approved channels only | Anyone, after approval by Corporate Communications |
| Internal | Org charts, internal wikis, general procedures, non-sensitive project plans | Company systems; encrypted in transit | All Alderton workforce members; third parties only under NDA |
| Confidential | Customer contracts, financial statements, employee records, source code, unreleased product plans | Company systems with encryption at rest and in transit; no personal devices | Need-to-know; external sharing requires an NDA and the data owner's approval |
| Restricted | National ID or Social Security numbers, passport data, health information, payment card data, production credentials, encryption keys, merger or acquisition plans | Approved systems only, encrypted at rest and in transit, access logged and reviewed quarterly | Named individuals approved by the data owner and CISO; never by email or chat |

## 4. Identity and Access

- Every user has a unique, named account. Shared accounts are prohibited.
- **Multi-factor authentication (MFA)** is mandatory for all Company accounts. Approved methods are phishing-resistant passkeys or security keys and authenticator apps. SMS codes are permitted only as a temporary backup approved by IT.
- **Passwords** must be at least 14 characters, unique to Alderton, and stored in the Company password manager. Rotation is required only after a suspected compromise, in line with NIST SP 800-63B.
- Access follows **least privilege** and is granted through SOP-IT-006. Requests for Confidential systems require the data owner's approval; Restricted systems also require CISO approval.
- Access is reviewed on the schedule in SOP-IT-006 and removed promptly when no longer needed. Users must not attempt to access data or systems they have not been authorized to use, even if technically possible.

## 5. Devices

- Work is performed only on **Company-issued, Company-managed devices** that are encrypted (BitLocker on Windows, FileVault on macOS), enrolled in mobile device management (MDM), and protected by endpoint detection and response software.
- Screens lock automatically after 5 minutes of inactivity. Users must lock their screen (Windows: `Win+L`; macOS: `Control+Command+Q`) when leaving a device unattended.
- Critical security updates must be installed within 14 days of release; IT enforces this automatically.
- Personal devices may access email and collaboration tools only through the managed-app (MAM) profile and may not store Confidential or Restricted data locally.
- A lost or stolen device must be reported to the Security Operations Center within 1 hour under POL-IT-021.

## 6. Network Security

- The Company VPN is required for all access to Alderton systems from outside a Company office, including home networks and public Wi-Fi.
- Personal routers, access points, or hotspots may not be connected to the office network. Guest Wi-Fi is segregated from the corporate network and may only be used by visitors.
- Production environments are accessible only through approved administrative access with MFA and logging. Direct production access from personal devices is prohibited.

## 7. Email, Messaging, and Social Engineering

- Report suspicious emails with the "Report Phishing" button. Do not forward them to colleagues.
- Do not open unexpected attachments or click links in unsolicited messages, even when the sender appears to be a colleague or executive. Verify requests for payments, gift cards, or bank-detail changes by phone using a number already on file.
- Never enter credentials on a page reached through an email link. Navigate to Company systems through the bookmarked single sign-on portal.
- Business email compromise and payment-fraud attempts are security incidents and must be reported under POL-IT-021 within 1 hour.

## 8. Data Handling and Privacy

- Confidential and Restricted data must be encrypted at rest and in transit using Company-approved tools.
- Personal email, personal cloud storage, and unsanctioned messaging apps may not be used to store or transmit Alderton data.
- USB storage devices are prohibited unless encrypted and approved by IT. Data loss prevention (DLP) controls monitor email and uploads of Restricted data.
- Printing of Restricted data is limited to secure printers and requires same-day collection. Printed Confidential or Restricted material must be cross-cut shredded or placed in locked disposal bins.
- Personal data is collected only for legitimate business purposes, retained per the records schedule, and handled according to the GDPR, the CCPA, and the Singapore PDPA. Data subject requests go to the Data Protection Officer at `privacy@alderton.example`.

## 9. Generative AI Tools

- Only the enterprise generative AI services listed in the IT Service Catalog may be used for Company work. Public or personal AI accounts may not be used with any Alderton data.
- Public and Internal data may be used in approved tools. Confidential data requires the data owner's approval and an enterprise tenant with no-training guarantees. **Restricted data may never be entered into a generative AI tool.**
- AI-generated content must be reviewed before use; AI-generated code must pass code review and automated testing before merging.

## 10. Physical Security

- Badges are individual and may not be shared or lent. Do not hold secured doors open for people you cannot identify; politely direct them to reception.
- Visitors must sign in, wear a visitor badge, and remain with their host.
- Maintain a clean desk: lock documents and devices away when leaving for the day.
- Remote work areas must be private enough that screens and calls cannot be observed or overheard by household members or the public (POL-HR-023, Section 7).

## 11. Third Parties

Vendors and other third parties that access Alderton data or systems must be onboarded under POL-OPS-009 and SOP-OPS-002, sign the required security addendum, and use named accounts with MFA as specified in SOP-IT-006. Third parties must report security incidents affecting Alderton data within 24 hours.

## 12. Security Awareness Training

All workforce members complete security awareness training within 30 days of hire and annually thereafter, including phishing simulations. Employees who fail three simulations in a year complete remedial training. Managers are responsible for making time for this training.

## 13. Incident Reporting

Any suspected security incident — a lost device, a clicked phishing link, a malware warning, a misdirected email containing Confidential data, or unusual system behavior — must be reported **within 1 hour** of discovery to the Security Operations Center (`soc@alderton.example`, +1-512-555-0199, or ServicePoint). Do not attempt to investigate, delete evidence, or resolve the incident yourself. Alderton does not retaliate against anyone who reports a suspected incident in good faith, including their own mistakes.

## 14. Policy Violations

Violations may result in disciplinary action up to and including termination of employment or contract, and where appropriate referral to law enforcement. Access may be suspended immediately while an incident is investigated.

## 15. Exceptions

Exceptions require a documented risk acceptance in ServicePoint approved by the CISO and the relevant business owner. Exceptions expire after 12 months unless renewed.

## 16. Roles and Responsibilities

| Role | Responsibilities |
|---|---|
| All workforce members | Follow this policy, complete training, report incidents within 1 hour |
| Managers | Model secure behavior, ensure team training, support incident response |
| CISO / Information Security | Owns this policy, sets standards, monitors threats, approves exceptions |
| IT Operations | Implements technical controls, device management, patching, and access changes per SOP-IT-006 |
| Data Protection Officer / Legal | Advises on privacy law and regulatory notifications |
| Data owners | Classify data and approve access to Confidential and Restricted data |

## 17. Related Documents

| Document | Relationship |
|---|---|
| POL-IT-021 | Security Incident Response Policy — how incidents are handled after they are reported |
| SOP-IT-006 | Access Provisioning and Deprovisioning Procedure — implements Section 4 |
| POL-HR-023 | Flexible and Remote Work Policy — remote-work security requirements |
| POL-OPS-009 / SOP-OPS-002 | Vendor onboarding and third-party risk — implements Section 11 |
| POL-FIN-042 | Travel and Expense Reimbursement Policy — device security while traveling |

## 18. Revision History

| Version | Date | Change | Approved by |
|---|---|---|---|
| 1.0 | March 1, 2020 | Initial policy | CISO |
| 2.0 | January 10, 2022 | Added data classification scheme and MFA requirement | CISO |
| 3.0 | January 15, 2024 | Added generative AI rules and phishing-resistant MFA | CISO |
| 3.2 | January 15, 2026 | Aligned with NIST CSF 2.0 and ISO 27001:2022; added Restricted-data AI prohibition | CISO |
