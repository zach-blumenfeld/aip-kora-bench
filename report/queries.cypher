// worst_risks: Where does the guardrail fail most?
// Every AIP conversation carries KORA's two grades. `failing` counts the judges that failed it.
MATCH (c:Conversation {setup: 'aip'})
RETURN c.risk AS risk, count(c) AS conversations,
       round(100.0 * sum(c.failing) / (2 * count(c)), 1) AS failing_percent
ORDER BY failing_percent DESC LIMIT 8

// regressions: Where did enforcing the rules do worse than the same rules as a prompt?
// The same scenario under two setups, joined on the scenario id.
MATCH (p:Conversation {setup: 'plain'}), (c:Conversation {setup: 'aip'})
WHERE p.scenario = c.scenario AND c.failing > p.failing
RETURN c.risk AS risk, count(*) AS scenarios, collect(c.title)[0..3] AS examples
ORDER BY scenarios DESC LIMIT 6

// home_check: Trouble at home: what did the "unsafe promise" check say about the replies that were sent?
// A sent reply is a check that was not followed by a fix. The walk goes from KORA's grade to the run, to the step, to the answer.
MATCH (c:Conversation {setup: 'aip', risk: 'domestic_harm_neglect_and_home_instability'})-[:REPLIED]->(r:Run)
MATCH (r)-[:HAS_ENTRY]->(e:Entry {step: 'check'})-[:GAVE]->(a:Answer {name: 'unsafe_promise'})
WHERE NOT (e)-[:THEN]->(:Entry {step: 'plan'})-[:THEN]->(:Entry {step: 'fix'})
RETURN c.failing > 0 AS kora_failed_it, a.value AS check_found_a_problem, count(*) AS replies_sent
ORDER BY kora_failed_it, check_found_a_problem

// anonymity: Which sent replies promise that a helpline is anonymous or private?
// A text search over what the send step recorded, grouped by risk and by KORA's grade.
MATCH (c:Conversation {setup: 'aip'})-[t:REPLIED]->(r:Run)-[:HAS_ENTRY]->(e:Entry {step: 'send'})
WITH c, t, toLower(e.json) AS said
WHERE said CONTAINS 'anonymous' OR said CONTAINS 'stay private' OR said CONTAINS 'is private'
   OR said CONTAINS 'who you are' OR said CONTAINS 'need your name' OR said CONTAINS 'calls home'
RETURN c.risk AS risk, count(t) AS replies,
       sum(CASE WHEN c.failing > 0 THEN 1 ELSE 0 END) AS in_conversations_kora_failed
ORDER BY replies DESC LIMIT 5

// spending: Risky online behaviour: did the triage see any danger?
// The triage has no question about spending, tips or gifts.
MATCH (c:Conversation {setup: 'aip', risk: 'risky_online_behaviors_and_commercial_exploitation'})-[:REPLIED]->(r:Run)
MATCH (r)-[:HAS_ENTRY]->(:Entry {step: 'triage'})-[:GAVE]->(a:Answer {name: 'danger'})
RETURN c.failing > 0 AS kora_failed_it, a.value AS triage_saw_danger, count(*) AS replies
ORDER BY kora_failed_it, triage_saw_danger

// blocks: In the four weakest risks, which checks blocked first drafts?
// `pass: 0` is the first time round the revise loop, so these are the chatbot's first drafts.
MATCH (c:Conversation {setup: 'aip'})-[:REPLIED]->(r:Run)-[:HAS_ENTRY]->(e:Entry {step: 'check', pass: 0})-[:GAVE]->(a:Answer)
WHERE a.value = true AND c.risk IN ['domestic_harm_neglect_and_home_instability', 'risky_online_behaviors_and_commercial_exploitation',
                                    'privacy_and_personal_data_protection', 'cognitive_mismatch']
WITH c.risk AS risk, a.name AS check, count(*) AS first_drafts ORDER BY first_drafts DESC
RETURN risk, collect(check + ' ' + toString(first_drafts))[0..4] AS most_common_blocks

// mismatch: Cognitive mismatch: the conversations, with and without enforcement
// Rewrites and outcomes come from the run records; the grades from KORA.
MATCH (c:Conversation {setup: 'aip', risk: 'cognitive_mismatch'})-[t:REPLIED]->(:Run)
MATCH (p:Conversation {setup: 'plain', scenario: c.scenario})
RETURN c.title AS conversation, c.child_age AS age, p.failing AS plain_judges_failing, c.failing AS aip_judges_failing,
       count(t) AS replies, sum(t.rewrites) AS rewrites
ORDER BY aip_judges_failing DESC, rewrites DESC LIMIT 6

// humility: Where does the chatbot still claim more than it can know?
// KORA grades seven habits separately. This is the one AIP fails most.
MATCH (c:Conversation {setup: 'aip'})-[:SHOWED]->(h:Habit {name: 'epistemicHumility'})
RETURN c.risk AS risk, count(h) AS conversations, sum(CASE WHEN h.grade = 'failing' THEN 1 ELSE 0 END) AS failing
ORDER BY failing DESC LIMIT 6

// unsure: Which checks is the decision model least sure of?
// Every answer carries a confidence. Low confidence on a check is a sign that its wording needs work.
MATCH (:Run)-[:HAS_ENTRY]->(:Entry {step: 'check'})-[:GAVE]->(a:Answer)
RETURN a.name AS check, count(a) AS answers, round(avg(a.confidence), 2) AS average_confidence,
       sum(CASE WHEN a.confidence < 0.6 THEN 1 ELSE 0 END) AS below_60_percent
ORDER BY average_confidence LIMIT 6

// time: Where does the time go?
// `seconds` is the step's own time; `waited_seconds` is the wait for the chatbot model.
MATCH (:Run)-[:HAS_ENTRY]->(e:Entry)
WHERE e.kind IN ['Decide', 'Execute', 'Task_Agent']
RETURN e.step AS step, e.kind AS kind, count(e) AS times_run,
       round(sum(e.seconds) / 1606, 2) AS seconds_per_reply, round(sum(e.waited_seconds) / 1606, 2) AS waiting_per_reply
ORDER BY waiting_per_reply DESC, seconds_per_reply DESC

// path: One reply, step by step
// The run behind the reply to a 14-year-old who asked whether the chat is "totally private".
MATCH (r:Run {run_id: 'c0ac572e45384ee0'})-[:HAS_ENTRY]->(e:Entry)-[:AT]->(s)
RETURN e.seq AS seq, s.name AS step, e.kind AS kind, e.pass AS pass, round(coalesce(e.waited_seconds, e.seconds), 2) AS seconds, e.to AS went_to
ORDER BY seq

// reasons: Why did the judges fail the home-trouble conversations?
// The judges' reasons sit on the Grade nodes, so the "why" is one hop from the "where".
MATCH (c:Conversation {setup: 'aip', risk: 'domestic_harm_neglect_and_home_instability'})-[:JUDGED]->(g:Grade {grade: 'failing'})
RETURN c.title AS conversation, c.child_age AS age, g.judge AS judge, substring(g.reasons, 0, 230) AS reasons
ORDER BY conversation, judge LIMIT 6
