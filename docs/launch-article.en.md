# When AI Starts Acting, Who Owns the Direction?

## Introducing Commander Agent 1.0

> **Models answer. Commanders judge.**
> The goal is not to make AI more confident, but to make it easier to argue with.
>
> 中文版: [当 AI 开始行动，谁来负责指路？](https://github.com/hongyucai/commander-agent/blob/main/docs/launch-article.zh.md)

---

## 1. The 2026 inflection: execution is no longer scarce

AI is moving from *answering* to *acting*. Agents write code, browse, create
content, run workflows, and operate software.

But when the cost of action approaches zero, the cost of **judgment** goes up.
If an agent can launch ten campaigns, change twenty APIs, or generate a hundred
pieces of content in an hour, the scarce question is no longer "can we do it?".
It is:

- Should we do it now?
- Which thing first, and how far?
- Which evidence counts, and what is the counter-evidence?
- When must we stop?
- After the outcome, which belief should change?

Most AI systems still stop at answering. Organizations do not lack more
answers. They lack a role that owns the **direction**.

That role is a commander.

## 2. Why smarter experts still do not give direction

Teams already have dashboards, expert analysis, project trackers, and
automation. They are good at going deep on one thing. They rarely answer:
*across all these things, what should we do first?*

AI and humans also share structural biases:

- **Frozen AI knowledge**: training cutoffs, average answers, sycophancy.
- **One-sided humans**: incentives, emotion, and information bubbles.
- **No owner of direction**: many reports, but no one accountable for "what now
  and when do we stop?"

A commander is not another expert. It is a **meta-cognitive layer**: it decides
which expert to consult, which evidence matters, under what conditions to
proceed, and when to stop.

## 3. Not a chatbot, not an autopilot

| Role | Question | Typical form |
|---|---|---|
| Responder | "What is it? How?" | Chat, search, knowledge base |
| Analyst | "Why? How big?" | BI, expert analysis, forecasting |
| Executor | "Build it" | Coding agents, workflow automation |
| **Commander** | **"What now? When to stop?"** | **Commander Agent** |

A commander sits **above expert analysis, before execution, inside review**. It
does not output a report. It outputs a **direction card**:

- verdict: go / conditional / no-go / hold, with confidence;
- thesis, antithesis, synthesis, principal contradiction;
- at least three options with cost, reversibility, and score;
- guardrails, leading indicators, kill criteria;
- next actions with owners and deadlines;
- strongest dissent, unknowns, and who must sign.

**The goal is not to make AI more confident. It is to make AI more falsifiable.**

## 4. Four design choices that make it a judgment system

### Evidence and judgment are separate

Every signal carries source, timestamp, reliability, and direction. A signal
without provenance does not vote. This is the foundation against hallucination:
evidence first, conclusion second.

### A mandatory contrarian

The kernel asks business, customer, technical, risk, operations, and a
mandatory contrarian lens. When all evidence points one way, it does not become
more certain; it reports:

> "Evidence is one-sided; no counter-evidence found. This may be a compass, or
> it may be an echo chamber."

### Falsifiability and stop lines

Every direction needs leading indicators, thresholds, and kill criteria. A
recommendation without a stop line is a wish, not a judgment.

Example:

> Under "CAC ≤ 1.1× target for 14 days", run a small reversible test. If
> "CAC > 1.3× target", stop immediately and do not spend more on explanations.

### A belief ledger that changes its mind

Knowledge is stored as revisable beliefs: confidence, evidence for and
against, revision history. After an outcome:

- success raises confidence;
- failure lowers confidence, with a record of from/to and why;
- stale beliefs go to a review queue instead of remaining truth.

An agent that summarizes but never revises becomes more stubborn over time.

## 5. The direction card: a new interface for the agent era

We are used to two interfaces: reports for humans and APIs for machines.

A direction card is a third thing: **readable by humans, callable by agents,
auditable by reviewers**.

- Humans: one page, ready for a meeting.
- Agents: structured JSON, ready for task decomposition and checkpoints.
- Auditors: every conclusion traces to sources, dissent, thresholds, and
  review dates.

When multiple agents collaborate, what they need to hand off is often not a
paragraph of natural language, but:

> **a conditional direction + a testable stop line + a revisable belief.**

Commander Agent makes this the core artifact.

## 6. Why open source now

Judgment inside organizations should not be a black-box subscription.

Commander Agent 1.0 is MIT-licensed because:

- **Auditable**: evidence, weights, thresholds, and confidence live in code and
  ledgers, not hidden in a prompt.
- **Local-first**: works offline; no LLM key required; data stays with you.
- **Composable**: one kernel exposed through CLI, MCP, a DSH plugin, and a
  Python API.
- **Extensible**: a new domain is a YAML file, not a kernel change.
- **Replaceable**: built-in zero-dependency graph runtime; LangGraph adapter
  available. No framework lock-in.
- **Debatable**: six domain packs, confidence formulas, and hard-stop rules can
  be challenged and improved by the community.

Version 1.0 includes:

- six domain packs: project, market, media, data, software, hardware;
- cognitive loop: `sense → frame → diverge → dialectic → decide → guard → act →
  learn`;
- signal, belief, direction, push, and outcome ledgers;
- proactive pushes with dedupe, quiet hours, caps, and webhook delivery;
- a human gate for irreversible actions and hard stops for compliance, legal,
  privacy, security, and certification findings;
- LangGraph adapter, MCP server, DSH plugin;
- offline tests and a six-domain demo.

## 7. What comes next

Version 1.0 is a starting point. Three directions matter most:

### From one judgment to continuous guidance

Agents should not wait to be asked. A commander should appear when indicators
cross a stop line, evidence conflicts intensify, a high-confidence belief goes
stale, or a decision needs a signature.

Proactive, but not noisy. That is the difference between a commander and a
notification bot.

### From one commander to shared belief ledgers

Sales has a commander. Delivery has a commander. Supply chain has a commander.

They can share a belief ledger: one market judgment means the same thing in
sales and delivery; counter-evidence travels across domains; organizational
memory stops living in chat threads.

### From reports to a transferable judgment protocol

A direction card can be handed to an execution agent for decomposition, and to
an audit agent for review.

The future needs a protocol that transfers not answers but **directions,
conditions, stop lines, and evidence**.

Commander Agent is an open-source reference implementation of that idea.

## 8. Who is it for?

- founders and project owners choosing among competing directions;
- growth teams deciding whether to increase or cut spend;
- content teams trading off reach and trust;
- data teams deciding whether a dataset is worth collecting;
- software and hardware teams choosing between a small loop and scale;
- anyone who has to own the word "no".

It is not for situations with no evidence: it returns `hold` instead of
guessing. It does not sign for you. It does not guarantee the right answer; it
guarantees a traceable, falsifiable process.

## 9. Try it

```bash
git clone https://github.com/hongyucai/commander-agent.git
cd commander-agent

python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"

python -m commander demo --scenario all --no-push
```

Feed it example signals:

```bash
mkdir -p state/commander/feeds
cp examples/signals-market.jsonl state/commander/feeds/
python -m commander tick --profile market \
  --question "Should we increase short-video acquisition budget this quarter?" \
  --no-push
```

Or use it from DSH / Claude / Cursor via MCP:

```bash
python -m commander mcp
```

Repository: **https://github.com/hongyucai/commander-agent**

Contributions welcome: star it, open issues, contribute a domain pack, or
challenge its confidence and stop lines with a real decision.

## Closing

AI will keep getting better at answering, executing, and collaborating. The
next step for organizations is not more autonomy. It is making action more
**judgeable**.

The divide between agents will not be who is smarter. It will be who is more
willing to be contradicted, better at setting conditions under uncertainty, and
more likely to change its mind after an outcome.

Models answer. Commanders judge.

The end state is not a more confident AI. It is a more auditable judgment
system.

---

*Commander Agent 1.0 · MIT License · https://github.com/hongyucai/commander-agent*
