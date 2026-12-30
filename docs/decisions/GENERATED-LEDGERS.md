# Compare the engines on generated ledgers

## Context

The hand fixtures check the cases I thought of, against answers I computed on paper. Each one costs an hour of arithmetic, so there are about forty. A bug that needs two rules at once, such as a half-cent lot after a sale, or a withdrawal before a later e-Transfer, only shows up if someone thinks to write that case. A second engine run only on the same fixtures proves nothing new: both engines already match those answers.

## Decision

Java is checked against a second engine, the Python verifier, on ledgers Hypothesis draws. A different model wrote the verifier from `spec/ANALYTICS.md` alone, and it never sees the Java code or a Java diff. Its money is `fractions.Fraction`, built from the CSV's text.

The harness writes each ledger as a case folder, in the same format as a fixture, and runs both engines on it. Java reads a whole folder of cases in one JVM start. Every field of the two reports must be equal. Errors and warnings are compared by code and fields, never by wording. Every ledger is also checked against the invariant sentences in [`docs/DESIGN.md`](../DESIGN.md#checks), such as: the pick impacts sum to stock selection, a stock that trades and pays exactly like the fund has zero impact, and a 2-for-1 split changes nothing.

The draws are derandomized, so a run is the same run on every machine. CI draws 200 ledgers on every push and 2,000 on a pull request that touches a money-path file. A failure is shrunk to a small ledger. That ledger becomes a fixture, I compute its answer on paper, and the engine that is wrong gets fixed.

## Alternatives

Only more hand fixtures lost. They are the one check no agent touched, so they stay, but they only cover what I imagine, at an hour each.

Snapshot tests of Java's own output lost. A snapshot freezes whatever Java prints, including its bugs, and it only says that something changed, not which answer is right.

A second engine translated from the Java, or written by the same model from the same prompt, lost. It would tend to copy the same misreading, and then the comparison agrees on a wrong answer.

Random ledgers compared without invariants lost. Agreement catches one engine drifting from the other. It cannot catch both engines reading the spec the same wrong way. The sum rules, the fund twin, and the split check can.

## Cost

Every rule is written twice, and every rule change runs through the spec, then Java, then Python from the spec diff.

Agreement is not correctness. A rule both engines read the same way passes every generated ledger. Only the hand fixtures and the invariants stand against that, and only for what they cover. The generator only draws what its strategy knows. For example, no ledger pays a dividend row on shares of the comparison fund itself, so that case is checked only by the `self-holding` fixture.

CI time grows with the draw count: the 200 ledgers take under a minute, and the 2,000 run only on a money-path pull request.
