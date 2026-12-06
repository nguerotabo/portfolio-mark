package mark.ledger;

import java.time.LocalDate;
import java.time.LocalTime;

public sealed interface Activity
    permits Buy, Sell, Deposit, Withdrawal, Dividend, Interest, Tax, Fee, Split {

  int sourceRow();

  LocalDate date();

  LocalTime time();
}
