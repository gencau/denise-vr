# Tasks

Codex owns the standalone classifier and its tests under `denise-nlu/` in
this project. Work offline. Leave the owner's `denise-brain` and the v1
listener, fixtures and decisions unchanged.

## 1. Define the input and labels

- [x] 1.1 Set up an independent Python 3.12 training project with locked dependencies and documented offline preparation. Verify its pytest suite starts without the brain, microphone or robot.
- [x] 1.2 Publish synthetic candidate fixtures and labeling guidance. Test byte offsets, nested aliases, negation, quoted mentions, polite requests, genuine questions, extra clauses, invalid spans and UTF-8 boundaries against the scoring contract.
- [x] 1.3 Create an offline replay set with separate baseline decisions and semantic labels. Verify invalid, ambiguous and multiple matches bypass validation and discovery. Check that only eligible zero-hit examples reach vocabulary review.

## 2. Evaluate the Python reference

- [x] 2.1 Implement full, masked and combined TF-IDF features. Test contractions, short words, question marks, exact span replacement, marker collisions, unseen tokens and all-unknown input. Document feature identities and normalization.
- [x] 2.2 Fit reproducible binary logistic regression models. Verify group, session and held-out command separation and training-only vocabulary fitting. Check signed feature contributions reconstruct the linear score.
- [x] 2.3 Compare simulated policies with the exact baseline using frozen validation thresholds. Test false accepts, misses including zero hits, vetoes, abstentions, failures and missing denominators on hand-scored cases. Verify failed validation never enters discovery.
- [x] 2.4 Document private data opt-in, storage, deletion and aggregate reporting. Verify default runs use only synthetic data and leave no private text or learned household vocabulary in tracked outputs.

## 3. Provide native C++17 inference

- [x] 3.1 Export and document a versioned model and reference vectors. Test round trips and rejection of unknown schemas, corrupt dimensions, duplicate features, oversized inputs and nonfinite parameters.
- [x] 3.2 Build a standalone CMake library with a public scoring interface and a small consumer test. Verify loading once and scoring repeated requests without Python, the brain or a network connection. Cover invalid model state and invalid inputs in CTest.
- [x] 3.3 Compare native feature indices, weights, linear scores and probabilities to the Python fixtures. Enforce the documented tolerance and identical threshold decisions, including boundary cases. Document independent build and linking instructions for the owner.

## 4. Verify the complete offline experiment

- [x] 4.1 Run the Python and native suites on prepared Macs and check the v1 fixture hashes. Report model bytes, load time, peak memory and median/p95 latency with host details. Record ARM64 Linux results or the specific remaining portability gap.
- [x] 4.2 Deliver an aggregate comparison by representation and intent with false accepts, misses, coverage and limitations. Verify that no evaluation altered decisions or aliases and that incomplete evidence cannot enable live enforcement.

## Workflow follow-up

- The owner connects the optional scorer to the brain when ready. Compare scores in observation mode before deciding whether to propose a separate policy change.
- Plan discovery separately after reviewing enough eligible misses. Keep suggestions observational and require explicit owner review and replay before adopting any alias.
- Review board compatibility separately before considering hardware tests.
