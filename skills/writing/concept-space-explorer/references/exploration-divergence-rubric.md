# Exploration Divergence Rubric

Operational checks for building a fork map that produces sharp questions rather
than a laundry list of vocabulary.

## Contents

- 1. Sense Distinctness (Substitution Test)
- 2. Axes of Disagreement
- 3. Steelman Requirement
- 4. Building Differential Intuition Pumps
- 5. Limit Cases, Inversions, and Analogies
- 6. Provenance and Source Hygiene
- 7. Fork Quality and Budget Discipline

## 1. Sense Distinctness (Substitution Test)

Two senses of a term are distinct only if swapping them changes the verdict on at
least one concrete case.

1. Pick a test case where one sense says yes and the other says no.
2. Record that case under `In:` for the first sense and `Out:` for the second.
3. If every case you can construct returns the same verdict under both senses,
   merge them into one entry. Synonyms are not senses.

Good axis examples for a word like "freedom":
- Absence of external coercion vs. capacity to execute chosen plans (coerced
  choice vs. addicted choice give opposite answers).
- Legal non-interference vs. psychological non-dependence (legal permission vs.
  compulsive craving give opposite answers).

## 2. Axes of Disagreement

A productive position map varies along explicit dimensions rather than listing
names. Common axes:

- **Definition axis**: what the central term picks out in the world.
- **Value-priority axis**: which good wins when two goods conflict.
- **Scope axis**: whom or what the principle covers (persons, future persons,
  non-human animals, institutions, ourselves).
- **Mechanism axis**: what causes the phenomenon or makes a practice work.
- **Justification axis**: what makes a claim count as true (intuition, reasons,
  consequences, coherence, tradition).

Include at least one `[ASSUMPTION-DENIER]` position that rejects something both
the seed and common sense treat as settled. Example: if the seed asks how to
balance duty and desire, an assumption-denier asks whether "desire" is a unitary
thing that can be weighed at all.

## 3. Steelman Requirement

Every position family must survive a two-line defense from its strongest advocate:
what problem it solves that rival families handle badly, and what evidence or
experience makes it plausible. If a family can only be stated by mocking it,
rewrite it or cut it.

## 4. Building Differential Intuition Pumps

A good pump is an instrument, not a story. Check four properties:

1. **Split target named**: It forces two specific senses (`T1` vs `T2`) or
   families (`P1` vs `P2`) apart.
2. **Minimal variation**: Cases compared differ on one morally or conceptually
   relevant parameter at a time. If you change three things at once, you cannot
   tell which feature drove the author's answer.
3. **Neutral surface wording**: Avoid emotive adjectives that smuggle a verdict
   (prefer "an offer of 50,000 units of currency" over "a tempting bribe"; prefer
   "a person confined in a room" over "a prison cell" unless confinement is the
   tested feature).
4. **Two-sided verdicts stated**: Write the verdict each sense predicts *before*
   asking the author. If both senses predict the same verdict, the pump tests
   nothing — redesign it.

Differential questions ask for the principle, not only the verdict:
- Weak: "Would you push the switch?"
- Strong: "You approved switching in Case A but refuse here; the only difference
  is that here you choose who is placed on the track — which difference carries
  the moral weight for you?"

## 5. Limit Cases, Inversions, and Analogies

- **Scope limit**: smallest unit (one individual, one hour) and largest unit (all
  future generations, all institutions) where the claim still holds.
- **Polarity inversion**: find one real case where the exact opposite of the seed
  is the wiser principle.
- **Stake inversion**: test the same principle for a trivial preference and for
  an irreversible harm.

For analogies, `Maps:` names the structural relation (feedback delay, threshold
saturation, network externality) and `Breaks Down Where:` names the first point
where the source domain's behavior misleads about the target concept. An analogy
whose `Breaks Down Where` is "none" or "everywhere it holds" fails the verifier.

## 6. Provenance and Source Hygiene

- `[AUTHOR-SEED]`: directly stated or entailed by the author's quoted seed.
- `[EXPLORER-CONSTRUCTION]`: derived by logical transformation (negation,
  boundary shift, formalization) of the seed, not claimed as anyone's doctrine.
- `[FOIL]`: a position associated with an external school or thinker from model
  knowledge, offered for contrast only. Add `[UNVERIFIED-ATTRIBUTION]` if the
  exact association was not checked against a text.
- `[EXTERNAL-SOURCE]`: only allowed in `web-sourced` mode, and only when paired
  with a real retrieved locator (`Locator: <url or bibliographic reference>`).

Never attribute a position to the author in the fork map. The author's only
words in the map are the verbatim `Seed:` and unedited notes they supplied.

## 7. Fork Quality and Budget Discipline

A fork belongs in `## Fork Ledger` when an answer to it would change which claims
the author can later defend. Set `Load-bearing: yes` when at least two downstream
chapters or arguments depend on it; use `Load-bearing: no` for local examples or
illustrative flourishes.

Stop expanding and hand over for interrogation when either budget caps are
reached or every new candidate fork reduces to an existing `F-` entry.
