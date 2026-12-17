package mark.ledger;

import java.time.LocalDate;
import java.time.LocalTime;

/** One normalized row. The record is the row's type, and every type prints the same columns. */
public sealed interface Activity
    permits Buy, Sell, Deposit, Withdrawal, Dividend, Interest, Tax, Fee, Split {

  int sourceRow();

  LocalDate date();

  LocalTime time();

  String symbol();

  String currency();

  String quantity();

  String unitPrice();

  long cash();
}
