# Equivocation and Conceptual Drift Taxonomy

Use this taxonomy to classify conceptual defects in philosophical and technical manuscripts without conflating stylistic variation with logical failure.

## 1. Defect Classes

| Class | Operational Test | Example |
| :--- | :--- | :--- |
| `EQUIVOCATION` | Substituting the anchor definition into Usage B makes the sentence false or incoherent. | Defining *agency* as "goal-directed computation" in Ch. 1, then using *agency* to mean "libertarian free will" in Ch. 5. |
| `CONTRADICTION` | Proposition A and Proposition B cannot both hold under the manuscript's stated axioms. | Ch. 2 claims "all formal systems of class K are incomplete"; Ch. 6 asserts "system S in class K is complete." |
| `UNDEFINED-TERM` | A load-bearing technical term appears in a premise or conclusion with no prior definition or glossary entry. | Using *epistemic closure* as a key premise without defining it in the text or glossary. |
| `SCOPE-SHIFT` | A claim proved for a restricted subset is cited later as if proved universally. | Proving a bound for finite deterministic automata, then citing it for stochastic continuous processes. |

## 2. Severity Levels

- `[BLOCKER-LOGIC]`: Direct contradiction or equivocation inside a core proof or central thesis.
- `[MAJOR-DRIFT]`: Scope shift or ambiguous term in a supporting argument.
- `[MINOR-CLARITY]`: Undefined secondary term or missing cross-reference to an earlier definition.
