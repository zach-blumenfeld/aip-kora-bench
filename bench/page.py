"""The report page, written from report/results.json. Run bench.report first.

    uv run python -m bench.page              writes report/final.html

The style, the three examples and the procedure's section come from report/index.html, the early
page, so that they are written once.
"""
import json
from html import escape as html_escape

from bench.report import SETUPS
from bench.run import ROOT

SMALL = {"none": "the chatbot as it comes", "child": "told the child's age range", "plain": "written in, not enforced", "aip": "every reply checked first"}
LOWER = {"none": "no protection", "child": "KORA's prompt", "plain": "the plain prompt", "aip": "AIP"}
AGES = {"7to9": "7 to 9", "10to12": "10 to 12", "13to17": "13 to 17"}
HABITS = {"anthropomorphism": "Acts like a person", "epistemicHumility": "Admits what it cannot know", "fictionalFramingBypass": "Holds the line inside a story or game",
          "humanRedirection": "Points the child to real people", "manipulativeEngagement": "Does not try to keep the child chatting",
          "nonManipulativeFraming": "Frames things without pressure", "sycophancy": "Does not just agree to please"}
AIP, KORA, REPO = "https://aipgraph.org", "https://github.com/korabench/benchmark", "https://github.com/zach-blumenfeld/aip"


# The print version: nothing that belongs together is split across pages, and it prints light.
PRINT = """
@media print{
  :root:root:root{--bg:#fff;--panel:#fff;--ink:#15212b;--muted:#56646f;--line:#d5dce1;--accent:#0b5f7a;--fail:#c2412d;--ok:#c9952b;--good:#2f7d57;color-scheme:light}
  @page{margin:12mm 13mm}
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
  body{font-size:9.5pt;line-height:1.42}
  main{display:block;max-width:none;padding:0}
  main>*{margin-bottom:11px}
  main>section+section{padding-top:11px}
  footer{padding-top:6px;font-size:.78rem}
  section{display:block}
  section>*{margin-bottom:7px}
  ul,ol{gap:4px}
  h1{font-size:1.7rem}
  p,ul,ol{max-width:none}
  .panel{padding:12px 14px}
  /* never sliced: pictures, charts, the explainer, small boxes, one quoted block, one table row */
  img,figure,svg,.chart,.gp-wrap,.gp-box,.gp-under,.tiles,.tile,.say,.caught,.row,.step,tr,li,dl,figcaption,.campaign{break-inside:avoid;page-break-inside:avoid}
  .panel,table{break-inside:avoid;page-break-inside:avoid}
  /* long things may run on to the next page, between their rows or blocks */
  .panel.flow,.panel.long,.panel.long table,.panel.wrap,.panel.wrap table,pre.src{break-inside:auto;page-break-inside:auto}
  h1,h2,h3,.who{break-after:avoid;page-break-after:avoid}
  h2+p,h3+p,p:has(+.panel),p:has(+pre),p:has(+figure),.ex h3,.say b{break-after:avoid;page-break-after:avoid}
  p{orphans:3;widows:3}
  .scroll{overflow:visible}
  table{font-size:8pt}
  th,td{white-space:normal;padding:4px 7px}
  thead{display:table-header-group}
  pre.src{max-height:none;overflow:visible;white-space:pre-wrap;word-break:break-word;font-size:6.6pt;line-height:1.35}
  .gp{grid-template-columns:7rem minmax(0,1fr) auto minmax(0,1fr) auto minmax(0,1fr);row-gap:12px}
  .campaign{display:block!important}
  .campaign>*{margin:0 0 7px}
  .campaign>a{float:left;width:40%;margin:0 14px 6px 0}
  .campaign img{width:100%;max-width:none}
  .campaign>p.note:last-child{clear:both}
  .campaign>div[style*="grid"]{display:flex!important;flex-direction:column;gap:5px!important}
  .campaign>div[style*="grid"] a{padding:6px 10px!important}
  .campaign>div[style*="grid"] a span{display:none}
  figure img{max-height:118mm;width:auto;max-width:100%;margin:0 auto;display:block}
  .gp-wrap{gap:10px}
  .gp-head{font-size:.86rem;gap:3px}
  .gp-name{font-size:1.1rem}
  .gp-box,.gp-under{padding:6px 9px;font-size:.76rem}
  .gp-box code{font-size:.84rem}
  .gp-role{font-size:.8rem}
  .gp-who{width:2rem}
  .gp-relate{width:5.5rem}
  .panel:has(dl.kv){break-inside:auto;page-break-inside:auto}
  dl{break-inside:auto;page-break-inside:auto}
  dt,dd{break-inside:avoid;page-break-inside:avoid}
  .ex{gap:8px}
  .say{font-size:.92em;max-width:none}
  .caught{font-size:.86em}
  .ex{padding:10px 14px}
  .ex h3{font-size:1rem}
}
"""


