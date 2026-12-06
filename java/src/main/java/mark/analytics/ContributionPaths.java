package mark.analytics;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import mark.ledger.Activity;
import mark.ledger.Buy;
import mark.ledger.CsvReader;
import mark.ledger.Deposit;
import mark.ledger.Fee;
import mark.ledger.Interest;
import mark.ledger.Tax;
import mark.ledger.Withdrawal;
import mark.market.Market;

/**
 * All on day one and fund on your dates. Each contribution is its own fund lot. Neither path sells
 * because a stock was sold. A withdrawal sells fund shares worth its dollars, the same fraction
 * from every lot the path holds, and the proceeds stay inside each lot. Each lot is paid the fund's
 * distributions inside its single rounding. Interest, tax, and fees are cash on both, and a
 * withdrawal takes its dollars out of that cash.
 *
 * <p>Proves walkthrough, weekend-deposit, as-of-input, buys-only, half-cent,
 * dividend-and-distribution, self-holding, withdrawal, withdrawal-weekend, withdrawal-shortfall,
 * and deposit-sub-types.
 */
public final class ContributionPaths {

  public record Contribution(int sourceRow, LocalDate date, long cents) {}

  /**
   * A contribution path that held fewer fund shares than a withdrawal needed. {@code date} is the
   * withdrawal row's date, and {@code path} is {@code allOnDayOne} or {@code fundOnYourDates}.
   * Proves withdrawal-shortfall.
   */
  public record Shortfall(LocalDate date, String path) {}

  public sealed interface Result permits Values, Refused {}

  /** {@code shortfalls} are in the sort order of their withdrawals, all on day one first. */
  public record Values(long allOnDayOne, long fundOnYourDates, List<Shortfall> shortfalls)
      implements Result {}

  /** {@code sourceRow} is the contribution or withdrawal the refusal was hit on. */
  public record Refused(CsvReader.Error error, int sourceRow) implements Result {}

  /** One fund lot, exact until it is rounded once on the as-of date. */
  private static final class FundLot {
    private Rational shares;
    private Rational proceeds = Rational.ZERO;
    private final List<Distributions.Held> held = new ArrayList<>();

    private FundLot(Rational shares, LocalDate filled) {
      this.shares = shares;
      held.add(new Distributions.Held(filled, shares));
    }

    private long toCents(Rational asOfClose, List<Distributions.Owed> owed) {
      Rational paid = Rational.ZERO;
      for (Distributions.Owed distribution : owed) {
        paid =
            paid.add(
                Distributions.heldBefore(held, distribution.exDate())
                    .multiply(distribution.amount()));
      }
      return shares.multiply(asOfClose).add(proceeds).add(paid).toCents();
    }
  }

  /** One contribution path's fund lots, in the order they were contributed. */
  private static final class Path {
    private final String name;
    private final List<FundLot> lots = new ArrayList<>();

    private Path(String name) {
      this.name = name;
    }

    private void buy(Rational shares, LocalDate filled) {
      lots.add(new FundLot(shares, filled));
    }

    /**
     * Sells {@code wanted} shares at {@code close}, the same fraction from every lot, taking effect
     * on {@code filled}. When the path holds fewer, it sells every share it holds and returns
     * false.
     */
    private boolean sell(Rational wanted, Rational close, LocalDate filled) {
      Rational held = Rational.ZERO;
      for (FundLot lot : lots) {
        held = held.add(lot.shares);
      }
      boolean enough = wanted.compareTo(held) <= 0;
      if (held.signum() == 0) {
        return enough;
      }
      Rational fraction = enough ? wanted.divide(held) : Rational.parse("1");
      for (FundLot lot : lots) {
        Rational sold = lot.shares.multiply(fraction);
        lot.proceeds = lot.proceeds.add(sold.multiply(close));
        lot.shares = lot.shares.subtract(sold);
        lot.held.add(new Distributions.Held(filled, lot.shares));
      }
      return enough;
    }

    private long toCents(Rational asOfClose, List<Distributions.Owed> owed) {
      long cents = 0;
      for (FundLot lot : lots) {
        cents += lot.toCents(asOfClose, owed);
      }
      return cents;
    }
  }

  private ContributionPaths() {}

