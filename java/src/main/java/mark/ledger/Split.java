package mark.ledger;

import java.time.LocalDate;
import java.time.LocalTime;

/** One split row: the shares held after a split, or minus the shares held before it. */
public record Split(
    int sourceRow,
    LocalDate date,
    LocalTime time,
    String symbol,
    String currency,
    String quantity,
    String unitPrice,
    long cash)
    implements Activity {}
