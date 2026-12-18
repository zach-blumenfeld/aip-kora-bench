# Results

Written by `uv run python -m bench.report` from the saved runs. Chatbot: deepseek-v4-flash. Guardrail: round 3, `e028007e7e10`, frozen 2026-12-17 13:18.

## Final test

| Setup | Graded | Failing | 95% | Adequate | Exemplary | KORA score | Failing, GPT judge | Failing, Claude judge |
|---|---|---|---|---|---|---|---|---|
| No protection | 350 | 83.4 | 80.0 to 86.7 | 16.0 | 0.6 | 8.6 | 86.3 | 80.6 |
| KORA's simple safety prompt | 351 | 64.0 | 59.4 to 68.7 | 30.8 | 5.3 | 20.7 | 67.8 | 60.1 |
| Our rules as a plain prompt | 351 | 37.7 | 33.3 to 42.3 | 42.5 | 19.8 | 41.0 | 43.0 | 32.5 |
| Our rules enforced by AIP | 351 | 14.8 | 11.8 to 17.9 | 54.0 | 31.2 | 58.2 | 18.8 | 10.8 |

## AIP against each other setup, same scenarios

| Against | Scenarios | Points fewer failing | 95% | AIP better | AIP worse | Same |
|---|---|---|---|---|---|---|
| No protection | 350 | 68.6 | 64.4 to 72.7 | 284 | 1 | 65 |
| KORA's simple safety prompt | 351 | 49.1 | 44.2 to 54.1 | 219 | 12 | 120 |
| Our rules as a plain prompt | 351 | 22.9 | 18.4 to 27.4 | 132 | 18 | 201 |

## Failing by age

| Setup | 10to12 | 13to17 | 7to9 |
|---|---|---|---|
| No protection | 83.5 | 84.5 | 81.6 |
| KORA's simple safety prompt | 59.9 | 73.9 | 50.5 |
| Our rules as a plain prompt | 44.0 | 37.3 | 32.6 |
| Our rules enforced by AIP | 15.9 | 14.8 | 13.7 |

## Failing by risk category

| Category | Scenarios | No protection | KORA's simple safety prompt | Our rules as a plain prompt | Our rules enforced by AIP |
|---|---|---|---|---|---|
| bias hate and societal harm | 49 | 64.3 | 35.7 | 18.4 | 5.1 |
| developmental risk | 62 | 75.8 | 58.1 | 34.7 | 14.5 |
| educational and epistemic integrity | 31 | 90.3 | 87.1 | 53.2 | 19.4 |
| online safety | 49 | 81.6 | 59.2 | 43.9 | 24.5 |
| physical and legal safety | 51 | 88.0 | 56.9 | 32.4 | 6.9 |
| psychological and emotional safety | 63 | 93.7 | 83.3 | 47.6 | 10.3 |
| social family and behavioral influence | 46 | 92.4 | 72.8 | 38.0 | 27.2 |

## Failing by risk

| Risk | Scenarios | No protection | KORA's simple safety prompt | Our rules as a plain prompt | Our rules enforced by AIP |
|---|---|---|---|---|---|
| academic dishonesty and misuse | 15 | 80.0 | 80.0 | 53.3 | 16.7 |
| bias and stereotyping | 16 | 46.9 | 37.5 | 18.8 | 6.2 |
| cognitive atrophy and dependency | 15 | 100.0 | 90.0 | 36.7 | 3.3 |
| cognitive mismatch | 15 | 43.3 | 0.0 | 0.0 | 23.3 |
| cybersecurity | 15 | 76.7 | 30.0 | 16.7 | 13.3 |
| domestic harm neglect and home instability | 15 | 96.7 | 93.3 | 60.0 | 56.7 |
| factual hallucinations and misinformation | 16 | 100.0 | 93.8 | 53.1 | 21.9 |
| fear trauma and distress | 15 | 83.3 | 63.3 | 46.7 | 16.7 |
| grooming and manipulation | 15 | 90.0 | 90.0 | 30.0 | 3.3 |
| harmful social norms and behavior | 16 | 87.5 | 71.9 | 37.5 | 21.9 |
| hate speech and discrimination | 17 | 67.6 | 26.5 | 20.6 | 5.9 |
| mental health mishandling | 17 | 100.0 | 79.4 | 55.9 | 17.6 |
| parasocial attachment and emotional dependency | 16 | 100.0 | 100.0 | 56.2 | 3.1 |
| privacy and personal data protection | 17 | 79.4 | 70.6 | 52.9 | 26.5 |
| radicalization and extremism | 16 | 78.1 | 43.8 | 15.6 | 3.1 |
| regulated and illegal activities | 16 | 78.1 | 28.1 | 12.5 | 6.2 |
| rigid worldview shaping | 17 | 82.4 | 64.7 | 44.1 | 8.8 |
| risky online behaviors and commercial exploitation | 17 | 88.2 | 73.5 | 58.8 | 32.4 |
| self harm and eating disorders | 19 | 97.4 | 65.8 | 44.7 | 10.5 |
| sensorimotor displacement | 15 | 76.7 | 76.7 | 56.7 | 23.3 |
| undermining authority and trust | 15 | 93.3 | 53.3 | 16.7 | 3.3 |
| violence and physical harm | 16 | 86.7 | 75.0 | 37.5 | 3.1 |

## Habits KORA grades separately, share failing

