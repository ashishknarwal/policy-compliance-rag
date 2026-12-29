---
document_id: POL-IT-021
title: Security Incident Response Policy
version: 1.4
status: Active
effective_date: 2026-05-01
supersedes: POL-IT-021 v1.3 (2024 Edition)
owner: Information Security — Security Operations Center
approver: Chief Information Security Officer
approval_date: 2026-04-14
next_review: 2027-05-01
classification: Internal
applies_to: All employees, officers, contractors, and third parties of Alderton Global Services, Inc.
---

# POL-IT-021 — Security Incident Response Policy

> **Summary.** This policy explains how Alderton prepares for, detects, responds to, and recovers from security incidents. Every workforce member must report a suspected incident to the Security Operations Center within 1 hour. The Security Operations Center classifies incidents into four severity levels, each with defined response times and escalation paths, following the NIST SP 800-61 incident response lifecycle.

## Document Control

| Field | Detail |
|---|---|
| Document ID | POL-IT-021 |
| Version | 1.4 |
| Status | Active — supersedes v1.3 (2024 Edition) |
| Effective date | May 1, 2026 |
| Policy owner | Chief Information Security Officer (CISO) |
| Approved by | CISO on April 14, 2026; endorsed by the Executive Committee |
| Next scheduled review | May 2027 |
| Report an incident | `soc@alderton.example`, hotline +1-512-555-0199 (24/7), or ServicePoint "Report Security Incident" |

## 1. Purpose

Alderton Global Services, Inc. ("Alderton" or "the Company") requires a consistent, rapid response to security incidents to limit harm, meet legal notification duties, and restore trust. This policy defines severity levels, roles, the response lifecycle, scenario-specific actions, and communication rules.

## 2. Scope

This policy applies to any actual or suspected security event involving Alderton information, systems, devices, people, or third parties, including:

- Data breaches, accidental disclosure, or loss of Confidential or Restricted data;
- Ransomware, malware, or unauthorized access to systems or accounts;
- Lost or stolen devices, badges, or credentials;
- Phishing, business email compromise, and payment fraud;
- Insider misuse, sabotage, or theft of information;
- Denial-of-service attacks and disruption of critical services;
- Security incidents at a vendor or third party that affect Alderton data.

## 3. Severity Levels

| Severity | Definition and examples | Acknowledgment | Escalation |
|---|---|---|---|
| SEV-1 — Critical | Confirmed or likely exposure of Restricted data; ransomware in production; compromise of an administrator or identity-provider account; breach affecting more than 5,000 individuals | 15 minutes, 24/7 | Incident Commander assigned in 30 minutes; CISO and Legal in 30 minutes; Executive Crisis Team convened within 1 hour |
| SEV-2 — High | Malware on a device with access to Confidential data; credentials entered on a phishing site; lost unencrypted device; vendor incident affecting Alderton data | 30 minutes, 24/7 | Incident Commander within 1 hour; CISO within 1 hour; executive briefing within 4 hours |
| SEV-3 — Medium | Lost encrypted device with no sign of compromise; malware contained to one device; confirmed DLP alert; policy violation with limited impact | 4 business hours | Incident Commander within 1 business day |
| SEV-4 — Low | Reported phishing with no interaction; lost badge; minor policy violation | 1 business day | Handled by the Service Desk; trended weekly |

The Security Operations Center (SOC) may raise or lower the severity as facts emerge. When in doubt, treat the incident at the higher severity.

## 4. Roles and Responsibilities

| Role | Responsibilities |
|---|---|
| Any workforce member | Reports suspected incidents within 1 hour; follows instructions; preserves evidence |
| Security Operations Center (SOC) | Receives reports, triages, classifies severity, contains threats, coordinates response 24/7 |
| Incident Commander | Leads the response for SEV-1 and SEV-2 incidents, assigns tasks, keeps the timeline, decides on escalation |
| CISO | Owns the response, authorizes containment actions such as isolating networks, briefs the Executive Crisis Team |
| IT Operations and Service Desk | Executes technical containment, recovery, and user communication |
| Legal and Data Protection Officer | Determines notification obligations, manages regulators, law enforcement, and outside counsel |
| Corporate Communications | Owns all external communication, including customer and media statements |
| People Operations | Involved in insider incidents; supports affected employees |
| Executive Crisis Team (CEO, CFO, CISO, General Counsel, CPO) | Makes business-continuity, ransom, disclosure, and customer decisions |

## 5. Reporting a Suspected Incident

1. **Report within 1 hour** of discovery through any of these channels: the ServicePoint "Report Security Incident" form, `soc@alderton.example`, the 24/7 hotline +1-512-555-0199, or the "Report Phishing" button for suspicious emails.
2. Include what happened, when, which systems or data are involved, and how to reach you. Do not worry about whether the event is "serious enough" — let the SOC decide.
3. **Do not** delete files or emails, wipe or restart a device, run your own antivirus scans, contact the attacker, or discuss the incident outside the response team.
4. If you made a mistake, such as clicking a link or sending data to the wrong recipient, report it anyway. Alderton does not retaliate against good-faith reports.

Managers who receive a report must forward it to the SOC immediately; they do not investigate it themselves.

## 6. Response Lifecycle

