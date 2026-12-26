# Evaluation results

3 of 3 cases passed. A case passes when every rule check is 1.0 and both judge scores are at least 4/5.

| Case | Passed | coverage | no_extra_leads | score_accuracy | sections | groundedness | actionability | Seconds | Tokens |
|---|---|---|---|---|---|---|---|---|---|
| healthcare-us | yes | 1 | 1 | 1 | 1 | 5 | 5 | 11.5 | 38871 |
| energy-germany | yes | 1 | 1 | 1 | 1 | 5 | 5 | 18.5 | 32037 |
| no-match | yes | 1 | 1 | 1 | 1 | 5 | 5 | 3.3 | 5445 |

## healthcare-us

**Query:** Find potential leads in the healthcare sector in the US.

**Judge:** The report strictly adheres to the provided evidence with zero hallucinations. Every company detail, score, tier, and outreach status matches the data accurately. The next actions are highly actionable and directly aligned with the specific outreach notes provided in the evidence.

<details><summary>Report</summary>

## Summary
We have 3 actionable Hot leads in the US healthcare sector ready for immediate sales pursuit, led by Northlake Regional Hospital which requested a January demo. One lead is disqualified, and two are cold.

## Ranked leads

| Company | Score | Tier | Outreach status |
| :--- | :--- | :--- | :--- |
| Northlake Regional Hospital | 100 | Hot | meeting_requested |
| Harborview Senior Care | 90 | Hot | replied |
| Cedar Valley Clinics | 72 | Hot | replied |
| BrightPath Diagnostics | 42 | Cold | opened |
| Summit Dental Group | 15 | Cold | no_response |
| MedBridge Telehealth | 0 | Disqualified | declined |

## Lead details

- **Northlake Regional Hospital**
  - Sector: Healthcare (US)
  - Size: 4,200 employees | Revenue: $610M
  - Contact: Dana Whitfield (Director of Facilities)
  - Outreach: Email (Last contact: 2026-12-10, Status: meeting_requested)
  - Outreach Note: Asked for a demo in January

- **Cedar Valley Clinics**
  - Sector: Healthcare (US)
  - Size: 850 employees | Revenue: $95M
  - Contact: Morgan Ellis (VP Operations)
  - Outreach: Email (Last contact: 2026-12-04, Status: replied)
  - Outreach Note: Wants pricing for 12 sites

- **BrightPath Diagnostics**
  - Sector: Healthcare (US)
  - Size: 320 employees | Revenue: $48M
  - Contact: Riley Chen (Lab Manager)
  - Outreach: LinkedIn (Last contact: 2026-11-20, Status: opened)
  - Outreach Note: Viewed the message and did not answer

- **Harborview Senior Care**
  - Sector: Healthcare (US)
  - Size: 1,500 employees | Revenue: $120M
  - Contact: Jordan Pruitt (Chief Operating Officer)
  - Outreach: Phone (Last contact: 2026-12-12, Status: replied)
  - Outreach Note: Interested but the budget opens in Q2

- **Summit Dental Group**
  - Sector: Healthcare (US)
  - Size: 140 employees | Revenue: $18M
  - Contact: Alex Romero (Office Manager)
  - Outreach: Email (Last contact: 2026-11-15, Status: no_response)
  - Outreach Note: Two emails sent

- **MedBridge Telehealth**
  - Sector: Healthcare (US)
  - Size: 90 employees | Revenue: $12M
  - Contact: Sam Okafor (Director of Growth)
  - Outreach: Email (Last contact: 2026-11-28, Status: declined)
  - Outreach Note: Has no physical sites and asked us to stop contacting them

## Next actions
- **Northlake Regional Hospital:** Schedule the requested demo for January with Dana Whitfield.
- **Cedar Valley Clinics:** Send pricing information covering 12 sites to Morgan Ellis.
- **Harborview Senior Care:** Set a follow-up task to re-engage Jordan Pruitt when the budget opens in Q2.

