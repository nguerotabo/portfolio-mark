package mark.market;

import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import mark.ledger.Csv;
import mark.ledger.CsvReader;
import mark.ledger.Fields;

/**
 * Closes, distributions, splits, and rates for one case folder. A fund trade uses that day's close
 * or the next within 7 days. Valuation uses the last close on the as-of date or in the 7 days
 * before it. Anything further is a missing close. The fund only uses closes in the activities'
 * currency. A held stock's close in another currency is converted with the rate on the close's date
 * or in the 7 days before it.
 *
 * <p>Proves refuse-missing-close, weekend-deposit, walkthrough, self-holding,
 * dividend-and-distribution, half-cent, usd-stock, and refuse-missing-rate.
 */
public final class Market {

  private static final BigDecimal TWENTY_PERCENT = new BigDecimal("0.20");

  /** {@code currency} is empty when the close is in the activities' currency. */
  public record Close(String symbol, LocalDate date, String close, String currency) {
    public Close(String symbol, LocalDate date, String close) {
      this(symbol, date, close, "");
    }
  }

  public record Distribution(String symbol, LocalDate exDate, String amountPerShare) {}

  /** On {@code date}, every {@code oldShares} shares of {@code symbol} became {@code newShares}. */
  public record Split(String symbol, LocalDate date, long newShares, long oldShares) {}

  /** On {@code date}, one {@code currency} was worth {@code rate} in the activities' currency. */
  public record Rate(String currency, LocalDate date, String rate) {}

  public record Warning(String code, Map<String, Object> fields, String message) {}

  public sealed interface Lookup permits Found, Missing {}

  public record Found(
      String symbol, LocalDate needed, LocalDate closeDate, String close, String currency)
      implements Lookup {
    public Found(String symbol, LocalDate needed, LocalDate closeDate, String close) {
      this(symbol, needed, closeDate, close, "");
    }
  }

  public record Missing(String symbol, LocalDate date) implements Lookup {
    public CsvReader.Error error() {
      return new CsvReader.Error(
          "missing-close",
          Fields.of("symbol", symbol, "date", date.toString()),
          "No close for " + symbol + " within 7 days of " + date + ".");
    }
  }

  public sealed interface Conversion permits Converted, MissingRate {}

  /** What a close is multiplied by to be in the activities' currency: 1 when it already is. */
  public record Converted(String rate) implements Conversion {}

  /** {@code date} is the date of the close that needed the rate. */
  public record MissingRate(String currency, LocalDate date) implements Conversion {
    public CsvReader.Error error() {
      return new CsvReader.Error(
          "missing-rate",
          Fields.of("currency", currency, "date", date.toString()),
          "No " + currency + " rate within 7 days of " + date + ".");
    }
  }

