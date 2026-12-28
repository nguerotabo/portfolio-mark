# The same dollars out of every path

## Context

A real export has withdrawals: an Interac e-Transfer out, a negative `EFT`, a cashback taken back. Until withdrawals were read, any such file refused. A withdrawal is not a trade. It is money that left the account, and each of the four paths has to lose it in a way that keeps the bridge honest: the steps still add up, and stock selection still equals the sum of the pick impacts.

## Decision

A withdrawal takes the same dollars out of every path, on its date. The dollars are the row's cash without the minus sign, so they are whole cents.

On your account and the benchmark, the dollars come out of cash. The benchmark sells no fund, because a withdrawal is not a trade. When a stock was sold to pay for it, that sale already sold the matching fund shares.

On both contribution paths, the withdrawal sells fund shares worth exactly its dollars, at a fund sale's close, and every fund lot sells the same fraction. The proceeds and the cash taken out cancel, so the path loses only the shares it no longer holds. Both contribution paths sell the same shares at the same close, so a withdrawal does not move when the money arrived, apart from each lot's cent rounding.

A contribution path that holds fewer fund shares than the withdrawal needs sells all of them, its cash still drops by the full dollars, and the run warns with `withdrawal-shortfall`. A withdrawal in a file with no deposits still refuses, because nothing in the file shows where that money came from.

## Alternatives

Counting a withdrawal as a negative deposit lost. All on day one would then un-buy fund at the first contribution's price, a date the money did not leave on. The plan withdrew that reading.

Refusing every withdrawal lost. Ordinary histories have them, so the page would refuse most real files.

Selling fund on the benchmark lost. The benchmark mirrors your trades, and a withdrawal is not one of them. When a sale paid for the withdrawal, the benchmark already sold.

Taking the same fraction, instead of the same dollars, out of every path lost. Each path would lose a different number of dollars, so the steps would mix the withdrawal with how each path performed.

## Cost

A contribution path can go below zero when it is short. It is a measurement, like the benchmark, not a portfolio anyone could have held, and the warning says so.

A withdrawal shows up in cash and sales. Your account and the benchmark give up cash, which earns nothing, while the contribution paths give up fund shares, which keep moving. When the fund rises after the withdrawal, the contribution paths lose that growth, so cash and sales looks better than it would without the withdrawal. When the fund falls, it looks worse.
