package mark.ledger;

import java.time.LocalDate;
import java.time.LocalTime;

/** Money taken out of the account. {@code cash} is negative. */
public record Withdrawal(
    int sourceRow,
    LocalDate date,
    LocalTime time,
    String symbol,
    String currency,
    String quantity,
    String unitPrice,
    long cash)
    implements Activity {}
