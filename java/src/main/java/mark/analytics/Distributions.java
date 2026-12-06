package mark.analytics;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import mark.market.Market;

/**
 * The comparison fund's distributions that a fund path is paid. A fund lot holds its shares from
 * its fill date, the date of the close it was bought at, and is paid for an ex-date after that
 * date. Neither side reinvests.
 *
 * <p>Proves dividend-and-distribution and self-holding.
 */
final class Distributions {

  private Distributions() {}

  /**
   * The date a fund trade on {@code tradeDate} takes effect: the date of its close. When the next
   * close fell after {@code asOf} and the valuation close was used, it is {@code asOf}, so no
   * distribution is paid on it and that money neither gains nor loses.
   */
  static LocalDate fillDate(Market.Found trade, LocalDate tradeDate, LocalDate asOf) {
    return trade.closeDate().isBefore(tradeDate) ? asOf : trade.closeDate();
  }

  /** The shares a lot held at the end of the day before {@code exDate}, from its history. */
  static Rational heldBefore(List<Held> history, LocalDate exDate) {
    Rational shares = Rational.ZERO;
    for (Held held : history) {
      if (held.from().isBefore(exDate)) {
        shares = held.shares();
      }
    }
    return shares;
  }

  /** From {@code from}, the lot holds {@code shares}. */
  record Held(LocalDate from, Rational shares) {}

  /** One distribution a lot may be paid: its ex-date and its amount on the as-of share basis. */
  record Owed(LocalDate exDate, Rational amount) {}

  /** The fund's distributions with an ex-date on or before {@code asOf}, by ex-date. */
  static List<Owed> owed(Market.Book market, String fund, LocalDate asOf) {
    List<Owed> owed = new ArrayList<>();
    for (Market.Distribution distribution : market.distributions()) {
      if (distribution.symbol().equals(fund) && !distribution.exDate().isAfter(asOf)) {
        owed.add(new Owed(distribution.exDate(), Splits.amount(market, distribution, asOf)));
      }
    }
    owed.sort(Comparator.comparing(Owed::exDate));
    return List.copyOf(owed);
  }
}
