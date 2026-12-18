# Mathematical notes for the debrief

## 1. A binary state observed at different times

Let X=1 mean one site accepts one precise plan. Use a separate chain for new intake. Suppose its transition hazards from 0 to 1 and 1 to 0 are a and b. Over a small interval dt, the inflow into 1 is a(1−p) dt and outflow is bp dt. The probability therefore follows

    dp/dt = a − (a+b)p
    π = a/(a+b)
    p(t+Δ) = π + [p(t)−π] exp[−(a+b)Δ]
    h = ln(2)/(a+b)

This is a first-order relaxation to a baseline, with a distinct time constant for each fact, rather than exponential decay of truth to zero. The half-life halves the gap to baseline. It is not the median lifetime of a listing. The model implies a stationary binary process. A source can observe a true fact that later changes.

For report y, let L1=P(y|X=1), L0=P(y|X=0). On an affirmative report, these are sensitivity and one minus specificity. On a negative, they are one minus sensitivity and specificity. Propagate to the report time, then apply Bayes

    p⁺ = p⁻ L1 / [p⁻ L1 + (1−p⁻) L0].

Example with the assumed prior 0.55 and an affirmative office report (0.96 sensitivity and specificity). The immediate estimate is 0.9670. With no further evidence and after one half-life it is 0.7585, then 0.6542 after two. Conflicting evidence is processed at the time it was collected. Policy may separately withhold a lead regardless of probability.

The reference simulator samples backwards from today. This is valid under the assumed stationary two-state chain because π₀a = π₁b (detailed balance). It draws a new Bernoulli(π) state with probability 1−exp[−(a+b)Δ], otherwise retaining the previous state. Conditional on latent states, the original feed observations are independent in the reference case. These assumptions favor this model family. Hidden mirrors, shared errors, a shock, changed hazards and coupled site facts specifically violate them.

A single report's expected reduction in variance for today's state is proportional, for a fixed fact and prior, to

    2^(−2Δ/h) (sensitivity + specificity − 1)² / [P(y=1) P(y=0)].

This follows by the law of total variance, propagating both updated values to today. "Best single" uses that quantity to select one source without seeing its answer. This gives a more demanding benchmark than treating all latest labels as equally credible.

## 2. Decide what to do, then decide what to ask

In the prototype, the joint site estimate q is the product of the plan and intake marginals. The general identity is P(plan) × P(intake | plan). A plan-specific intake restriction violates the product approximation. In that case key the intake report to the plan and estimate the conditional directly. Do not use the synthetic product to claim confirmed coverage.

For known plan and priority, the expected score of a supported site is

    S = qB − (1−q)F.

B is benefit on success and F is the magnitude of the failure penalty. Abstaining is worth zero. The break-even posterior is F/(B+F). With F=60 and B in [40,100], this varies from 0.375 to 0.60. This is a decision threshold for which lead to check. It is far too weak to certify coverage. If no site passes the policy, choosing zero is always allowed.

Unknown family information is marginalized over the plan and priority product prior. A site is admissible provisionally only if it passes the support rules under every remaining plan. A revealed answer can relax that restriction. Strictly, this policy's EVSI includes the value of expanding the allowed action set as well as updating beliefs. The ungated ablation removes this effect.

Define V(k) as the best attainable score given evidence k and G(Q) as the expected change following a question.

    V(k) = max over admissible i of E[S_i | k]
    G(Q) = r_Q × (sum over replies y of P(y | k, answered) V(k,y) − V(k))

Here r_Q is answer probability. In the model, "unsure" is uninformative, leaves the original choice available, and still incurs cost. Ask only when the best G(Q) exceeds that cost. The two-step dynamic program adds the optimal positive net gain on the one remaining question after every response including refusal. It is exact for this two-bit family model, with no repeated questions. The one-step rule can miss complementary questions. The test suite includes a counterexample.

### Why the simple switch rule can save questions

Suppose both possible plan answers produce the same maximizing site j (including abstention). That site must belong to both action sets. For any site feasible under both plans, each conditional expected score is at most the corresponding conditional score of j. Multiply the two inequalities by their plan probabilities and add. Site j also wins provisionally. The same argument applies to each successive position on an identical ordered list. Stable tie-breaking and exhaustive answer support matter.

This guarantees immediate decision equivalence to asking for the plan when the branches agree. It does not determine the best question, guarantee a correct lead, preserve a different list, or value future reuse of a stored answer. If the plan catalog may omit the true plan, require explicit disambiguation before saying anything plan-specific. An "other" reply must never be coerced to the nearest known plan.

### A small counterexample for entropy

Suppose a question has two equally likely answers that produce no change in the optimal action or expected score. Its entropy is one bit and its decision value is zero. A less balanced question with probabilities 0.8 and 0.2 might give site scores (80, 0) in one branch and (0, 80) in the other. The best prior score is 64. With an answer it is 80, so the gain is 16 even though answer entropy is only 0.722 bits. A refusal rate of 20% reduces that gain to 12.8 before cost. The entropy benchmark in the experiment targets uncertainty about family fields, not the optimal action.

## 3. What could overturn the result?

- The parent might value avoiding a wrong call much more than answering a question. Re-score the paired cases or rerun with different failure and prompt costs. This study measures prompts and simulated outcomes, not human effort.
- Two clinics may share a scheduling desk and plans may share a network. Independent draws can overstate the benefit of several backup choices. Evaluate correlated sites before making a reliability claim about a whole list.
- A directory may preferentially omit offices that reject a plan. Missingness carries information in that case. The engine treats missing as neutral, which was stress-tested by preferentially hiding negative labels.
- A family may already know their exact plan or be unable to find it, and that failure may be informative. Unknown-answer handling is a simplification. No policy here infers a carrier from a transcript.
- Compare independent verification against a feed with the same upstream data. The latter may add zero information at any displayed confidence. A real office check needs consent, cost, delay and response models outside this matching prototype.

See Compass-research.pdf for the references and README.md for the experimental protocol and table dictionary.
