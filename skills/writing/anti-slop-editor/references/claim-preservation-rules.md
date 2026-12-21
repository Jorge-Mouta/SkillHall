# Claim-preserving editorial cleanup

## Decision checklist

- **Remove** a phrase only when the neighboring proposition stands on its own and the phrase contributes no distinct premise, constraint, attribution, or uncertainty.
- **Retain** negation, modality, quantifiers, comparatives, conditional clauses, endpoints, units, time windows, source anchors and protected terms. A weaker or stronger claim is a change in meaning, even if a number survives.
- **Retain** repeated wording when repetitions distinguish different entities, cases, or time periods. A repeated conclusion may be deleted only when all its distinct information remains.
- **Repair locally** after deletion, such as adjusting capitalization or a comma. Preserve the author's voice and avoid an unrelated style rewrite.
- **Unclear** means an edit is withheld with the exact original wording and a short reason.

## Checker's boundary

The checker compares literal span counts and the ordered numeric lexeme sequence. An optional exact-repetition record permits removal of later verbatim copies of a complete sentence while retaining one identical copy and comparing all remaining protected spans and numbers. It does not decide whether repetitions are redundant in context; that judgment must appear in the edit log. The editor must supply protected spans identified from the original, including units or source references that numeric checks alone cannot protect. The checker cannot recognize paraphrased claims, missing logical relationships or whether the protection list covers every assertion. A separate semantic comparison remains mandatory.