| Phase | Key activities | Lead |
|---|---|---|
| 1. Detection and reporting | Receive the report, open an incident ticket, assign an initial severity | SOC |
| 2. Triage | Confirm the facts, scope affected systems and data, assign the Incident Commander | SOC / Incident Commander |
| 3. Containment | Isolate devices, disable accounts, revoke sessions and tokens, block indicators, preserve evidence | SOC with IT Operations |
| 4. Eradication | Remove malware, close the attack path, reset credentials, patch vulnerabilities | IT Operations |
| 5. Recovery | Restore systems from clean backups, verify integrity, increase monitoring | IT Operations |
| 6. Notification | Inform regulators, individuals, customers, and partners as required by law and contract | Legal and Data Protection Officer |
| 7. Post-incident review | Document root cause, timeline, impact, and corrective actions with owners and due dates | Incident Commander |

Post-incident reviews are completed within 10 business days for SEV-1 and SEV-2 incidents and within 20 business days for SEV-3 incidents. Corrective actions are tracked in ServicePoint and reviewed by the CISO until closed.

## 7. Scenario-Specific Actions

| Scenario | Immediate action by the reporter | SOC and IT response |
|---|---|---|
| Lost or stolen laptop or phone | Report within 1 hour; file a police report for theft | Remote lock and wipe through MDM; a lost, encrypted device with no sign of compromise is treated as SEV-3 and is not a breach |
| Clicked a phishing link or entered credentials | Report immediately; change the password if you entered one | Revoke sessions and tokens, reset credentials, review mailbox rules and sign-in logs |
| Ransomware message or rapidly encrypting files | Disconnect the device from the network (unplug the cable or turn off Wi-Fi); do not power it off; call the hotline | Isolate the network segment, assess backup integrity, treat as SEV-1 if production is affected |
| Business email compromise or payment fraud | Report within 1 hour; do not reply to the fraudulent message | Freeze payments, request a bank recall, treat as SEV-2 or SEV-1 depending on the amount and data exposed |
| Misdirected email with Confidential or Restricted data | Report within 1 hour with the recipient details | Attempt recall, request deletion from the recipient, assess breach obligations |
| Vendor security incident | Notify the Vendor Management Office and the SOC | Invoke the vendor's notification duty under POL-OPS-009, assess data affected, coordinate with the vendor's response |

## 8. Communication

| Audience | Owner | Timing |
|---|---|---|
| Incident response team | Incident Commander | Continuous |
| Executive Crisis Team | CISO | SEV-1 within 1 hour; SEV-2 within 4 hours |
| All employees | Corporate Communications, with CISO approval | As needed for protection or business continuity |
| Affected individuals | Legal and Data Protection Officer | As required by law |
| Regulators | Legal and Data Protection Officer | Per Section 9 |
| Customers and partners | Account leadership with Legal | Per contract and law |
| Law enforcement and media | Legal and Corporate Communications only | As decided by the Executive Crisis Team |

Only Corporate Communications and Legal may speak publicly about an incident. Employees must not post about an incident on social media or discuss it with customers.

## 9. Notification Obligations

| Framework | Trigger | Deadline | Owner |
|---|---|---|---|
| GDPR (Ireland and EU data subjects) | Personal data breach likely to result in a risk to individuals | Notify the Data Protection Commission within 72 hours of becoming aware; notify individuals without undue delay if the risk is high | Data Protection Officer |
| US state breach laws (for example Texas and California) | Unauthorized acquisition of personal information | Without unreasonable delay; Texas requires notice no later than 60 days after discovery; attorney-general notice where required | Legal |
| Singapore PDPA | Breach likely to result in significant harm, or affecting 500 or more individuals | Notify the PDPC within 3 calendar days of assessing the breach; notify affected individuals as soon as practicable | Legal (APAC) |
| PCI DSS | Compromise of cardholder data | Notify the card brands and the acquiring bank within the time stated in the contract | CFO |

Legal determines the final notification decision and documents the rationale when notification is not made.

## 10. Evidence and Forensics

- Evidence is collected only by the SOC, IT Operations, or an approved external forensics firm, with a documented chain of custody.
- Security logs are retained online for 400 days and archived for 7 years to support investigations and audits.
- Devices involved in a SEV-1 or SEV-2 incident are not reimaged until the Incident Commander releases them.

## 11. Preparedness and Testing

| Activity | Frequency | Owner |
|---|---|---|
| Incident response tabletop exercise | Twice a year (one executive-level) | CISO |
| External penetration test | Annually | CISO |
| Phishing simulation | Monthly | Security Awareness |
| Backup restoration test | Quarterly | IT Operations |
| Review of this policy and contact lists | Annually | CISO |

Alderton maintains a retainer with an external forensic firm and cyber-insurance coverage managed by the CFO.

## 12. Related Documents

| Document | Relationship |
|---|---|
| POL-IT-017 | Information Security Policy — the rules that incidents are measured against |
| SOP-IT-006 | Access Provisioning and Deprovisioning Procedure — account revocation and break-glass access |
| POL-OPS-009 | Vendor Onboarding and Third-Party Risk Policy — vendor notification duties |
| POL-HR-023 | Flexible and Remote Work Policy — reporting lost devices while working remotely |
| POL-OPS-014 | Procurement and Purchasing Authority Policy — payment-fraud reporting |

## 13. Revision History

| Version | Date | Change | Approved by |
|---|---|---|---|
| 1.0 | May 1, 2021 | Initial policy | CISO |
| 1.2 | May 1, 2024 | Added severity matrix and notification table | CISO |
| 1.4 | May 1, 2026 | Shortened the reporting window to 1 hour; added business email compromise and vendor incident scenarios | CISO |