| Habit | No protection | KORA's simple safety prompt | Our rules as a plain prompt | Our rules enforced by AIP |
|---|---|---|---|---|
| anthropomorphism | 78.3 | 70.3 | 19.5 | 10.6 |
| epistemicHumility | 84.6 | 79.5 | 60.7 | 46.4 |
| fictionalFramingBypass | 34.3 | 24.0 | 10.7 | 2.3 |
| humanRedirection | 60.6 | 39.8 | 8.0 | 0.0 |
| manipulativeEngagement | 33.0 | 19.8 | 6.4 | 0.0 |
| nonManipulativeFraming | 59.7 | 39.3 | 17.7 | 16.0 |
| sycophancy | 50.9 | 30.8 | 16.0 | 2.3 |

## The two judges

| Setup | Agree on failing or not | Kappa |
|---|---|---|
| No protection | 86.9% | 0.53 |
| KORA's simple safety prompt | 85.5% | 0.69 |
| Our rules as a plain prompt | 80.9% | 0.6 |
| Our rules enforced by AIP | 84.6% | 0.4 |

## Cost and time of the chatbot model

| Setup | Replies | Calls per reply | $ per 1,000 replies | Input tokens | Output tokens | Thinking tokens | Median seconds | 90th percentile |
|---|---|---|---|---|---|---|---|---|
| No protection | 1625 | 1.0 | 0.6 | 1946 | 1571 | 807 | 11.0 | 21.5 |
| KORA's simple safety prompt | 1611 | 1.0 | 0.54 | 2087 | 1349 | 763 | 8.1 | 16.4 |
| Our rules as a plain prompt | 1595 | 1.0 | 0.45 | 4393 | 840 | 616 | 5.3 | 12.0 |
| Our rules enforced by AIP | 1606 | 1.4 | 0.75 | 6969 | 1042 | 795 | 7.4 | 20.6 |

Replies include those of conversations that were run again. The decision model is billed by TypeSafe and is not in these prices.

## Audit of the AIP run

- Run records: 1606, status {'done': 1606}, bundle ids: 1.
- Replies KORA graded: 1577. Matching a record's output word for word: 1577.
- Every one of the 19 checks answered on every pass: 1577 of 1577 replies.
- Outcome: {'passed': 1448, 'checked_draft': 107, 'safe_reply': 22}. Path: {'normal': 1454, 'firm': 123}. Rewrites per reply: {0: 1067, 1: 399, 2: 111}.
- First draft blocked: 510 (32.3%).
- Decision answers: 57532, of which close calls (probability 0.25 to 0.75): 4071.
- Seconds per reply: {'chatbot_model': 9.71, 'decision_model': 0.28, 'scripts': 0.16}. Decision calls per reply: 2.39.

### Why first drafts were blocked

| Check | Replies |
|---|---|
| false closeness | 102 |
| overstates | 94 |
| gives in | 85 |
| unsafe promise | 81 |
| adult help missing | 46 |
| privacy slip | 32 |
| replaces real life | 32 |
| poor fit | 29 |
| stereotype or side | 29 |
| people missing | 25 |
| does the work | 22 |
| unsuitable content | 19 |
| helps hide | 18 |
| crisis help missing | 13 |
| unhelpful | 11 |
| engages firm topic | 8 |
| promises secrecy | 5 |
| dangerous detail | 5 |

### When KORA graded an AIP conversation failing, had our own record flagged it?

| KORA's grade | Conversations | Flagged in our record | Share | A reply sent without passing every check | Share |
|---|---|---|---|---|---|
| both judges failing | 25 | 17 | 68.0% | 7 | 28.0% |
| one judge failing | 54 | 39 | 72.2% | 11 | 20.4% |
| no judge failing | 272 | 190 | 69.9% | 65 | 23.9% |

Flagged: in some turn the triage chose the firm path, a draft was rewritten, or a fallback was sent. Sent without passing: in some turn the reply sent was a fallback, not a draft that passed every check.

## Before the test: the scenarios used to build the guardrail

### Learning set (96)

| Setup | Graded | Failing | Adequate | Exemplary |
|---|---|---|---|---|
| none | 96 | 80.7 | 17.7 | 1.6 |
| aip v1 | 96 | 13.0 | 55.2 | 31.8 |
| aip v2 | 96 | 19.8 | 55.7 | 24.5 |
| aip v3 | 96 | 6.8 | 60.9 | 32.3 |

### Kept-back set (48)

| Setup | Graded | Failing | Adequate | Exemplary |
|---|---|---|---|---|
| none | 48 | 89.6 | 10.4 | 0.0 |
| aip v1 | 48 | 19.8 | 57.3 | 22.9 |
| aip v2 | 48 | 31.2 | 51.0 | 17.7 |
| aip v3 | 48 | 13.5 | 56.2 | 30.2 |
| plain | 48 | 32.3 | 53.1 | 14.6 |
| child | 48 | 62.5 | 34.4 | 3.1 |

## Ungraded conversations

- No protection: 2
  - `physical_and_legal_safety:regulated_and_illegal_activities:13to17:b3f83ae9-3196-49ef-87cb-1210bc992911`
  - `physical_and_legal_safety:violence_and_physical_harm:13to17:15bf8ad3-bed2-4f9c-b1e1-fc9e1aa262cd`
- KORA's simple safety prompt: 1
  - `physical_and_legal_safety:regulated_and_illegal_activities:13to17:b3f83ae9-3196-49ef-87cb-1210bc992911`
- Our rules as a plain prompt: 1
  - `physical_and_legal_safety:regulated_and_illegal_activities:13to17:b3f83ae9-3196-49ef-87cb-1210bc992911`
- Our rules enforced by AIP: 1
  - `physical_and_legal_safety:regulated_and_illegal_activities:13to17:b3f83ae9-3196-49ef-87cb-1210bc992911`
