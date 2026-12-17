package mark.analytics;

import java.math.BigInteger;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import mark.ledger.Activity;
import mark.ledger.CsvReader;
import mark.ledger.Fields;
import mark.ledger.Split;
import mark.market.Market;

/**
 * Every share and price on the as-of date's share basis. A symbol's factor on a date is the product
 * of new over old shares for its splits after that date and on or before the as-of date. A close
 * and a distribution divide by it; a trade's share count multiplies by it.
 *
 * <p>Proves split and refuse-unmatched-split.
 */
public final class Splits {

  private static final Rational ONE_SHARE = Rational.parse("1");

  private Splits() {}

  static Rational factor(Market.Book market, String symbol, LocalDate date, LocalDate asOf) {
    Rational factor = ONE_SHARE;
    for (Market.Split split : market.splits()) {
      if (split.symbol().equals(symbol)
          && split.date().isAfter(date)
          && !split.date().isAfter(asOf)) {
        factor = factor.multiply(ratio(split));
      }
    }
    return factor;
  }

  /** A close the replay uses, on the basis of the close's own date. */
  static Rational close(Market.Book market, Market.Found found, LocalDate asOf) {
    return Rational.parse(found.close())
        .divide(factor(market, found.symbol(), found.closeDate(), asOf));
  }

  /** A trade's printed share count, on the basis of its trade date. */
  static Rational shares(
      Market.Book market, String symbol, LocalDate tradeDate, String quantity, LocalDate asOf) {
    return Rational.parse(quantity).multiply(factor(market, symbol, tradeDate, asOf));
  }

  /** A distribution's amount per share, on the basis of its ex-date. */
  static Rational amount(Market.Book market, Market.Distribution distribution, LocalDate asOf) {
    return Rational.parse(distribution.amountPerShare())
        .divide(factor(market, distribution.symbol(), distribution.exDate(), asOf));
  }

  /**
   * The first split, in sort order of its first row, that matches no split in {@code splits.csv}:
   * same symbol, at most 7 days apart, and the old count times the ratio within one share of the
   * new count. Null when every split matches.
   */
  public static CsvReader.Error unmatched(List<Activity> activities, Market.Book market) {
    Map<String, List<Split>> groups = new LinkedHashMap<>();
    for (Activity activity : activities) {
      if (activity instanceof Split row) {
        groups.computeIfAbsent(row.symbol() + "\n" + row.date(), key -> new ArrayList<>()).add(row);
      }
    }
    for (List<Split> rows : groups.values()) {
      Rational after = Rational.ZERO;
      Rational before = Rational.ZERO;
      for (Split row : rows) {
        Rational quantity = Rational.parse(row.quantity());
        if (quantity.signum() > 0) {
          after = after.add(quantity);
        } else {
          before = before.subtract(quantity);
        }
      }
      Split first = rows.get(0);
      if (after.signum() == 0 || before.signum() == 0 || !matches(market, first, before, after)) {
        return new CsvReader.Error(
            "unmatched-split",
            Fields.of(
                "symbol",
                first.symbol(),
                "date",
                first.date().toString(),
                "row",
                first.sourceRow()),
            "The split of "
                + first.symbol()
                + " on "
                + first.date()
                + " matches no split in splits.csv.");
      }
    }
    return null;
  }

  private static boolean matches(Market.Book market, Split first, Rational before, Rational after) {
    for (Market.Split split : market.splits()) {
      long days = Math.abs(ChronoUnit.DAYS.between(first.date(), split.date()));
      if (!split.symbol().equals(first.symbol()) || days > 7) {
        continue;
      }
      Rational gap = before.multiply(ratio(split)).subtract(after);
      if (gap.signum() < 0) {
        gap = gap.multiply(new Rational(BigInteger.ONE.negate(), BigInteger.ONE));
      }
      if (gap.compareTo(ONE_SHARE) <= 0) {
        return true;
      }
    }
    return false;
  }

  private static Rational ratio(Market.Split split) {
    return new Rational(
        BigInteger.valueOf(split.newShares()), BigInteger.valueOf(split.oldShares()));
  }
}
