package mark.ledger;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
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
   * account-choice, split, and refuse-unmatched-split.
   */
  public static CsvReader read(Path activitiesCsv) {
    return read(activitiesCsv, null);
  }

  /** Reads only {@code account}'s rows, or every row when {@code account} is null. */
  public static CsvReader read(Path activitiesCsv, String account) {
    List<String> lines = readLines(activitiesCsv);
    if (lines.isEmpty()) {
      return missingColumn("effective_date");
    }
    Map<String, Integer> columns = header(split(withoutByteOrderMark(lines.get(0))));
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
      List<String> cells = split(lines.get(i));
      if (!skipped(cells)) {
        rows.put(i + 1, cells);
      }
    }
    Error accounts = account == null ? secondAccount(columns, rows) : null;
    if (accounts != null) {
      return accounts;
    }
    List<ReadPiece> pieces = new ArrayList<>();
    for (Map.Entry<Integer, List<String>> row : rows.entrySet()) {
      if (account != null && !cell(columns, row.getValue(), "account_id").equals(account)) {
        continue;
      }
      ReadPiece piece = readRow(columns, dateColumn, row.getValue(), row.getKey());
      if (piece.error() != null) {
        return piece.error();
      }
      if (piece.activity() != null) {
        pieces.add(piece);
      }
    }

    pieces.sort(
        Comparator.comparing((ReadPiece piece) -> piece.activity().date())
            .thenComparing(
                piece -> piece.activity().time(), Comparator.nullsFirst(Comparator.naturalOrder()))
            .thenComparingInt(piece -> piece.activity().sourceRow()));
    CsvReader ledger = ledger(pieces);
    if (ledger != null) {
      return ledger;
    }
    List<Activity> activities = new ArrayList<>();
    for (ReadPiece piece : pieces) {
      activities.add(piece.activity());
    }
    return new Success(List.copyOf(activities));
  }

  private static ReadPiece readRow(
      Map<String, Integer> columns, String dateColumn, List<String> cells, int sourceRow) {
    String type = cell(columns, cells, "activity_type");
    String subType = cell(columns, cells, "activity_sub_type");
    String symbol = emptyAsNull(cell(columns, cells, "symbol"));
    RowKind kind = kind(type, subType);
    boolean cashOnly = kind == RowKind.MONEY_MOVEMENT || kind == RowKind.BONUS;
    if (kind == null || cashOnly && symbol != null || kind == RowKind.SPLIT && symbol == null) {
      return bad(unknownType(type, subType, sourceRow));
    }

    LocalDate date = date(cell(columns, cells, dateColumn));
    if (date == null) {
      return bad(badCell(sourceRow, dateColumn));
    }
    String timeText = cell(columns, cells, "effective_time");
    LocalTime time = time(timeText);
    if (time == null && !timeText.isEmpty()) {
      return bad(badCell(sourceRow, "effective_time"));
    }
    if (kind == RowKind.SPLIT) {
      return splitRow(columns, cells, sourceRow, date, time, symbol);
    }
    BigDecimal dollars = decimal(cell(columns, cells, "net_cash_amount"));
    if (dollars == null || dollars.stripTrailingZeros().scale() > 2) {
      return bad(badCell(sourceRow, "net_cash_amount"));
    }
    if (cashOnly && dollars.signum() == 0) {
      return ReadPiece.SKIPPED;
    }
    long cash = cents(dollars);
    String currency = cell(columns, cells, "currency");
    String accountId = cell(columns, cells, "account_id");
    String quantity = plain(emptyAsNull(cell(columns, cells, "quantity")));
    String unitPrice = plain(emptyAsNull(cell(columns, cells, "unit_price")));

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
        String commissionText = cell(columns, cells, "commission");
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
        return ok(trade, accountId, currency, dollars, false);
      }
      case MONEY_MOVEMENT, BONUS -> {
        if (dollars.signum() < 0) {
          return ok(
              new Withdrawal(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash),
              accountId,
              currency,
              dollars,
              false);
        }
        return ok(
            new Deposit(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash),
            accountId,
            currency,
            dollars,
            true);
      }
      case DIVIDEND -> {
        if (symbol == null) {
          return bad(
              new Error(
                  "dividend-symbol",
                  fields("row", sourceRow),
                  "Dividend with no symbol at row " + sourceRow + "."));
        }
        return ok(
            new Dividend(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash),
            accountId,
            currency,
            dollars,
            false);
      }
      case INTEREST -> {
        return ok(
            new Interest(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash),
            accountId,
            currency,
            dollars,
            false);
      }
      case TAX -> {
        return ok(
            new Tax(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash),
            accountId,
            currency,
            dollars,
            false);
      }
      case FEE -> {
        return ok(
            new Fee(sourceRow, date, time, symbol, currency, quantity, unitPrice, cash),
            accountId,
            currency,
            dollars,
            false);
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
    String cashText = cell(columns, cells, "net_cash_amount");
    BigDecimal dollars = cashText.isEmpty() ? BigDecimal.ZERO : decimal(cashText);
    if (dollars == null || dollars.signum() != 0) {
      return bad(badCell(sourceRow, "net_cash_amount"));
    }
    String quantity = cell(columns, cells, "quantity");
    if (decimal(quantity) == null) {
      return bad(badCell(sourceRow, "quantity"));
    }
    String currency = cell(columns, cells, "currency");
    String unitPrice = plain(emptyAsNull(cell(columns, cells, "unit_price")));
    return ok(
        new Split(sourceRow, date, time, symbol, currency, plain(quantity), unitPrice, 0),
        cell(columns, cells, "account_id"),
        currency,
        BigDecimal.ZERO,
        false);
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
      String id = cell(columns, row.getValue(), "account_id");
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
        fields("row", secondRow, "accounts", List.copyOf(accounts)),
        "Second account at row " + secondRow + ". The file holds " + accounts + ".");
  }

  private static ReadPiece ok(
      Activity activity, String accountId, String currency, BigDecimal netCash, boolean deposit) {
    return new ReadPiece(null, activity, accountId, currency, netCash, deposit);
  }

  private static ReadPiece bad(Error error) {
    return new ReadPiece(error, null, null, null, null, false);
  }

  private static Error unknownType(String type, String subType, int sourceRow) {
    return new Error(
        "type",
        fields("type", type, "subType", subType, "row", sourceRow),
        "Unknown type " + type + " " + subType + " at row " + sourceRow + ".");
  }

  private static Error badCell(int sourceRow, String column) {
    return new Error(
        "cell",
        fields("row", sourceRow, "column", column),
        "The " + column + " cell at row " + sourceRow + " is blank or unreadable.");
  }

  private static CsvReader ledger(List<ReadPiece> pieces) {
    boolean deposits = false;
    for (ReadPiece piece : pieces) {
      if (piece.deposit()) {
        deposits = true;
      }
    }
    String currency = null;
    BigDecimal running = BigDecimal.ZERO;
    LocalDate day = null;
    for (ReadPiece piece : pieces) {
      LocalDate date = piece.activity().date();
      if (day != null && !date.equals(day)) {
        CsvReader below = belowZero(day, running, deposits);
        if (below != null) {
          return below;
        }
      }
      if (!deposits && piece.activity() instanceof Withdrawal withdrawal) {
        return new Error(
            "withdrawal",
            fields("row", withdrawal.sourceRow()),
            "Withdrawal at row " + withdrawal.sourceRow() + " in a file with no deposits.");
      }
      if (piece.activity() instanceof Split) {
        day = date;
        continue;
      }
      if (currency == null) {
        currency = piece.currency();
      } else if (!piece.currency().equals(currency)) {
        return new Error(
            "currency",
            fields("currency", piece.currency(), "row", piece.activity().sourceRow()),
            "Second currency "
                + piece.currency()
                + " at row "
                + piece.activity().sourceRow()
                + ".");
      }
      day = date;
      running = running.add(piece.netCash());
    }
    return belowZero(day, running, deposits);
  }

  private static CsvReader belowZero(LocalDate day, BigDecimal running, boolean deposits) {
    if (day == null || !deposits || running.signum() >= 0) {
      return null;
    }
    return new Error(
        "cash-below-zero",
        fields("date", day.toString(), "shortfall", number(running.abs())),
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
          fields("row", sourceRow, "gap", number(gap)),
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
    return new Error("column", fields("column", name), "Missing column " + name + ".");
  }

  private static Map<String, Object> fields(String key, Object value) {
    return Map.of(key, value);
  }

  private static Map<String, Object> fields(
      String key1, Object value1, String key2, Object value2) {
    return Map.of(key1, value1, key2, value2);
  }

  private static Map<String, Object> fields(
      String key1, Object value1, String key2, Object value2, String key3, Object value3) {
    return Map.of(key1, value1, key2, value2, key3, value3);
  }

  private static Map<String, Integer> header(List<String> names) {
    Map<String, Integer> columns = new HashMap<>();
    for (int i = 0; i < names.size(); i++) {
      columns.putIfAbsent(names.get(i).trim(), i);
    }
    return columns;
  }

  /** The trimmed cell, or empty when the row is short or the file has no such column. */
  private static String cell(Map<String, Integer> columns, List<String> cells, String name) {
    Integer index = columns.get(name);
    if (index == null || index >= cells.size()) {
      return "";
    }
    return cells.get(index).trim();
  }

  private static String emptyAsNull(String text) {
    return text.isEmpty() ? null : text;
  }

  private static long cents(BigDecimal dollars) {
    return dollars.movePointRight(2).longValueExact();
  }

  private static List<String> readLines(Path activitiesCsv) {
    try {
      return Files.readAllLines(activitiesCsv);
    } catch (IOException ex) {
      throw new UncheckedIOException(ex);
    }
  }

  private static List<String> split(String line) {
    List<String> cells = new ArrayList<>();
    StringBuilder current = new StringBuilder();
    boolean quoted = false;
    for (int i = 0; i < line.length(); i++) {
      char c = line.charAt(i);
      if (c == '"') {
        if (quoted && i + 1 < line.length() && line.charAt(i + 1) == '"') {
          current.append('"');
          i++;
        } else {
          quoted = !quoted;
        }
      } else if (c == ',' && !quoted) {
        cells.add(current.toString());
        current.setLength(0);
      } else {
        current.append(c);
      }
    }
    cells.add(current.toString());
    return cells;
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

record ReadPiece(
    CsvReader.Error error,
    Activity activity,
    String accountId,
    String currency,
    BigDecimal netCash,
    boolean deposit) {

  /** A zero-cash movement or bonus: read without error, and left out of the run. */
  static final ReadPiece SKIPPED = new ReadPiece(null, null, null, null, null, false);
}
