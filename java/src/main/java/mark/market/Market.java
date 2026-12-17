package mark.market;

import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import mark.ledger.Csv;
import mark.ledger.CsvReader;
import mark.ledger.Fields;

/**
 * Closes and distributions for one case folder. A fund trade uses that day's close or the next
 * within 7 days. Valuation uses the last close on the as-of date or in the 7 days before it.
 * Anything further is a missing close.
 *
 * <p>Proves refuse-missing-close, weekend-deposit, walkthrough, self-holding,
 * dividend-and-distribution, and half-cent.
 */
public final class Market {

  private static final BigDecimal TWENTY_PERCENT = new BigDecimal("0.20");

  public record Close(String symbol, LocalDate date, String close) {}

  public record Distribution(String symbol, LocalDate exDate, String amountPerShare) {}

  /** On {@code date}, every {@code oldShares} shares of {@code symbol} became {@code newShares}. */
  public record Split(String symbol, LocalDate date, long newShares, long oldShares) {}

  public record Warning(String code, Map<String, Object> fields, String message) {}

  public sealed interface Lookup permits Found, Missing {}

  public record Found(String symbol, LocalDate needed, LocalDate closeDate, String close)
      implements Lookup {}

  public record Missing(String symbol, LocalDate date) implements Lookup {
    public CsvReader.Error error() {
      return new CsvReader.Error(
          "missing-close",
          Fields.of("symbol", symbol, "date", date.toString()),
          "No close for " + symbol + " within 7 days of " + date + ".");
    }
  }

  public record Book(
      List<Close> closes,
      List<Distribution> distributions,
      List<Split> splits,
      List<Warning> warnings) {

    /** A book with no splits. */
    public Book(List<Close> closes, List<Distribution> distributions, List<Warning> warnings) {
      this(closes, distributions, List.of(), warnings);
    }

    /**
     * The close on {@code tradeDate}, or the earliest later close at most 7 days after it. A close
     * on the 7th day counts. When that close is after {@code asOf}, the valuation close is used.
     */
    public Lookup tradeClose(String symbol, LocalDate tradeDate, LocalDate asOf) {
      Close candidate = null;
      for (Close close : closes) {
        if (!close.symbol().equals(symbol)) {
          continue;
        }
        long daysAfter = ChronoUnit.DAYS.between(tradeDate, close.date());
        if (daysAfter < 0 || daysAfter > 7) {
          continue;
        }
        if (candidate == null || close.date().isBefore(candidate.date())) {
          candidate = close;
        }
      }
      if (candidate == null) {
        return new Missing(symbol, tradeDate);
      }
      if (candidate.date().isAfter(asOf)) {
        return valuation(symbol, asOf);
      }
      return new Found(symbol, tradeDate, candidate.date(), candidate.close());
    }

    /**
     * The close on {@code asOf}, or the latest close in the 7 days before it. Never a later day.
     */
    public Lookup valuation(String symbol, LocalDate asOf) {
      Close chosen = null;
      for (Close close : closes) {
        if (!close.symbol().equals(symbol)) {
          continue;
        }
        long daysBefore = ChronoUnit.DAYS.between(close.date(), asOf);
        if (daysBefore < 0 || daysBefore > 7) {
          continue;
        }
        if (chosen == null || !close.date().isBefore(chosen.date())) {
          chosen = close;
        }
      }
      if (chosen == null) {
        return new Missing(symbol, asOf);
      }
      return new Found(symbol, asOf, chosen.date(), chosen.close());
    }
  }

  private record Priced(String symbol, LocalDate date, String close, int order) {}

  private Market() {}

  public static Book read(Path caseFolder) {
    Path prices = caseFolder.resolve("prices.csv");
    Path distributions = caseFolder.resolve("distributions.csv");
    Path splitsFile = caseFolder.resolve("splits.csv");
    List<Priced> priced = Files.exists(prices) ? readPrices(prices) : List.of();
    List<Distribution> paid =
        Files.exists(distributions) ? readDistributions(distributions) : List.of();
    List<Split> splits = Files.exists(splitsFile) ? readSplits(splitsFile) : List.of();
    List<Close> closes = new ArrayList<>();
    for (Priced row : priced) {
      closes.add(new Close(row.symbol(), row.date(), row.close()));
    }
    return new Book(
        List.copyOf(closes),
        List.copyOf(paid),
        List.copyOf(splits),
        List.copyOf(priceJumps(priced, splits)));
  }

