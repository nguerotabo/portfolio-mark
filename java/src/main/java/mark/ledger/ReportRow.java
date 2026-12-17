package mark.ledger;

import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

/**
 * One activity in the report shape. Proves deposit-quantity, dividend-quantity, cash-check, and
 * same-second.
 */
public record ReportRow(
    String date,
    String time,
    String type,
    String symbol,
    String currency,
    String quantity,
    String unitPrice,
    long cash,
    int sourceRow) {

  private static final DateTimeFormatter CLOCK = DateTimeFormatter.ofPattern("HH:mm:ss");

  public static List<ReportRow> from(List<Activity> activities) {
    List<ReportRow> rows = new ArrayList<>();
    for (Activity activity : activities) {
      rows.add(from(activity));
    }
    return List.copyOf(rows);
  }

  private static ReportRow from(Activity activity) {
    return new ReportRow(
        activity.date().toString(),
        activity.time() == null ? null : CLOCK.format(activity.time()),
        type(activity),
        activity.symbol(),
        activity.currency(),
        activity.quantity(),
        activity.unitPrice(),
        activity.cash(),
        activity.sourceRow());
  }

  private static String type(Activity activity) {
    return switch (activity) {
      case Buy buy -> "buy";
      case Sell sell -> "sale";
      case Deposit deposit -> "deposit";
      case Withdrawal withdrawal -> "withdrawal";
      case Dividend dividend -> "dividend";
      case Interest interest -> "interest";
      case Tax tax -> "tax";
      case Fee fee -> "fee";
      case Split split -> "split";
    };
  }
}