  /** The deposits when the file has any, otherwise each purchase on its own date. */
  public static List<Contribution> contributions(List<Activity> activities) {
    List<Contribution> deposits = new ArrayList<>();
    List<Contribution> purchases = new ArrayList<>();
    for (Activity activity : activities) {
      if (activity instanceof Deposit deposit) {
        deposits.add(new Contribution(deposit.sourceRow(), deposit.date(), deposit.cash()));
      } else if (activity instanceof Buy buy) {
        purchases.add(new Contribution(buy.sourceRow(), buy.date(), -buy.cash()));
      }
    }
    return List.copyOf(deposits.isEmpty() ? purchases : deposits);
  }

  /**
   * All on day one buys every lot on the first contribution date, so it holds them all before any
   * withdrawal. Fund on your dates holds a lot from its own row on, in sort order.
   */
  public static Result calculate(
      List<Activity> activities, Market.Book market, String fund, LocalDate asOfDate) {
    long interestAndTax = 0;
    for (Activity activity : activities) {
      if (activity instanceof Interest interest) {
        interestAndTax += interest.cash();
      } else if (activity instanceof Tax tax) {
        interestAndTax += tax.cash();
      } else if (activity instanceof Fee fee) {
        interestAndTax += fee.cash();
      }
    }

    List<Contribution> contributions = contributions(activities);
    if (contributions.isEmpty()) {
      return new Values(interestAndTax, interestAndTax, List.of());
    }

    Contribution first = contributions.get(0);
    Market.Lookup dayOne = market.tradeClose(fund, first.date(), asOfDate);
    if (dayOne instanceof Market.Missing missing) {
      return new Refused(missing.error(), first.sourceRow());
    }
    Market.Lookup valuation = market.valuation(fund, asOfDate);
    if (valuation instanceof Market.Missing missing) {
      return new Refused(missing.error(), first.sourceRow());
    }
    Rational dayOneClose = close(dayOne, market, asOfDate);
    LocalDate dayOneFilled = Distributions.fillDate((Market.Found) dayOne, first.date(), asOfDate);

    Path allOnDayOne = new Path("allOnDayOne");
    Map<Integer, Contribution> contributionAt = new HashMap<>();
    for (Contribution contribution : contributions) {
      allOnDayOne.buy(Rational.ofCents(contribution.cents()).divide(dayOneClose), dayOneFilled);
      contributionAt.put(contribution.sourceRow(), contribution);
    }

    Path fundOnYourDates = new Path("fundOnYourDates");
    List<Shortfall> shortfalls = new ArrayList<>();
    long withdrawn = 0;
    for (Activity activity : activities) {
      Contribution contribution = contributionAt.get(activity.sourceRow());
      if (contribution != null) {
        Market.Lookup trade = market.tradeClose(fund, contribution.date(), asOfDate);
        if (trade instanceof Market.Missing missing) {
          return new Refused(missing.error(), contribution.sourceRow());
        }
        LocalDate filled =
            Distributions.fillDate((Market.Found) trade, contribution.date(), asOfDate);
        fundOnYourDates.buy(
            Rational.ofCents(contribution.cents()).divide(close(trade, market, asOfDate)), filled);
      } else if (activity instanceof Withdrawal withdrawal) {
        Market.Lookup trade = market.tradeClose(fund, withdrawal.date(), asOfDate);
        if (trade instanceof Market.Missing missing) {
          return new Refused(missing.error(), withdrawal.sourceRow());
        }
        Rational close = close(trade, market, asOfDate);
        Rational wanted = Rational.ofCents(-withdrawal.cash()).divide(close);
        LocalDate filled =
            Distributions.fillDate((Market.Found) trade, withdrawal.date(), asOfDate);
        for (Path path : List.of(allOnDayOne, fundOnYourDates)) {
          if (!path.sell(wanted, close, filled)) {
            shortfalls.add(new Shortfall(withdrawal.date(), path.name));
          }
        }
        withdrawn += -withdrawal.cash();
      }
    }

    Rational asOfClose = close(valuation, market, asOfDate);
    List<Distributions.Owed> owed = Distributions.owed(market, fund, asOfDate);
    long cash = interestAndTax - withdrawn;
    return new Values(
        allOnDayOne.toCents(asOfClose, owed) + cash,
        fundOnYourDates.toCents(asOfClose, owed) + cash,
        List.copyOf(shortfalls));
  }

  private static Rational close(Market.Lookup lookup, Market.Book market, LocalDate asOfDate) {
    return Splits.close(market, (Market.Found) lookup, asOfDate);
  }
}