## Sources and limits
- [McKinsey & Company Article](https://news.google.com/rss/articles/CBMivgFBVV95cUxPNUE3VTE0S0ZIU3VTUVVnbEtvMnhCQ1VjUldvWUZTQTNRU0ZjYUMyQ2ltOG9RbXpOME1QNDliRWhkTWItb1RwV1U2LXVVdHZwRFFmWDJhdFVrYmJxUFRSU2tMS0ZVRzB3U1RZLU4wV0NYM2JlS3hjVWNLdFBRX0I0aWJIdWRWc19SSjBCSFZUY1c1ZTAyckZqc2ozSjUzUWxHUlFkdlRCZzBqUzNFek1ZS3pNOXdBdVhQc2ZkQm9R?oc=5)
- [Deloitte Article](https://news.google.com/rss/articles/CBMi0gFBVV95cUxPUEFOcV9LTjRJYU40TnBFQlI4aDZXTXYtSzhBeEpTTVJEMHNmTlNVTC01d0NZNG5ERHpLWWNVYWRoZmlHb2RPdlhwN2VudWVYUnBJeEd6TGR3eVpybnU4Yng3MzZBN1hvQWdIRDFXYTVoMTVKYmh4a3E0Z2F2R1Z4QS1rbXd5WmJoeHozV3c3b3pUZ0ZOWmRGUk5yZWQxWldOS1dOQWdpa1hlanp5VUJfcU1PTjJtZXdnRjc0S2puMjZPc3pLR3FaS0tDQm94WE5RM1E?oc=5)
- [Georgetown University Article](https://news.google.com/rss/articles/CBMirwFBVV95cUxNVjVfa3BBRktqeENEUmJDUElpc21YemVuTkk1U3dsN2pOS00xYmJ1TDltd0I3b2dnY0Q5a080VElRZWFVQlRmZllqTU1VeC1VNXY3RDZzbzd2Vk9tTkU4cDVRUEhFWV9vZk9MMnRUbnZGQ1Y3WF80cW1vMXdwTEo5eEVIMnpaLTVxSXphTWRrM3FoWEp1dFFfaEF3TTA4d3U2OU5INEJlSlRDTG9IaGJV?oc=5)
- Company data is fictional sample data.

</details>

## energy-germany

**Query:** Find potential leads in the energy sector in Germany.

**Judge:** The report accurately reflects all details from the evidence without hallucination or omission. The next action for the sales manager is clear, direct, and fully backed by the lead's outreach note.

<details><summary>Report</summary>

## Summary
We have two prospective leads in the German energy sector, with one high-priority Hot lead ready for immediate engagement. Nordwind Energie has requested a meeting via their VP of Sustainability, while Solarfeld Technik remains unresponsive following an initial cold email.

## Ranked leads
| Company | Score | Tier | Outreach status |
| :--- | :--- | :--- | :--- |
| Nordwind Energie | 100 | Hot | meeting_requested |
| Solarfeld Technik | 32 | Cold | no_response |

## Lead details
- **Nordwind Energie**
  - Sector: Energy
  - Country: Germany
  - Employees: 1,900
  - Revenue: $840MUSD
  - Contact: Robin Krause, VP Sustainability
  - Outreach Channel: email
  - Last Contact: 2026-12-08
  - Outreach Note: Wants a call with the sustainability team
  - Score Breakdown: Size: 30 | Revenue: 20 | Decision Maker: 15 | Engagement: 35

- **Solarfeld Technik**
  - Sector: Energy
  - Country: Germany
  - Employees: 210
  - Revenue: $35MUSD
  - Contact: Chris Lang, Purchasing Officer
  - Outreach Channel: email
  - Last Contact: 2026-11-18
  - Outreach Note: (None)
  - Score Breakdown: Size: 20 | Revenue: 12 | Decision Maker: 0 | Engagement: 0

## Next actions
- **Nordwind Energie**: Schedule the requested call with their sustainability team.

## Sources and limits
- [S&P Global Article](https://news.google.com/rss/articles/CBMinAJBVV95cUxQRm5mMi1RU2VGNkFLeFRlME5IMlRodEd3U0ZNUU9MZDdNejY0Z2xUSmZHZHFXLVpGYWdNaWxLdVFVdzM4eURiMUZ1b3VkZWdoSDJIVUVFQnlYdE80NjVFbWZudVNHRUhYZHhmR3dzdGZMU1RDaGFJMy1fNThkTkhrYmE5SnNZbll0SmMyNEJ3cndHVzA1QXo3NFBXMk95MWlyb2N1NmZOUmdzZXUyc2hVU0Ricm85TUJfQnpHejB3U25ZTUJoc2dkQ28yVHVBZWlKNm1JTnhIZTBkdWFEaUN6VnhOdmNJYVBqYy1kejN0TzZsQTBxSU5QZHdDYzJULWdOV2hURWJRYk0xdjFkbzJZM1VXYk03QWZSTmdWdg?oc=5)
- [Seeking Alpha Article](https://news.google.com/rss/articles/CBMiwgFBVV95cUxOYkYydFR3NmhEMkFVcmU4OFlHTHFqV2pMQlBKRzRORnhZSk1Md0dDcHB4bEc3RmFZQl94YTU2ampuVHlqQXphMmZ3aWNpMlJocjh2WTRPeWdYM2hoWnFLWE1aeld6TDgtd3NEQzlvSFo1VkVkaTlFaFd1SXpuSmNKZDhNcERzRVF6UmkwcXhua2tRblVCWC1BYUhaVEljOC1OT0d4T25oRzNqcW5kTnpQbFNzVlA4dEJfM2JkZHRUT0dudw?oc=5)
- [Energy-Storage.News Article](https://news.google.com/rss/articles/CBMitgFBVV95cUxQdGY0cERfSHZ3NlpDMHBjby1GTFUxS2VpcGJ0OEg0SHM3N050eTd5OUhZMUZFcmhNc0FtY1BjblBXaUpEVUZocGpaUXBXTENuOEg2ZklCNkZQU2lVWTAyeDVEMmxjY0xwa0lOVy1ZX2M1ZkJpSUtDN1A5eDdPWHBvUGZjemdJNnNDeWk3OHJKYkJ4UWYzRzZCcXRwckhhU1RyQ1NuTmYwdjdxUmplWHh4OWxpY3dVUQ?oc=5)
- Company data is fictional sample data.

</details>

## no-match

**Query:** Find potential leads in the agriculture sector in Japan.

**Judge:** The report accurately reflects the evidence that no leads exist for the requested sector and country. Per the grading guidelines, clear communication of zero leads when none are available receives an actionability score of 5.

<details><summary>Report</summary>

## Summary
We cannot pursue this campaign because the database contains no matching companies for the Agriculture sector in Japan. Available sectors are restricted to Energy, Food & Beverage, Healthcare, and Hospitality, and available countries are limited to Canada, Germany, and the US. 

## Ranked leads
No matching leads

## Lead details
No leads to display.

## Next actions
No actions required as there are no Hot or Warm leads.

## Sources and limits
- Internal Database Search: [Internal CRM Query - Sector: Agriculture, Country: Japan]
- Company data is fictional sample data.

</details>
