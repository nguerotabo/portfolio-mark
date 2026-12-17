package mark.ledger;

import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

public sealed interface CsvReader permits CsvReader.Error, CsvReader.Success {

  record Error(String code, Map<String, Object> fields, String message) implements CsvReader {}

  record Success(List<Activity> activities) implements CsvReader {}

  /**
   * Proves deposit-quantity, dividend-quantity, cash-check, same-second, refuse-column,
   * refuse-currency, refuse-account, refuse-type, refuse-withdrawal, refuse-cash,
   * refuse-cash-below-zero, refuse-as-of, refuse-dividend-symbol, withdrawal, deposit-sub-types,
   * sale-quantity-sign, fractional-gap, fractional-shortfall, unknown-type-blank-cash,
   * export-formats, older-header, more-sub-types, refuse-cell, transfer-in-kind, reversals,
   * account-choice, split, refuse-unmatched-split, and refuse-encoding.
   */
  public static CsvReader read(Path activitiesCsv) {
    return read(activitiesCsv, null);
  }

  /** Reads only {@code account}'s rows, or every row when {@code account} is null. */
  public static CsvReader read(Path activitiesCsv, String account) {
    Csv.Text text = Csv.readText(activitiesCsv);
    if (text.badLine() > 0) {
      return new Error(
          "encoding",
          Fields.of("row", text.badLine()),
          "Line " + text.badLine() + " is not UTF-8 text.");
    }
    List<String> lines = text.lines();
    if (lines.isEmpty()) {
      return missingColumn("effective_date");
    }
    Map<String, Integer> columns = Csv.columns(Csv.split(withoutByteOrderMark(lines.get(0))));
    String dateColumn = dateColumn(columns);
    if (dateColumn == null) {
      return missingColumn("effective_date");
    }
    for (String name : requiredColumns()) {
      if (!columns.containsKey(name)) {
        return missingColumn(name);
      }
    }
    Map<Integer, List<String>> rows = new LinkedHashMap<>();
    for (int i = 1; i < lines.size(); i++) {
      List<String> cells = Csv.split(lines.get(i));
      if (!skipped(cells)) {
        rows.put(i + 1, cells);
      }
    }
    Error accounts = account == null ? secondAccount(columns, rows) : null;
    if (accounts != null) {
      return accounts;
    }
    List<Activity> activities = new ArrayList<>();
    for (Map.Entry<Integer, List<String>> row : rows.entrySet()) {
      if (account != null && !Csv.cell(columns, row.getValue(), "account_id").equals(account)) {
        continue;
      }
      ReadPiece piece = readRow(columns, dateColumn, row.getValue(), row.getKey());
      if (piece.error() != null) {
        return piece.error();
      }
      if (piece.activity() != null) {
        activities.add(piece.activity());
      }
    }

    activities.sort(
        Comparator.comparing(Activity::date)
            .thenComparing(Activity::time, Comparator.nullsFirst(Comparator.naturalOrder()))
            .thenComparingInt(Activity::sourceRow));
    CsvReader ledger = ledger(activities);
    if (ledger != null) {
      return ledger;
    }
    return new Success(List.copyOf(activities));
  }