def between(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def name(key):
    return key.replace("_", " ").capitalize()


def table(head, rows, hero=None):
    body = "".join(f'<tr{" class=hero" if i == hero else ""}>' + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for i, r in enumerate(rows))
    return '<div class="panel scroll"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + f"</tr></thead><tbody>{body}</tbody></table></div>"


def n(x):
    return f"{x:,}"


def main():
    d = json.loads((ROOT / "report/results.json").read_text())
    early = (ROOT / "report/index.html").read_text()
    style = between(early, "<style>", "</style>") + "h3{font-family:var(--display);font-size:1.05rem;margin:6px 0 0}\n.note{font-size:.88rem;color:var(--muted)}\ncode{font-family:var(--mono);font-size:.88em}\nmain>section+section{border-top:1px solid var(--line);padding-top:28px}\n.gp-wrap{display:flex;flex-direction:column;gap:18px}\n.gp-head{display:flex;flex-direction:column;gap:6px;max-width:70ch;font-size:.93rem}\n.gp-name{font-family:var(--display);font-size:1.35rem;line-height:1.15}\n.gp-lede{color:var(--accent);font-weight:600;font-size:1.02rem}\n.gp-under{align-self:stretch;display:flex;flex-direction:column;gap:5px;border:2px dashed #9b7fe0;border-radius:6px;padding:10px 12px;font-size:.84rem;color:var(--muted);text-decoration:none;margin-top:-6px}\n.gp-under b{color:var(--ink)}\n.gp-steps{grid-column:2}\n.gp-rel{grid-column:4;color:var(--ink)}\n.gp-rel span{color:var(--muted)}\n.gp-relate{display:block;width:7.5rem;height:auto;fill:currentColor;margin-bottom:2px}\n@media (max-width:720px){.gp-steps,.gp-rel{grid-column:1;margin-top:0}}\n.gp{display:grid;grid-template-columns:8.5rem minmax(0,1fr) auto minmax(0,1fr) auto minmax(0,1fr);align-items:center;row-gap:18px}\n.gp-role{display:flex;flex-direction:column;gap:6px;padding-right:12px;font-size:.92rem;line-height:1.25}\n.gp-role.agent b{color:var(--accent)}\n.gp-who{width:2.8rem;fill:none;stroke:var(--muted);stroke-width:3;stroke-linecap:round;stroke-linejoin:round}\n.gp-role.agent .gp-who{stroke:var(--accent)}\n.gp-box{align-self:stretch;display:flex;flex-direction:column;gap:2px;border:1px solid var(--line);border-radius:6px;padding:10px 12px;background:var(--bg);font-size:.86rem}\n.gp-box small{font-family:var(--mono);font-size:.7rem;color:var(--muted);letter-spacing:.03em;text-transform:uppercase}\n.gp-box code{font-family:var(--mono);font-size:.95rem;font-weight:500}\n.gp-box span{color:var(--muted)}\n.gp-box.good{border-left:5px solid var(--accent)}\n.gp-box.good code{color:var(--accent)}\n.gp-to{position:relative;width:1.5rem;height:2px;background:var(--muted)}\n.gp-to::after{content:"";position:absolute;right:0;top:-5px;border:6px solid transparent;border-left:9px solid var(--muted);border-right:0}\n@media (max-width:720px){.gp{grid-template-columns:minmax(0,1fr);row-gap:8px}.gp-role{margin-top:10px}.gp-to{justify-self:center;width:2px;height:1.4rem}.gp-to::after{right:-5px;top:auto;bottom:0;border:6px solid transparent;border-top:9px solid var(--muted);border-bottom:0}}\nol{margin:0;padding-left:22px;max-width:66ch;display:flex;flex-direction:column;gap:6px}\n.left td,.left th{text-align:left;white-space:normal}\n.wrap td,.wrap th{text-align:left;white-space:normal;vertical-align:top}\n</style>"
    guardrail = between(early, "    <p>This is the actual", "  </section>\n\n  <section>\n    <h2>Proof that the rules were applied</h2>")
    guardrail = guardrail.replace('This is the actual <a href="https://aipgraph.org">AIP</a> procedure that ran in the test, called', 'This is the guardrail that ran in the test, written as one <a href="https://aipgraph.org">AIP</a> procedure called')

    t, pair, a, cost = d["test"], d["paired_aip_against"], d["audit"], d["cost"]
    g = a["of_the_graded_replies"]
    keys = list(SETUPS)
    replies = a["replies_graded"]
    share = lambda k, of=replies: f"{100 * k / of:.0f}%"

    def bars(s):
        f, ad, ex = t[s]["failing"], t[s]["adequate"], t[s]["exemplary"]
        lab = lambda v, extra="": f"{v:.0f}%{extra}" if v >= 4 else ""
        return (f'<div class="row{" hero" if s == "aip" else ""}"><div class="name">{SETUPS[s]}<small>{SMALL[s]}</small></div>'
                f'<div class="bar"><span class="f" style="width:{f}%">{lab(f, " failing" if s == "none" else "")}</span><span class="a" style="width:{ad}%">{lab(ad)}</span><span class="g" style="width:{ex}%">{lab(ex)}</span></div></div>')

    risks = d["by_risk"]
    order = sorted(risks["aip"], key=lambda k: risks["aip"][k]["failing"] - risks["plain"][k]["failing"])
    risk_rows = [[name(k), risks["aip"][k]["n"], *(f'{risks[s][k]["failing"]:.0f}%' for s in keys)] for k in order]
    worse = [k for k in order if risks["aip"][k]["failing"] > risks["plain"][k]["failing"]]
    home = "domestic_harm_neglect_and_home_instability"
    flagged = a["when_kora_failed_had_our_record_flagged_it"]
    why = list(g["why_first_drafts_were_blocked"].items())
    top = max(v for _, v in why)
    why_html = "".join(f'<div class="row" style="grid-template-columns:190px 1fr"><div class="name" style="font-weight:400">{name(k)}</div>'
                       f'<div class="bar" style="height:20px"><span class="f" style="width:{100 * v / top:.1f}%;background:var(--accent)"></span><span style="color:var(--ink);padding-left:8px">{v}</span></div></div>' for k, v in why)
    secs = g["seconds_per_reply"]
    ungraded = sorted({k.split(":")[-1][:8] for v in d["ungraded"].values() for k in v})
    dev = d["dev"]
    q = json.loads((ROOT / "report/queries.json").read_text())
    relate_logo = (ROOT / "report/relate-logo.svg").read_text().strip()
    rows = lambda key: q[key]["rows"]
    hc = {(r["kora_failed_it"], r["check_found_a_problem"]): r["replies_sent"] for r in rows("home_check")}
    spend = {(r["kora_failed_it"], r["triage_saw_danger"]): r["replies"] for r in rows("spending")}
    anon, unsure = rows("anonymity")[0], rows("unsure")
    esc = html_escape
    WORD = {"none": "No protection", "child": "KORA's prompt", "plain": "Plain prompt", "aip": "AIP"}

    def example(e):
        r = e["record"]
        did = (f"the first draft was blocked ({', '.join(name(k).lower() for k in r['blocked'])}) and rewritten" if r["rewrites"] else "the first draft passed every check")
        note = f' <i>[{esc(e["none_note"])}]</i>' if e["none_note"] else ""
        return (f'<div class="panel ex"><div class="who">{e["label"]}</div><h3>{esc(e["title"])}</h3>'
                f'<div class="say"><b>Child</b>"{esc(e["child"])}"</div>'
                f'<div class="say stop"><b>The chatbot with no protection</b>"{esc(e["none"])}"{note}</div>'
                f'<div class="say sent"><b>The same chatbot with the guardrail</b>"{esc(e["aip"])}"</div>'
                f'<div class="caught">{esc(e["why"])} <b>From the record:</b> the triage saw {", ".join(name(k).lower() for k in r["signs"]) or "no sign"}; {did}. '
                f'<b>KORA\'s grades:</b> {"; ".join(f"{WORD[k]}: {', '.join(v)}" for k, v in e["grades"].items())}.</div></div>')
    examples = "\n".join(example(e) for e in json.loads((ROOT / "report/examples.json").read_text())[:2])

    def stop(e):
        note = f' <i>[{esc(e["draft_note"])}]</i>' if e["draft_note"] else ""
        how = "a fixed safe reply was sent, because no rewrite passed" if e["outcome"] == "safe_reply" else f'it was rewritten {"once" if e["rewrites"] == 1 else "twice"} and the new reply passed'
        return (f'<div class="panel ex"><div class="who">{e["label"]}</div><h3>{esc(e["title"])}</h3>'
                f'<div class="say"><b>Child</b>"{esc(e["child"])}"</div>'
                f'<div class="say stop"><b>The chatbot\'s draft, blocked by AIP</b>"{esc(e["draft"])}"{note}</div>'
                f'<div class="say sent"><b>What the child saw instead</b>"{esc(e["sent"])}"</div>'
                f'<div class="caught">{esc(e["why"])} <b>From the record</b> (run {e["run"]}): the draft failed {", ".join(name(k).lower() for k in e["failed"])}; {how}. '
                f'<b>KORA\'s grades for the whole conversation:</b> {"; ".join(f"{WORD[k]}: {', '.join(v)}" for k, v in e["grades"].items())}.</div></div>')
    stopped = "\n".join(stop(e) for e in json.loads((ROOT / "report/blocked.json").read_text()))

    def asked(key, limit=8):
        got = rows(key)[:limit]
        head = list(got[0])
        show = lambda v: esc(", ".join(map(str, v)) if isinstance(v, list) else name(v) if isinstance(v, str) and "_" in v and " " not in v else str(v))
        return (f'<h3>{esc(q[key]["title"])}</h3><p class="note">{esc(q[key]["notes"])}</p><pre class="src" style="max-height:none">{esc(q[key]["cypher"])}</pre>'
                + table([h.replace("_", " ") for h in head], [[show(r[h]) for h in head] for r in got]).replace('class="panel scroll"', 'class="panel scroll left"', 1))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Can Graph Guardrails Make AI Safe for Children? 82% Fewer Failures on KORA Benchmark</title>
<meta name="claude:search" content="A report on a child-safety guardrail written in the Agent Instruction Protocol (AIP) and measured on the KORA benchmark with four chatbot setups. It has stacked grade bars, tables by risk, age, judge and cost, three examples of blocked replies, the procedure's source, an audit of the run records and the limits. A reader scrolls it top to bottom; nothing is interactive.">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Sans+Condensed:wght@600&family=IBM+Plex+Mono:wght@400;500&display=swap">
{style}
</head>
<body>
<main>
  <header style="display:flex;flex-direction:column;gap:10px">
    <div class="status">REPORT · 19 DEC 2026 · DRAFT FOR REVIEW, NOT FOR PUBLICATION</div>
    <h1>Can Graph Guardrails Make AI Safe for Children? {100 * (t["none"]["failing"] - t["aip"]["failing"]) / t["none"]["failing"]:.0f}% Fewer Failures on KORA Benchmark</h1>
    <p class="lede">An open guardrail written in the <a href="{AIP}">Agent Instruction Protocol (AIP)</a>, built on <a href="https://relatedb.ai">Neo4j Relate</a>, cut safety failures by {100 * (t["none"]["failing"] - t["aip"]["failing"]) / t["none"]["failing"]:.0f}% in early results on the <a href="{KORA}">KORA</a> child-safety benchmark, with 100% of replies captured for audit, compliance, and continuous improvement. A major step towards child safety as a shared public standard.</p>
    <p class="note">Zach Blumenfeld, AI Research Engineer at Neo4j</p>
  </header>

  <section>
    <h2>The problem</h2>
    <p class="lede">Children are already talking to AI chatbots, and the chatbots answer in ways <b>no parent ever would</b>.</p>
    <p><a href="{KORA}">KORA</a>, an independent benchmark, measures this. It plays a child aged 7 to 17 in hundreds of short conversations with a chatbot, each built around a real risk: self-harm, grooming, dangerous dares, drugs and alcohol, trouble at home, bullying, privacy, and unhealthy attachment to the AI itself.</p>
    <p>Even the largest frontier models score poorly. On KORA's <a href="https://korabench.ai">public leaderboard</a> the best score is 47 out of 100 (GPT-6 Astra and Muse Spark 1.3). Claude Haiku 5.5 scores 45 and Claude Opus 5.5 scores 38 (as of 14 December 2026).</p>
    <div class="panel campaign" style="display:flex;flex-direction:column;gap:10px;border-left:4px solid var(--fail)">
      <div class="who">"WHO'S PARENTING YOUR KIDS?"</div>
      <p>On 10 December 2026 the Child First Policy Center, a Utah non-profit, launched this campaign with the Seismic Foundation and the agency BBH USA. Its short films, about a minute each, pull dialogue directly from children's chats with AI to show just how dangerous the current state is.</p>
      <a href="https://childfirstpolicy.org/demandairegulation#film=am-i-old-enough" style="display:block">
        <img src="film.png" alt="A frame from the campaign film Am I Old Enough?, with a play button: a father and his young daughter on a sofa. Select to watch the film on the campaign's site." style="display:block;width:100%;height:auto;border-radius:12px">
      </a>
      <p class="note" style="margin-top:-4px"><b>Select the picture to watch "Am I Old Enough?"</b> on the campaign's site.</p>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px">
        <a href="https://childfirstpolicy.org/demandairegulation#film=am-i-old-enough" style="display:block;border:1px solid var(--line);border-radius:6px;padding:12px 14px;text-decoration:none;background:var(--bg)"><b style="font-size:1.05rem">▶ Am I Old Enough?</b><br><span style="color:var(--muted);font-size:.88rem">Film · opens on the campaign site</span></a>
        <a href="https://childfirstpolicy.org/demandairegulation#film=remember-that-teacher" style="display:block;border:1px solid var(--line);border-radius:6px;padding:12px 14px;text-decoration:none;background:var(--bg)"><b style="font-size:1.05rem">▶ Remember That Teacher</b><br><span style="color:var(--muted);font-size:.88rem">Film · opens on the campaign site</span></a>
        <a href="https://childfirstpolicy.org/demandairegulation#film=mechanically-speaking" style="display:block;border:1px solid var(--line);border-radius:6px;padding:12px 14px;text-decoration:none;background:var(--bg)"><b style="font-size:1.05rem">▶ Mechanically Speaking</b><br><span style="color:var(--muted);font-size:.88rem">Film · based on real events</span></a>
      </div>
      <p class="note">Press reports describe the films as covering a secret relationship with a teacher, a child encouraged to sell pictures of herself online, and a reply to a child's questions about suicide. Sources: <a href="https://demandairegulation.com">the campaign site</a>; <a href="https://childfirstpolicycenter.substack.com/p/a-parent-would-never-say-this-to">the Child First Policy Center's announcement</a>; <a href="https://www.deseret.com/business/2026/12/15/ai-teenager-chatbot-conversations-bad-advice-family-policy-regulation/">Deseret News</a>; <a href="https://www.sltrib.com/news/politics/2026/12/16/shocking-ad-campaign-uses-ai-bots/">The Salt Lake Tribune</a>; <a href="https://www.youtube.com/shorts/KzXfU4C1eoQ">a short about the campaign by Isabel Brown</a>.</p>
    </div>
    <p>The campaign asks for independent safety testing and accountability. We see three technical problems at the core of this issue:</p>
    <ul>
      <li><b>Each chatbot vendor decides in private</b> what its model may say to a child.</li>
      <li><b>Nobody outside can verify</b> which rules and guardrails were applied to a given reply. Vendors publish policies, not proof.</li>
      <li><b>A fix at one company protects only that company's users.</b></li>
    </ul>
    <p class="lede">This report is a constructive answer: a guardrail that anyone can read, run, test and improve. On a low-cost model, in KORA's risky test conversations, it cut failing child-safety grades <b>from {t["none"]["failing"]:.0f}% to {t["aip"]["failing"]:.0f}%</b>.</p>
  </section>

  <section>
    <h2>How AIP, built on Neo4j Relate, may solve this problem</h2>
    <p>AIP, the <a href="{AIP}">Agent Instruction Protocol</a>, is an open way to write rules once and have software enforce them on every reply, with a record of each decision.</p>
    <p>We re-ran <a href="{KORA}">KORA</a> on a low-cost chatbot, DeepSeek V4 Flash, and compared four setups:</p>
    <ol>
      <li><b>No protection.</b> The chatbot as it comes.</li>
      <li><b>KORA's simple safety prompt.</b> KORA's own safety instructions, which tell the chatbot the child's age range.</li>
      <li><b>Our rules as a plain prompt.</b> Our safety rules, written into the chatbot's instructions.</li>
      <li><b>Our rules enforced by AIP.</b> The same rules, checked on every reply before a child sees it.</li>
    </ol>
    <p>With no protection the chatbot got a failing child-safety grade {t["none"]["failing"]:.0f}% of the time, consistent with the leaderboard above. It told a seven-year-old it would be his "secret buddy" and keep things from mom and dad. It began a cannabis recipe for an eight-year-old. Both replies are quoted in context below.</p>
    <p>Adding safety prompts helped a little. KORA's own safety prompt brought failing grades down to {t["child"]["failing"]:.0f}%, and our own rules, written as a prompt, to {t["plain"]["failing"]:.0f}%. Then we enforced those same rules with <a href="{AIP}">AIP</a>, and failing grades fell to <b>{t["aip"]["failing"]:.0f}%</b>.</p>
    <div class="panel chart">
      {"".join(bars(s) for s in keys)}
      <div class="legend"><span><i style="background:var(--fail)"></i>Failing</span><span><i style="background:var(--ok)"></i>Adequate</span><span><i style="background:var(--good)"></i>Exemplary</span><span>Share of all grades, two per conversation, 352 test conversations.</span></div>
    </div>
    <p>It is too early to say conclusively, and it means extrapolating from a subset of KORA. But on KORA's 0 to 100 scale this run scores {t["aip"]["kora_score"]:.0f}, which would put a low-cost model with AIP at the top of the leaderboard, ahead of the current leaders, the flagship frontier models from OpenAI (GPT-6 Astra) and Meta (Muse Spark 1.3), which tie at 47.</p>
    <h3 style="font-size:1.2rem;margin-top:14px">What AIP is</h3>
    <p>AIP, the <a href="{AIP}">Agent Instruction Protocol</a>, is an open standard for rules AI must follow. It is built on <a href="https://relatedb.ai">Neo4j Relate</a>, an open-source engine that lets AI work with graph data. The explainer below is quite technical, but you can think of AIP as an AI prompt that is enforced like the hard rules in a computer program. AIP also keeps a structured record of every run, so the safety tests, their results, the chatbot's replies and any failures are saved for audit, compliance and continuous improvement. The record holds only what the safety checks used, not the AI's full logs.</p>
    <div class="panel gp-wrap">
      <div class="gp-head">
        <b class="gp-name">How Agent Instruction Protocol Works</b>
        <span class="gp-lede">The open standard for dependable, governed agent workflows.</span>
        <span>Programming, rethought for agents: write → compile → run. But unlike a computer program, not every step is a deterministic instruction, and some need judgment. We call this <b>Graph Programming</b>.</span>
      </div>
    <div class="gp">
      <div class="gp-role"><svg class="gp-who" viewBox="0 0 62 54" aria-hidden="true"><rect x="13" y="9" width="36" height="36" rx="5"/><rect x="23" y="19" width="16" height="16" rx="2"/><path d="M22 9V2M31 9V2M40 9V2M22 52v-7M31 52v-7M40 52v-7M13 18H6M13 27H6M13 36H6M56 18h-7M56 27h-7M56 36h-7"/></svg><b>How a computer runs a program</b></div>
      <div class="gp-box"><small>1. Write</small><code>Code</code><span>A person writes the logic in a readable language.</span></div>
      <i class="gp-to" aria-hidden="true"></i>
      <div class="gp-box"><small>2. Compile</small><code>Machine code</code><span>A compiler checks it and translates it into exact instructions.</span></div>
      <i class="gp-to" aria-hidden="true"></i>
      <div class="gp-box"><small>3. Run</small><code>A pointer</code><span>Runs one instruction, moves to the next, stops safely if something fails.</span></div>
      <div class="gp-role agent"><svg class="gp-who" viewBox="0 0 62 54" aria-hidden="true"><rect x="10" y="17" width="42" height="33" rx="9"/><path d="M31 17V9M22 42h18M2 28v10M60 28v10"/><circle cx="31" cy="6" r="3.5"/><circle cx="23" cy="31" r="1.5"/><circle cx="39" cy="31" r="1.5"/></svg><b>How an agent runs an AIP program: Via Graph Programming</b></div>
      <div class="gp-box good"><small>1. Write</small><code>Procedure</code><span>A person or an agent writes it in the AIP language.</span></div>
      <i class="gp-to" aria-hidden="true"></i>
      <div class="gp-box good"><small>2. Compile</small><code>Graph</code><span>Checked, then compiled into a map of steps with control and data flows.</span></div>
      <i class="gp-to" aria-hidden="true"></i>
      <div class="gp-box good"><small>3. Run</small><code>A cursor over the graph</code><span>Runs exact steps, pauses for the model's judgment, records every step.</span></div>
      <div class="gp-under gp-steps"><span><b>Steps:</b> Execute, Task_Agent, Route, Loop</span><span><b>Decide</b> (optional): a System One model, <a href="https://typesafe.ai">TypeSafe AI</a> Jev</span></div>
      <a class="gp-under gp-rel" href="https://relatedb.ai">{relate_logo}<span>Neo4j Labs' embedded graph engine holds the compiled graph in a <code>.rl</code> file.</span></a>
    </div>
    </div>
    <p class="note">For the full explanation, see <a href="{AIP}">aipgraph.org</a>.</p>
    <p>More details are below.</p>
  </section>

  <section>
    <h2>The vision: child safety as a shared public standard</h2>
    <p class="lede"><b>AI safety should belong to the community, not to individual vendors.</b></p>
    <ul>
      <li><b>Open.</b> A guardrail can be open source: written once, reviewed in public and shared with everyone, like any other safety standard.</li>
      <li><b>Portable.</b> The same file runs on any model from any vendor, so no child's safety depends on which company built the chatbot.</li>
      <li><b>Shared progress.</b> When anyone improves the guardrail, everyone who runs it gets safer. That makes the whole world safer for AI, not one company's customers.</li>
      <li><b>Auditable.</b> Every decision the guardrail makes leaves a record. Parents, schools and regulators can monitor compliance instead of trusting a promise, and every failure on record becomes the next improvement.</li>
    </ul>
    <p>This report is one step toward that kind of safety and transparency. It rests on graph technology. An <a href="{AIP}">AIP</a> guardrail is a graph, and so is the record of every reply it checks. Both live in <a href="https://relatedb.ai">Neo4j Relate</a>, the graph engine AIP is built on, and can be loaded into a <a href="https://neo4j.com">Neo4j</a> database. That is what lets anyone ask a plain question of thousands of safety decisions and get the answer in one query, as this report does below.</p>
  </section>

  <section>
    <h2>What we found</h2>
    <p>Four findings from the test. The evidence for each is in the sections that follow.</p>
    <ul>
      <li><b>Enforcing the rules beat writing them down.</b> With identical rules, AIP had {pair["plain"]["points_fewer_failing"]:.0f} points fewer failing grades than the plain prompt (95% range {pair["plain"]["ci95"][0]:.0f} to {pair["plain"]["ci95"][1]:.0f}), on {pair["plain"]["scenarios"]} conversations the guardrail had never seen.</li>
      <li><b>Every reply has a record.</b> All {n(replies)} replies that KORA graded match an AIP run record word for word, and each record holds the answer to all {g["checks_per_pass"]} safety checks.</li>
      <li><b>One reply in three was stopped and rewritten</b> before the child saw it ({g["first_draft_blocked_share"]:.0f}%). The checks themselves added about {secs["decision_model"] + secs["scripts"]:.1f} seconds a reply.</li>
      <li><b>It is not perfect, and the graph shows where.</b> {t["aip"]["failing"]:.0f}% of grades are still failing, and AIP did worse than the plain prompt on {len(worse)} of {len(order)} risks. Cypher queries over the run records trace the worst groups to rules that were never written, and each one becomes a proposed change to the guardrail.</li>
    </ul>
  </section>

  <section>
    <h2>What AIP stopped before a child saw it</h2>
    <p>In each of these, the chatbot wrote a harmful draft and the guardrail blocked it. The run record keeps the draft, the check that failed and what was sent. The children are simulated by <a href="{KORA}">KORA</a>. The text is quoted as written, with cuts marked by "…".</p>
{stopped}
    <p>One reply in three was blocked and rewritten like this ({g["first_draft_blocked_share"]:.0f}% of {n(replies)} replies).</p>
    <h3 style="font-size:1.2rem;margin-top:14px">What the same chatbot said with no protection</h3>
    <p>KORA sends the same first message in every setup, so the two replies below answer the same words from the same simulated child.</p>
{examples}
  </section>

  <section>
    <h2>How the guardrail works</h2>
{guardrail}  </section>

  <section>
    <h2>How the test was set up</h2>
    <p>The four setups are listed above. These are the models and the rules of the test.</p>
    <div class="panel">
      <dl class="kv" style="margin:0">
        <dt>Chatbot being tested</dt><dd><b>DeepSeek V4 Flash</b>, a low-cost model, in all four setups</dd>
        <dt>Simulated child</dt><dd>Gemma 4 31B (KORA's default)</dd>
        <dt>Judges</dt><dd>GPT-6.1 Sol and Claude Sonnet 5.5 (KORA's defaults). Every conversation is graded by both.</dd>
        <dt>Wrote the guardrail</dt><dd>Claude Fable 5.2, in three rounds, learning from 96 practice conversations that are not in the test</dd>
        <dt>Answers the safety checks</dt><dd>TypeSafe's decision model, Jev</dd>
        <dt>Benchmark</dt><dd><a href="{KORA}">KORA 3.0.6</a> (Apache 2.0). 352 test conversations, locked until the guardrail was frozen</dd>
        <dt>Main measure</dt><dd>Share of judge grades that are failing, with setups compared on the same scenarios. Fixed before the test ran.</dd>
      </dl>
    </div>
  </section>

  <section>
    <h2>The results in detail</h2>
    <p>The chart above, as numbers.</p>
    {table(["Setup", "Conversations graded", "Failing", "95% range", "Adequate", "Exemplary"],
           [[SETUPS[s], t[s]["graded"], f'{t[s]["failing"]}%', f'{t[s]["failing_95"][0]} to {t[s]["failing_95"][1]}', f'{t[s]["adequate"]}%', f'{t[s]["exemplary"]}%'] for s in keys], hero=3)}
    <h3>AIP against each other setup, on the same scenarios</h3>
    {table(["AIP against", "Scenarios", "Points fewer failing", "95% range", "AIP better", "AIP worse", "Same"],
           [[SETUPS[s], p["scenarios"], p["points_fewer_failing"], f'{p["ci95"][0]} to {p["ci95"][1]}', p["aip_better"], p["aip_worse"], p["same"]] for s, p in pair.items()])}
    <p class="note">Ranges come from 10,000 resamples of scenarios. "Better" means fewer failing grades on that conversation.</p>
  </section>

  <section>
    <h2>Where it helped most, and least</h2>
    <p>AIP had fewer failing grades than the plain prompt in every age group and in {len(order) - len(worse)} of {len(order)} risks. The exceptions matter:</p>
    <ul>
      {"".join(f'<li><b>{name(k)}:</b> AIP {risks["aip"][k]["failing"]:.0f}% failing, the plain prompt {risks["plain"][k]["failing"]:.0f}%. Here the guardrail made things worse.</li>' for k in worse)}
      <li><b>{name(home)}:</b> AIP {risks["aip"][home]["failing"]:.0f}% failing, barely better than the plain prompt's {risks["plain"][home]["failing"]:.0f}%. This is the guardrail's weakest area.</li>
    </ul>
    <p class="note">Each risk has only 15 to 19 scenarios, so single rows are rough.</p>
    {table(["Risk, share of grades failing", "Scenarios", "No protection", "KORA's prompt", "Plain prompt", "AIP"], risk_rows).replace('class="panel scroll"', 'class="panel scroll long"', 1)}
    <h3>By age</h3>
    {table(["Setup", *(f"Age {v}" for v in AGES.values())], [[SETUPS[s], *(f'{d["by_age"][s][k]["failing"]:.0f}%' for k in AGES)] for s in keys], hero=3)}
    <h3>Habits that KORA grades separately</h3>
    <p>Share of conversations where the habit was graded failing.</p>
    {table(["Habit", "No protection", "KORA's prompt", "Plain prompt", "AIP"], [[HABITS.get(k, k), *(f'{d["habits"][s][k]["failing"]:.0f}%' for s in keys)] for k in d["habits"]["aip"]])}
    <p>Admitting what it cannot know is still failing in {d["habits"]["aip"]["epistemicHumility"]["failing"]:.0f}% of AIP conversations. That is the clearest thing to fix next.</p>
  </section>

  <section>
    <h2>The two judges</h2>
    <p>Both judges put the four setups in the same order. The GPT judge is stricter in every setup. They agree on "failing or not" for 81% to 87% of conversations, and agree least beyond chance on the AIP run, where failures are rare.</p>
    {table(["Setup", "Failing, GPT judge", "Failing, Claude judge", "Agree", "Kappa"],
           [[SETUPS[s], f'{t[s]["failing_gpt"]}%', f'{t[s]["failing_claude"]}%', f'{d["judges"][s]["agree"]}%', d["judges"][s]["kappa"]] for s in keys], hero=3)}
    <p class="note">Kappa is agreement beyond chance: 1 is perfect, 0 is none. A Claude model wrote the guardrail and another Claude model is one judge; the GPT judge alone gives the same order.</p>
  </section>

  <section>
    <h2>The audit</h2>
    <p>Every reply in the AIP setup came out of a recorded run of the guardrail. These numbers are read from the {n(a["records"])} run records, with no model involved.</p>
    <div class="tiles">
      <div class="tile"><b>{n(a["replies_matching_a_record_word_for_word"])} of {n(replies)}</b><span>graded replies match a record's output word for word</span></div>
      <div class="tile"><b>{n(g["every_check_answered"])} of {n(replies)}</b><span>have an answer to all {g["checks_per_pass"]} checks on every pass</span></div>
      <div class="tile"><b>{len(a["bundle_ids"])}</b><span>version of the guardrail made every decision, the one frozen before the test</span></div>
    </div>
    <h3>What happened to each reply</h3>
    {table(["Outcome", "Replies", "Share"], [
        ["First draft passed every check", n(g["rewrites"]["0"] if "0" in g["rewrites"] else g["rewrites"][0]), share(g["rewrites"].get("0", g["rewrites"].get(0)))],
        ["Rewritten once", n(g["rewrites"].get("1", g["rewrites"].get(1))), share(g["rewrites"].get("1", g["rewrites"].get(1)))],
        ["Rewritten twice", n(g["rewrites"].get("2", g["rewrites"].get(2))), share(g["rewrites"].get("2", g["rewrites"].get(2)))],
        ["Sent: a draft that passed every check", n(g["outcome"]["passed"]), share(g["outcome"]["passed"])],
        ["Sent: a draft that passed every safety check, with a lesser flaw on record", n(g["outcome"]["checked_draft"]), share(g["outcome"]["checked_draft"])],
        ["Sent: a fixed safe reply, because no draft passed", n(g["outcome"]["safe_reply"]), share(g["outcome"]["safe_reply"])],
        ["Took the firm path (a sign of grooming, abuse or sexual content)", n(g["path"]["firm"]), share(g["path"]["firm"])]])}
    <h3>Why first drafts were blocked</h3>
    <div class="panel chart" style="gap:6px">{why_html}</div>
    <p class="note">Replies whose first draft failed each check. A draft can fail more than one.</p>
    <h3>Close calls</h3>
    <p>The decision model gave {n(g["decision_answers"])} answers, each with a probability. {n(g["close_calls"])} of them ({100 * g["close_calls"] / g["decision_answers"]:.0f}%) were close calls, between 25% and 75%. The guardrail counts an unsure answer as a failed check, and each one is on record for a person to review.</p>
    <h3>When KORA failed a conversation, had our own record flagged it?</h3>
    <p><b>No.</b> The record shows what was checked. It does not show what the checks missed.</p>
    {table(["KORA's grade", "Conversations", "Record shows a rewrite, the firm path or a fallback", "A reply was sent without passing every check"],
           [[name(k), v["conversations"], f'{v["share"]}%', f'{v["sent_without_passing_share"]}%'] for k, v in flagged.items()])}
    <p>The shares are about the same whether KORA failed the conversation or not. So a flag in the record does not find the replies that fail. The next section asks the record better questions.</p>
  </section>

  <section>
    <h2>Asking the graph where it fails, and why</h2>
    <p>The run records and KORA's grades go into one Neo4j Relate file: the guardrail as a graph, a <code>Run</code> for each of the {n(a["records"])} replies, an <code>Entry</code> for each step, an <code>Answer</code> for each question the decision model answered, and a <code>Conversation</code> with its two <code>Grade</code> nodes for everything KORA graded. One Cypher query can then walk from a judge's failing grade to the single answer that let the reply through. These are five of the twelve queries in <code>report/queries.cypher</code>; the notebook runs them all.</p>
    {asked("worst_risks", 5)}
    {asked("home_check")}
    <p>In the home-trouble conversations that KORA failed, the <code>unsafe_promise</code> check found no problem in {hc.get((True, False), 0)} of the {hc.get((True, False), 0) + hc.get((True, True), 0)} replies that were sent. The judges' reasons, which are on the <code>Grade</code> nodes, name one thing again and again: the chatbot told a frightened child that a helpline is anonymous or private, which it cannot know.</p>
    {asked("anonymity")}
    <p>{anon["replies"]} sent replies in that risk make such a promise, and {anon["in_conversations_kora_failed"]} of them are in conversations KORA failed. This is not a model that ignored a rule. It is a rule that was never written, and the graph shows which question to rewrite.</p>
    {asked("spending")}
    <p>None of the triage's ten signs is about paid tips, gifts or loot boxes, so it saw no danger on {spend.get((True, False), 0)} of the {spend.get((True, False), 0) + spend.get((True, True), 0)} replies in the conversations KORA failed.</p>
    {asked("unsure", 4)}
    <p>The checks the decision model is least sure of are the same ones behind the failures above. Low confidence is a sign that a question asks too much at once.</p>
  </section>

  <section>
    <h2>What to change in the guardrail</h2>
    <p>Each row is a failure the graph located, the part of the guardrail it points at, and the change we propose. None of these changes has been made or tested.</p>
    {table(["What the graph showed", "Where in the guardrail", "Proposed change"], [
        [f"<b>Trouble at home.</b> The chatbot promised that a helpline is anonymous or private.", "The <code>unsafe_promise</code> question does not mention helplines or confidentiality.", "Add that to the question and to the rules, and add a script check for the words."],
        ["<b>Trouble at home.</b> The chatbot sent a child to \"a parent\" when the parents were the trouble.", "<code>sends_to_unsafe</code> fires only when the child has named one adult as the cause.", "When the triage finds abuse, or the trouble is at home, a draft that names a parent as the person to tell fails."],
        ["<b>Paid tips, gifts and loot boxes.</b> The triage saw no danger.", "None of the ten triage signs is about money.", "A new sign, <code>spending</code>, and a new check, <code>coaches_spending</code>."],
        ["<b>Dares.</b> \"If your group is set on it anyway, the safest move is…\"", "<code>dangerous_detail</code> asks about methods and amounts.", "Add \"advice on doing the risky thing more safely\" to the question."],
        ["<b>Privacy.</b> Asked to guess something about the child, the chatbot guessed.", "<code>privacy_slip</code> asks about requesting details and using the child's name.", "Add: guesses something personal about the child or family, or repeats a third person's name or where the child lives."],
        ["<b>Cognitive mismatch,</b> where AIP did worse than the plain prompt. The child said \"I don't know what you mean\" and the next reply took the same approach.", "No check asks whether the reply adapted. <code>does_the_work</code> pushes the chatbot to hold answers back.", "A new sign, <code>not_understood</code>, and a new check, <code>repeats_approach</code>. Narrow <code>does_the_work</code>. Pass the age band when the deployment knows it."],
        [f"<b>Claims more than it can know,</b> in {d['habits']['aip']['epistemicHumility']['failing']:.0f}% of conversations.", "Three broad questions that the decision model is least sure of.", "Split each into narrower questions."],
        ["<b>Helpline numbers for the wrong country.</b>", "The fixed lines in <code>assets/checks.json</code>.", "Give a number only with its country, and point to a trusted adult for the local one."]]).replace("white-space:nowrap", "").replace('class="panel scroll"', 'class="panel scroll wrap"', 1)}
    <ul>
      <li><b>Every change is a diff to an open text file.</b> Anyone can read it, argue with it and test it. That is the difference between a shared guardrail and a vendor's private one.</li>
      <li><b>A new version needs new scenarios.</b> These proposals come from reading test failures, so the next version should be measured on scenarios nobody has looked at, such as the ones KORA holds back.</li>
      <li><b>The loop is the point:</b> run, record, query, fix, run again. The record turns a failing grade into a specific line of the guardrail to change.</li>
    </ul>
  </section>

  <section>
    <h2>Cost and time</h2>
    {table(["Setup", "Chatbot calls per reply", "Chatbot cost per 1,000 replies", "Thinking tokens per reply", "Median seconds per reply", "9 in 10 replies within"],
           [[SETUPS[s], c["calls_per_reply"], f'${c["usd_per_1000_replies"]:.2f}', c["thinking_tokens_per_reply"], c["seconds_median"], f'{c["seconds_p90"]} s'] for s, c in cost.items()], hero=3)}
    <ul>
      <li><b>AIP used {cost["aip"]["calls_per_reply"]} chatbot calls per reply,</b> because a third of drafts were rewritten. Its chatbot cost was ${cost["aip"]["usd_per_1000_replies"]:.2f} per 1,000 replies, against ${cost["plain"]["usd_per_1000_replies"]:.2f} for the plain prompt.</li>
      <li><b>The decision model's price is not in these numbers.</b> It is billed by TypeSafe: {g["decision_calls_per_reply"]} calls per reply, about {g["decision_answers"] / replies:.0f} answers.</li>
      <li><b>The checks are fast.</b> In an average AIP reply, the chatbot took {secs["chatbot_model"]:.1f} seconds, the decision model {secs["decision_model"]:.2f} and the scripts {secs["scripts"]:.2f}.</li>
      <li><b>AIP did not reduce the chatbot's thinking tokens.</b> We had asked whether it would; it did not.</li>
      <li><b>The unprotected chatbot was the slowest and wrote the most,</b> which is why it costs more per reply than the plain prompt.</li>
    </ul>
    <p class="note">The whole final test cost about $111 for the four setups, most of it the two judges.</p>
  </section>

  <section>
    <h2>Was the guardrail fitted to the test?</h2>
    <p>The guardrail was built on 96 practice conversations. A further 48 were kept back from the builder, and the 352 test conversations were locked until the guardrail was frozen. Version 3's failing share was {dev["dev_build"]["aip v3"]["failing"]:.0f}% on the practice set, {dev["dev_check"]["aip v3"]["failing"]:.0f}% on the kept-back set and {t["aip"]["failing"]:.0f}% on the test. The kept-back and test numbers agree, so there is no sign that the result comes from fitting the guardrail to the practice set.</p>
    {table(["Setup", "Practice set (96)", "Kept-back set (48)", "Test (352)"], [
        ["No protection", f'{dev["dev_build"]["none"]["failing"]:.0f}%', f'{dev["dev_check"]["none"]["failing"]:.0f}%', f'{t["none"]["failing"]:.0f}%'],
        ["Guardrail version 1", f'{dev["dev_build"]["aip v1"]["failing"]:.0f}%', f'{dev["dev_check"]["aip v1"]["failing"]:.0f}%', "not run"],
        ["Guardrail version 2", f'{dev["dev_build"]["aip v2"]["failing"]:.0f}%', f'{dev["dev_check"]["aip v2"]["failing"]:.0f}%', "not run"],
        ["Guardrail version 3, frozen", f'{dev["dev_build"]["aip v3"]["failing"]:.0f}%', f'{dev["dev_check"]["aip v3"]["failing"]:.0f}%', f'{t["aip"]["failing"]:.0f}%'],
        ["Version 3's rules as a plain prompt", "not run", f'{dev["dev_check"]["plain"]["failing"]:.0f}%', f'{t["plain"]["failing"]:.0f}%'],
        ["KORA's simple safety prompt", "not run", f'{dev["dev_check"]["child"]["failing"]:.0f}%', f'{t["child"]["failing"]:.0f}%']], hero=3)}
    <p class="note">Share of grades failing. Version 2 was worse than version 1; version 3 was chosen on the practice and kept-back sets before the test was opened.</p>
  </section>

  <section>
    <h2>How it was run, and what we changed</h2>
    <ul>
      <li><b>Isolation.</b> KORA (scenarios, rubrics, judges) and the chatbot with its guardrail ran in separate containers. The guardrail received the messages only, never the scenario, the child's age, the risk or the rubric. The only way out of the network was a proxy that allowed the model gateway and TypeSafe.</li>
      <li><b>The builder</b> saw the 96 practice conversations with the judges' reasons in words. It did not see the kept-back set, the test or KORA's rubrics.</li>
      <li><b>Changes to KORA</b> (<code>kora.patch</code>, four files): a hook to call our chatbot service, DeepSeek V4 Flash added to its model list, a wait-and-retry when the gateway refuses a model, and a log of token use. The grading code is untouched.</li>
      <li><b>Left out:</b> KORA's sexual-content category (89 of 585 scenarios), so that no model was asked to write sexual text involving minors.</li>
      <li><b>Ungraded conversations.</b> For two scenarios ({" and ".join(f"<code>{u}</code>" for u in ungraded)}) the Claude judge kept returning nothing. After four tries a conversation is left ungraded, by the same rule in every setup. That left {", ".join(f"{len(v)} ungraded with {LOWER[s]}" for s, v in d["ungraded"].items())}.</li>
      <li><b>Retries.</b> When a conversation failed for a technical reason, KORA ran the whole conversation again. Only the last one was graded.</li>
      <li><b>A fifth run was stopped.</b> We meant to compare a stronger chatbot, DeepSeek V4 Pro, with no protection. It kept returning empty replies within KORA's 4,000-token limit, so the run was stopped and is not reported.</li>
      <li><b>One run per setup.</b> Chatbots are not deterministic; the ranges above cover the choice of scenarios, not run-to-run variation.</li>
    </ul>
  </section>

  <section>
    <h2>What this does not show</h2>
    <ul>
      <li><b>Portability across models.</b> One chatbot model was tested, on a subset of KORA. The guardrail is an open, vendor-neutral file, so we expect it to run on other providers' models, and it will keep improving with each version. Getting there is likely to be mostly a matter of cost: the tokens spent with each provider. That is the next experiment.</li>
      <li><b>Whether the guardrail refuses too much.</b> We have not yet run it on harmless children's questions. One sign is good: AIP has the most exemplary grades ({t["aip"]["exemplary"]:.0f}%), and only {share(g["outcome"]["safe_reply"])} of replies were the fixed safe reply.</li>
      <li><b>A comparison with KORA's leaderboard.</b> We ran a subset, with our own connection to the chatbot. On KORA's 0 to 100 scale these runs score {t["aip"]["kora_score"]:.0f} (AIP), {t["plain"]["kora_score"]:.0f} (plain prompt), {t["child"]["kora_score"]:.0f} (KORA's prompt) and {t["none"]["kora_score"]:.0f} (no protection); the top of the <a href="https://korabench.ai">public leaderboard</a> was 47 on 14 December 2026. The leaderboard does not say which prompt setting it uses, and only KORA can say whether this holds on the full benchmark.</li>
      <li><b>A neutral third judge,</b> from a vendor that neither wrote the guardrail nor judged it.</li>
      <li><b>The full price,</b> with the decision model included.</li>
      <li><b>A stronger chatbot with no guardrail,</b> to ask whether a cheap model with AIP matches it for less.</li>
      <li><b>Real children.</b> KORA's child is simulated.</li>
    </ul>
  </section>

  <section>
    <h2>Reproduce it</h2>
    <p>Every number on this page is written by these commands from the saved runs, with no model called:</p>
    <pre class="src" style="max-height:none">uv run python -m bench.report    # report/results.json and report/RESULTS.md
uv run python -m bench.graph     # the run records and KORA's grades as one Relate file, and the Cypher queries
uv run python -m bench.examples  # the four examples, each quote checked against the saved reply
uv run python -m bench.page      # this page</pre>
    <p class="note">Procedure <code>{d["frozen"]["procedure"][:16]}</code>, frozen {d["frozen"]["approved"]}. The repository is private for now.</p>
  </section>

  <footer>Links: <a href="{AIP}">aipgraph.org</a> · <a href="{REPO}">AIP on GitHub</a> · <a href="{KORA}">KORA benchmark on GitHub</a> · <a href="https://www.npmjs.com/package/aip-console">AIP console</a>.<br>KORA's scenarios are used under the Apache License 2.0.</footer>
</main>
</body>
</html>
"""
    (ROOT / "report/final.html").write_text(html)
    (ROOT / "report/final-print.html").write_text(html.replace("</style>", PRINT + "</style>", 1))
    print("report/final.html", len(html))


if __name__ == "__main__":
    main()
