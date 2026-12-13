# The three invented company profiles

Invented companies, for testing and for trying the checker (DECISIONS.md, D3 and D7). Any likeness to a real
company is not meant. Each is a JSON file of `company_profile.py`; to see one as a workbook:
`python company_profile.py --to-excel profiles\company_a.json documents\company_a.xlsx`.

Written on 2026-12-09, before any verdict was drafted for them. All three answer No to the four
declarations (blacklisted, insolvency, criminal case, land-border country). The facts below are checked by
`tests/test_profiles.py`.

## Company A: established, meets the usual thresholds
* Private Limited, incorporated on 15 April 2009; MSE category Medium (so no MSE exemption); not a startup.
* Average turnover over 2023-24 to 2025-26: 22.76 crore; net worth positive in every year.
* 7 projects (6 completed, each with a completion certificate; 1 ongoing) for Central and State Government
  clients, PSUs, an autonomous body and a private client: housekeeping, security, manpower, IT facility
  management. The largest is 3.2 crore.
* Offices in 12 states and union territories; PSARA licences for Tamil Nadu, Delhi and Kerala.

## Company B: young, relies on the MSE and startup relaxations
* Private Limited, incorporated on 1 August 2024; Micro enterprise; recognised as a startup by DPIIT on
  20 November 2024.
* Two financial years: 38 lakh in 2024-25 (from 1 August 2024) and 60 lakh in 2025-26. A GeM bid counts
  only "the completed financial years after the date of constitution" for a bidder less than 3 years old.
  That is 2025-26 alone (60 lakh) if the part year 2024-25 does not count, and an average of 49 lakh if it
  does; the clause does not say which, so against a 50 lakh threshold the checker gives Unclear unless a
  relaxation applies.
* One completed project (12 lakh) and one ongoing (18 lakh).
* Offices in Tamil Nadu and Delhi; a PSARA licence for Tamil Nadu.

## Company C: near misses
* A partnership firm, incorporated on 10 May 2021; not registered as an MSE (so no relaxation); not a startup.
* Average turnover over 2023-24 to 2025-26: 49.5 lakh, just under 50 lakh.
* Its first project started on 15 June 2021: less than 5 years before 31 March 2026, but within 2021-22, so
  it has government work in each of the 5 financial years 2021-22 to 2025-26 (a test of how GeM counts years
  of experience: "during each of the Financial year").
* A project completed on 25 March 2023, just before 1 April 2023.
* Of its 5 completed projects, 4 are worth 15 lakh or more; the fifth is worth 14.9 lakh.
* Net worth negative in 2024-25.
* Offices in Kerala and Karnataka, none in Tamil Nadu; its PSARA licence for Tamil Nadu was valid until
  31 October 2026, its ISO 9001:2015 certificate until 30 November 2026.