  private static ReadPiece readRow(
      Map<String, Integer> columns, String dateColumn, List<String> cells, int sourceRow) {
    String type = Csv.cell(columns, cells, "activity_type");
    String subType = Csv.cell(columns, cells, "activity_sub_type");
    String symbol = emptyAsNull(Csv.cell(columns, cells, "symbol"));
    RowKind kind = kind(type, subType);
    boolean cashOnly = kind == RowKind.MONEY_MOVEMENT || kind == RowKind.BONUS;
    if (kind == null || cashOnly && symbol != null || kind == RowKind.SPLIT && symbol == null) {
      return bad(unknownType(type, subType, sourceRow));
    }

    LocalDate date = date(Csv.cell(columns, cells, dateColumn));
    if (date == null) {
      return bad(badCell(sourceRow, dateColumn));
    }
    String timeText = Csv.cell(columns, cells, "effective_time");
    LocalTime time = time(timeText);
    if (time == null && !timeText.isEmpty()) {
      return bad(badCell(sourceRow, "effective_time"));
    }
    if (kind == RowKind.SPLIT) {
      return splitRow(columns, cells, sourceRow, date, time, symbol);
    }
    BigDecimal dollars = decimal(Csv.cell(columns, cells, "net_cash_amount"));
    if (dollars == null || dollars.stripTrailingZeros().scale() > 2) {
      return bad(badCell(sourceRow, "net_cash_amount"));
    }
    if (cashOnly && dollars.signum() == 0) {
      return ReadPiece.SKIPPED;
    }
    long cash = cents(dollars);
    String currency = Csv.cell(columns, cells, "currency");
    String quantity = plain(emptyAsNull(Csv.cell(columns, cells, "quantity")));
    String unitPrice = plain(emptyAsNull(Csv.cell(columns, cells, "unit_price")));

    switch (kind) {
      case SPLIT -> throw new IllegalStateException("A split row is read by splitRow");
      case BUY, SELL -> {
        boolean buy = kind == RowKind.BUY;
        if (decimal(quantity) == null) {
          return bad(badCell(sourceRow, "quantity"));
        }
        if (decimal(unitPrice) == null) {
          return bad(badCell(sourceRow, "unit_price"));
        }
        String commissionText = Csv.cell(columns, cells, "commission");
        if (!commissionText.isEmpty() && decimal(commissionText) == null) {
          return bad(badCell(sourceRow, "commission"));
        }
        String shares = shareCount(quantity);
        CsvReader gap = cashGap(dollars, shares, unitPrice, commissionText, buy, sourceRow);
        if (gap != null) {
          return bad((Error) gap);
        }
        Activity trade =
            buy
                ? new Buy(sourceRow, date, time, symbol, currency, shares, unitPrice, cash)
                : new Sell(sourceRow, date, time, symbol, currency, shares, unitPrice, cash);
        return ok(trade);
      }
      case MONEY_MOVEMENT, BONUS -> {
        if (dollars.signum() < 0) {
          return ok(
              new Withdrawal(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash));
        }
        return ok(new Deposit(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash));
      }
      case DIVIDEND -> {
        if (symbol == null) {
          return bad(
              new Error(
                  "dividend-symbol",
                  Fields.of("row", sourceRow),
                  "Dividend with no symbol at row " + sourceRow + "."));
        }
        return ok(new Dividend(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash));
      }
      case INTEREST -> {
        return ok(new Interest(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash));
      }
      case TAX -> {
        return ok(new Tax(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash));
      }
      case FEE -> {
        return ok(new Fee(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash));
      }
    }
    throw new IllegalStateException("Unhandled kind " + kind);
  }

  /** A split row: a signed share count, blank or zero cash, and no currency check. */
  private static ReadPiece splitRow(
      Map<String, Integer> columns,
      List<String> cells,
      int sourceRow,
      LocalDate date,
      LocalTime time,
      String symbol) {
    String cashText = Csv.cell(columns, cells, "net_cash_amount");
    BigDecimal dollars = cashText.isEmpty() ? BigDecimal.ZERO : decimal(cashText);
    if (dollars == null || dollars.signum() != 0) {
      return bad(badCell(sourceRow, "net_cash_amount"));
    }
    String quantity = Csv.cell(columns, cells, "quantity");
    if (decimal(quantity) == null) {
      return bad(badCell(sourceRow, "quantity"));
    }
    String currency = Csv.cell(columns, cells, "currency");
    String unitPrice = plain(emptyAsNull(Csv.cell(columns, cells, "unit_price")));
    return ok(new Split(sourceRow, date, time, symbol, currency, plain(quantity), unitPrice, 0));
  }

  /** How a row is read, from its type alone. Null when this version cannot read the row. */
  private static RowKind kind(String type, String subType) {
    return switch (type) {
      case "Trade" ->
          switch (subType) {
            case "BUY" -> RowKind.BUY;
            case "SELL" -> RowKind.SELL;
            default -> null;
          };
      case "MoneyMovement" -> RowKind.MONEY_MOVEMENT;
      case "BonusPayment" -> RowKind.BONUS;
      case "Dividend", "ReturnOfCapital" -> RowKind.DIVIDEND;
      case "Interest" -> RowKind.INTEREST;
      case "Tax", "NonResidentTax" -> RowKind.TAX;
      case "Fee", "Refund" -> RowKind.FEE;
      case "CorporateAction" ->
          switch (subType) {
            case "SPLIT", "CONSOLIDATION" -> RowKind.SPLIT;
            default -> null;
          };
      default -> null;
    };
  }