  /** {@code currency} is the activities' currency, empty until {@link #inCurrency} sets it. */
  public record Book(
      List<Close> closes,
      List<Distribution> distributions,
      List<Split> splits,
      List<Rate> rates,
      String currency,
      List<Warning> warnings) {

    /** A book with no splits and no rates. */
    public Book(List<Close> closes, List<Distribution> distributions, List<Warning> warnings) {
      this(closes, distributions, List.of(), warnings);
    }

    /** A book with no rates. */
    public Book(
        List<Close> closes,
        List<Distribution> distributions,
        List<Split> splits,
        List<Warning> warnings) {
      this(closes, distributions, splits, List.of(), "", warnings);
    }

    /** The same book, for activities in {@code activitiesCurrency}. */
    public Book inCurrency(String activitiesCurrency) {
      return new Book(closes, distributions, splits, rates, activitiesCurrency, warnings);
    }

    /**
     * The close on {@code tradeDate}, or the earliest later close at most 7 days after it, in the
     * activities' currency. A close on the 7th day counts. When that close is after {@code asOf},
     * the valuation close is used.
     */
    public Lookup tradeClose(String symbol, LocalDate tradeDate, LocalDate asOf) {
      Close candidate = null;
      for (Close close : closes) {
        if (!close.symbol().equals(symbol) || foreign(close.currency())) {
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
     * The close on {@code asOf}, or the latest close in the 7 days before it, in the activities'
     * currency. Never a later day.
     */
    public Lookup valuation(String symbol, LocalDate asOf) {
      return latest(symbol, asOf, false);
    }

    /** A held stock's valuation close, in whatever currency the stock trades in. */
    public Lookup holding(String symbol, LocalDate asOf) {
      return latest(symbol, asOf, true);
    }

    /**
     * The rate that puts {@code found}'s close in the activities' currency: on the close's date, or
     * the latest in the 7 days before it. Never a later day.
     */
    public Conversion conversion(Found found) {
      if (!foreign(found.currency())) {
        return new Converted("1");
      }
      Rate chosen = null;
      for (Rate rate : rates) {
        long daysBefore = ChronoUnit.DAYS.between(rate.date(), found.closeDate());
        if (!rate.currency().equals(found.currency()) || daysBefore < 0 || daysBefore > 7) {
          continue;
        }
        if (chosen == null || !rate.date().isBefore(chosen.date())) {
          chosen = rate;
        }
      }
      if (chosen == null) {
        return new MissingRate(found.currency(), found.closeDate());
      }
      return new Converted(chosen.rate());
    }

    private boolean foreign(String closeCurrency) {
      return !closeCurrency.isEmpty() && !closeCurrency.equals(currency);
    }

    private Lookup latest(String symbol, LocalDate asOf, boolean anyCurrency) {
      Close chosen = null;
      for (Close close : closes) {
        if (!close.symbol().equals(symbol) || (!anyCurrency && foreign(close.currency()))) {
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
      return new Found(symbol, asOf, chosen.date(), chosen.close(), chosen.currency());
    }
  }

  private record Priced(String symbol, LocalDate date, String close, String currency, int order) {}

  private Market() {}

  public static Book read(Path caseFolder) {
    Path prices = caseFolder.resolve("prices.csv");
    Path distributions = caseFolder.resolve("distributions.csv");
    Path splitsFile = caseFolder.resolve("splits.csv");
    List<Priced> priced = Files.exists(prices) ? readPrices(prices) : List.of();
    List<Distribution> paid =
        Files.exists(distributions) ? readDistributions(distributions) : List.of();
    List<Split> splits = Files.exists(splitsFile) ? readSplits(splitsFile) : List.of();
    Path ratesFile = caseFolder.resolve("rates.csv");
    List<Rate> rates = Files.exists(ratesFile) ? readRates(ratesFile) : List.of();
    List<Close> closes = new ArrayList<>();
    for (Priced row : priced) {
      closes.add(new Close(row.symbol(), row.date(), row.close(), row.currency()));
    }
    return new Book(
        List.copyOf(closes),
        List.copyOf(paid),
        List.copyOf(splits),
        List.copyOf(rates),
        "",
        List.copyOf(priceJumps(priced, splits)));
  }

  private static List<Rate> readRates(Path file) {
    List<String> lines = Csv.readLines(file);
    Map<String, Integer> columns = header(file, lines, List.of("currency", "date", "rate"));
    List<Rate> rows = new ArrayList<>();
    for (int i = 1; i < lines.size(); i++) {
      if (lines.get(i).isBlank()) {
        continue;
      }
      List<String> cells = Csv.split(lines.get(i));
      String rate = Csv.cell(columns, cells, "rate");
      if (new BigDecimal(rate).signum() <= 0) {
        throw new IllegalArgumentException("A rate must be above zero in " + file.getFileName());
      }
      rows.add(
          new Rate(
              Csv.cell(columns, cells, "currency"),
              LocalDate.parse(Csv.cell(columns, cells, "date")),
              rate));
    }
    return rows;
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

  /** The {@code currency} column is optional. One symbol's rows all hold the same currency cell. */
  private static List<Priced> readPrices(Path file) {
    List<String> lines = Csv.readLines(file);
    Map<String, Integer> columns = header(file, lines, List.of("symbol", "date", "close"));
    Map<String, String> currencies = new HashMap<>();
    List<Priced> rows = new ArrayList<>();
    int order = 0;
    for (int i = 1; i < lines.size(); i++) {
      if (lines.get(i).isBlank()) {
        continue;
      }
      List<String> cells = Csv.split(lines.get(i));
      String symbol = Csv.cell(columns, cells, "symbol");
      String close = Csv.cell(columns, cells, "close");
      new BigDecimal(close);
      String currency = Csv.cell(columns, cells, "currency");
      String first = currencies.putIfAbsent(symbol, currency);
      if (first != null && !first.equals(currency)) {
        throw new IllegalArgumentException(
            symbol + " has closes in two currencies in " + file.getFileName());
      }
      rows.add(
          new Priced(
              symbol, LocalDate.parse(Csv.cell(columns, cells, "date")), close, currency, order++));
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