  private static List<Split> readSplits(Path file) {
    List<String> lines = Csv.readLines(file);
    Map<String, Integer> columns =
        header(file, lines, List.of("symbol", "date", "new_shares", "old_shares"));
    List<Split> rows = new ArrayList<>();
    for (int i = 1; i < lines.size(); i++) {
      if (lines.get(i).isBlank()) {
        continue;
      }
      List<String> cells = Csv.split(lines.get(i));
      long newShares = Long.parseLong(Csv.cell(columns, cells, "new_shares"));
      long oldShares = Long.parseLong(Csv.cell(columns, cells, "old_shares"));
      if (newShares <= 0 || oldShares <= 0) {
        throw new IllegalArgumentException("Split share counts must be above zero in " + file);
      }
      rows.add(
          new Split(
              Csv.cell(columns, cells, "symbol"),
              LocalDate.parse(Csv.cell(columns, cells, "date")),
              newShares,
              oldShares));
    }
    return rows;
  }

  private static List<Priced> readPrices(Path file) {
    List<String> lines = Csv.readLines(file);
    Map<String, Integer> columns = header(file, lines, List.of("symbol", "date", "close"));
    List<Priced> rows = new ArrayList<>();
    int order = 0;
    for (int i = 1; i < lines.size(); i++) {
      if (lines.get(i).isBlank()) {
        continue;
      }
      List<String> cells = Csv.split(lines.get(i));
      String close = Csv.cell(columns, cells, "close");
      new BigDecimal(close);
      rows.add(
          new Priced(
              Csv.cell(columns, cells, "symbol"),
              LocalDate.parse(Csv.cell(columns, cells, "date")),
              close,
              order++));
    }
    return rows;
  }

  private static List<Distribution> readDistributions(Path file) {
    List<String> lines = Csv.readLines(file);
    Map<String, Integer> columns =
        header(file, lines, List.of("symbol", "ex_date", "amount_per_share"));
    List<Distribution> rows = new ArrayList<>();
    for (int i = 1; i < lines.size(); i++) {
      if (lines.get(i).isBlank()) {
        continue;
      }
      List<String> cells = Csv.split(lines.get(i));
      String amount = Csv.cell(columns, cells, "amount_per_share");
      new BigDecimal(amount);
      rows.add(
          new Distribution(
              Csv.cell(columns, cells, "symbol"),
              LocalDate.parse(Csv.cell(columns, cells, "ex_date")),
              amount));
    }
    return rows;
  }

  /**
   * A close more than 20% from the previous one, at most 7 days earlier. Each split after the
   * previous close and on or before the current one is taken out first: the previous close times
   * old shares is compared with the current close times new shares.
   */
  private static List<Warning> priceJumps(List<Priced> priced, List<Split> splits) {
    Map<String, List<Priced>> bySymbol = new LinkedHashMap<>();
    for (Priced row : priced) {
      bySymbol.computeIfAbsent(row.symbol(), key -> new ArrayList<>()).add(row);
    }
    List<Warning> warnings = new ArrayList<>();
    for (List<Priced> rows : bySymbol.values()) {
      rows.sort(Comparator.comparing(Priced::date).thenComparingInt(Priced::order));
      for (int i = 1; i < rows.size(); i++) {
        Priced previous = rows.get(i - 1);
        Priced current = rows.get(i);
        long days = ChronoUnit.DAYS.between(previous.date(), current.date());
        if (days < 1 || days > 7) {
          continue;
        }
        BigDecimal before = new BigDecimal(previous.close());
        BigDecimal now = new BigDecimal(current.close());
        for (Split split : splits) {
          if (split.symbol().equals(current.symbol())
              && split.date().isAfter(previous.date())
              && !split.date().isAfter(current.date())) {
            before = before.multiply(BigDecimal.valueOf(split.oldShares()));
            now = now.multiply(BigDecimal.valueOf(split.newShares()));
          }
        }
        if (now.subtract(before).abs().compareTo(before.abs().multiply(TWENTY_PERCENT)) > 0) {
          warnings.add(
              new Warning(
                  "price-jump",
                  Fields.of(
                      "symbol",
                      current.symbol(),
                      "date",
                      current.date().toString(),
                      "previousDate",
                      previous.date().toString()),
                  "Close for "
                      + current.symbol()
                      + " on "
                      + current.date()
                      + " is more than 20% from "
                      + previous.date()
                      + "."));
        }
      }
    }
    return warnings;
  }

  private static Map<String, Integer> header(Path file, List<String> lines, List<String> required) {
    if (lines.isEmpty()) {
      throw new IllegalArgumentException("Missing header in " + file.getFileName());
    }
    Map<String, Integer> columns = Csv.columns(Csv.split(lines.get(0)));
    for (String name : required) {
      if (!columns.containsKey(name)) {
        throw new IllegalArgumentException("Missing column " + name + " in " + file.getFileName());
      }
    }
    return columns;
  }
}