  /**
   * A trade's share count is the size of the printed quantity. A sale's minus is not part of it.
   */
  private static String shareCount(String quantity) {
    if (quantity != null && quantity.startsWith("-")) {
      return quantity.substring(1);
    }
    return quantity;
  }

  /** The text without a spreadsheet's {@code $} and thousands commas. */
  private static String plain(String text) {
    return text == null ? null : text.replace("$", "").replace(",", "");
  }

  /** Every account id in file order, refused when there is more than one. */
  private static Error secondAccount(
      Map<String, Integer> columns, Map<Integer, List<String>> rows) {
    List<String> accounts = new ArrayList<>();
    int secondRow = 0;
    for (Map.Entry<Integer, List<String>> row : rows.entrySet()) {
      String id = Csv.cell(columns, row.getValue(), "account_id");
      if (!accounts.contains(id)) {
        accounts.add(id);
        if (accounts.size() == 2) {
          secondRow = row.getKey();
        }
      }
    }
    if (accounts.size() < 2) {
      return null;
    }
    return new Error(
        "account",
        Fields.of("row", secondRow, "accounts", List.copyOf(accounts)),
        "Second account at row " + secondRow + ". The file holds " + accounts + ".");
  }

  private static ReadPiece ok(Activity activity) {
    return new ReadPiece(null, activity);
  }

  private static ReadPiece bad(Error error) {
    return new ReadPiece(error, null);
  }

  private static Error unknownType(String type, String subType, int sourceRow) {
    return new Error(
        "type",
        Fields.of("type", type, "subType", subType, "row", sourceRow),
        "Unknown type " + type + " " + subType + " at row " + sourceRow + ".");
  }

  private static Error badCell(int sourceRow, String column) {
    return new Error(
        "cell",
        Fields.of("row", sourceRow, "column", column),
        "The " + column + " cell at row " + sourceRow + " is blank or unreadable.");
  }

  private static CsvReader ledger(List<Activity> activities) {
    boolean deposits = false;
    for (Activity activity : activities) {
      if (activity instanceof Deposit) {
        deposits = true;
      }
    }
    String currency = null;
    long running = 0;
    LocalDate day = null;
    for (Activity activity : activities) {
      LocalDate date = activity.date();
      if (day != null && !date.equals(day)) {
        CsvReader below = belowZero(day, running, deposits);
        if (below != null) {
          return below;
        }
      }
      if (!deposits && activity instanceof Withdrawal withdrawal) {
        return new Error(
            "withdrawal",
            Fields.of("row", withdrawal.sourceRow()),
            "Withdrawal at row " + withdrawal.sourceRow() + " in a file with no deposits.");
      }
      if (activity instanceof Split) {
        day = date;
        continue;
      }
      if (currency == null) {
        currency = activity.currency();
      } else if (!activity.currency().equals(currency)) {
        return new Error(
            "currency",
            Fields.of("currency", activity.currency(), "row", activity.sourceRow()),
            "Second currency " + activity.currency() + " at row " + activity.sourceRow() + ".");
      }
      day = date;
      running += activity.cash();
    }
    return belowZero(day, running, deposits);
  }

  private static CsvReader belowZero(LocalDate day, long runningCents, boolean deposits) {
    if (day == null || !deposits || runningCents >= 0) {
      return null;
    }
    return new Error(
        "cash-below-zero",
        Fields.of(
            "date", day.toString(), "shortfall", number(BigDecimal.valueOf(-runningCents, 2))),
        "Cash is below zero on " + day + ".");
  }

