**08_selection_to_retention**

Display-set flow into final original-letter retention categories. Four selected sets contribute two insertions each; fates are aggregated within each set so flow counts conserve sets.

**09_retention_survival**

Right-censored Kaplan-Meier probability of no original Latin-letter deletion since insertion; 1,000 writer-cluster bootstrap intervals. Not semantic retention.

**10_fixed_window_edits**

Outcomes after 60 seconds among insertions with sufficient follow-up. Tracked edit captures original-letter deletion or a user insertion inside the original span, not every punctuation edit.

**11_candidate_position**

Selection shares and selection per exposed position in 4,350 eligible sets. Later positions are not available in every set; order was not randomized.

**12_within_set_choice**

Conditional-logistic odds ratios with writer-cluster robust intervals, controlling displayed position. Continuous predictors per 1 SD, binary predictors present vs absent; bootstrap percentile intervals are in the table.

**13_choice_prediction**

Top-1 accuracy on held-out writers within already-chosen sets. Uniform baseline is mean(1/K). Values cannot be compared directly with any-selection AUROC.

**14_paired_stage_robustness**

Pooled, paired-writer and paired-session contrasts use different denominators/weights. All estimate Late minus Early, with writer-cluster bootstrap intervals; no causal claim.

**15_language_marker_retention**

Exact source-identity span and word-boundary retention in the same 60-second eligible cohort. Marker observations cluster within writer; no independent human rhetorical annotation.