  private static CsvReader cashGap(
      BigDecimal actual,
      String quantity,
      String unitPrice,
      String commissionText,
      boolean buy,
      int sourceRow) {
    BigDecimal shares = new BigDecimal(quantity);
    BigDecimal price = new BigDecimal(unitPrice);
    BigDecimal commission = commissionText.isEmpty() ? BigDecimal.ZERO : decimal(commissionText);
    BigDecimal traded = shares.multiply(price);
    BigDecimal expected = buy ? traded.add(commission).negate() : traded.subtract(commission);
    BigDecimal gap = actual.subtract(expected).abs();
    BigDecimal tolerance =
        new BigDecimal("0.00005")
            .multiply(price)
            .add(new BigDecimal("0.00005").multiply(shares))
            .add(new BigDecimal("0.005"));
    if (gap.compareTo(tolerance) > 0) {
      return new Error(
          "cash",
          Fields.of("row", sourceRow, "gap", number(gap)),
          "Cash at row " + sourceRow + " differs by " + gap + ".");
    }
    return null;
  }

  private static Object number(BigDecimal value) {
    BigDecimal stripped = value.stripTrailingZeros();
    if (stripped.scale() <= 0) {
      return stripped.longValueExact();
    }
    return stripped;
  }

  /**
   * The spec's number: an optional minus, an optional {@code $}, digits that may be grouped in
   * threes by commas, and an optional point followed by digits.
   */
  private static BigDecimal decimal(String text) {
    if (text == null || !CellText.NUMBER.matcher(text).matches()) {
      return null;
    }
    return new BigDecimal(plain(text));
  }

  private static LocalDate date(String text) {
    if (!CellText.DATE.matcher(text).matches()) {
      return null;
    }
    try {
      return LocalDate.parse(text);
    } catch (DateTimeParseException ex) {
      return null;
    }
  }

  /** Null for a blank time, and for a time that is not HH:MM:SS or HH:MM. */
  private static LocalTime time(String text) {
    if (!CellText.TIME.matcher(text).matches()) {
      return null;
    }
    try {
      return LocalTime.parse(text);
    } catch (DateTimeParseException ex) {
      return null;
    }
  }

  /** The columns a run reads that every export has. The date column is found on its own. */
  private static List<String> requiredColumns() {
    return List.of(
        "account_id",
        "activity_type",
        "activity_sub_type",
        "symbol",
        "currency",
        "quantity",
        "unit_price",
        "net_cash_amount");
  }

  /** {@code effective_date}, or {@code transaction_date} in an older export. */
  private static String dateColumn(Map<String, Integer> columns) {
    for (String name : List.of("effective_date", "transaction_date")) {
      if (columns.containsKey(name)) {
        return name;
      }
    }
    return null;
  }

  /** A blank line, a line of empty cells, and the export's closing "As of" line. */
  private static boolean skipped(List<String> cells) {
    if (cells.get(0).trim().startsWith("As of")) {
      return true;
    }
    for (String cell : cells) {
      if (!cell.isBlank()) {
        return false;
      }
    }
    return true;
  }

  private static String withoutByteOrderMark(String line) {
    return line.startsWith("\uFEFF") ? line.substring(1) : line;
  }

  private static Error missingColumn(String name) {
    return new Error("column", Fields.of("column", name), "Missing column " + name + ".");
  }

  private static String emptyAsNull(String text) {
    return text.isEmpty() ? null : text;
  }

  private static long cents(BigDecimal dollars) {
    return dollars.movePointRight(2).longValueExact();
  }
}

final class CellText {
  static final Pattern NUMBER = Pattern.compile("-?\\$?(\\d{1,3}(,\\d{3})+|\\d+)(\\.\\d+)?");
  static final Pattern DATE = Pattern.compile("\\d{4}-\\d{2}-\\d{2}");
  static final Pattern TIME = Pattern.compile("\\d{2}:\\d{2}(:\\d{2})?");

  private CellText() {}
}

enum RowKind {
  BUY,
  SELL,
  MONEY_MOVEMENT,
  BONUS,
  DIVIDEND,
  INTEREST,
  TAX,
  FEE,
  SPLIT
}

/** One row read: its error, or its activity, or neither when the row is skipped. */
record ReadPiece(CsvReader.Error error, Activity activity) {

  /** A zero-cash movement or bonus: read without error, and left out of the run. */
  static final ReadPiece SKIPPED = new ReadPiece(null, null);
}
