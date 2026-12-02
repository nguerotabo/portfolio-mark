package mark.analytics;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.LocalDate;
import java.util.List;
import mark.ledger.Activity;
import mark.ledger.Buy;
import mark.ledger.Deposit;
import mark.ledger.Sell;
import mark.market.Market;
import org.junit.jupiter.api.Test;

/**
 * A fund lot is paid a distribution only for the shares it held at the end of the day before the
 * ex-date, counted from its fill date. Each test compares the same case with and without the
 * distribution.
 */
final class DistributionsTest {

  private static final LocalDate DAY_ONE = LocalDate.parse("2026-06-01");
  private static final LocalDate EX_DATE = LocalDate.parse("2026-06-02");
  private static final LocalDate AS_OF = LocalDate.parse("2026-06-03");

  private static final List<Market.Close> DAILY =
      List.of(
          new Market.Close("FUND", DAY_ONE, "10"),
          new Market.Close("FUND", EX_DATE, "10"),
          new Market.Close("FUND", AS_OF, "10"),
          new Market.Close("Stock A", AS_OF, "10"));

  @Test
  void aLotBoughtTheDayBeforeTheExDateIsPaidOnEveryFundPath() {
    List<Activity> activities = List.of(buy(2, DAY_ONE));

    Bridge paid = bridge(activities, DAILY, paying(EX_DATE), AS_OF);
    Bridge unpaid = bridge(activities, DAILY, List.of(), AS_OF);

    assertTrue(paid.benchmark() > unpaid.benchmark());
    assertTrue(paid.fundOnYourDates() > unpaid.fundOnYourDates());
    assertTrue(paid.allOnDayOne() > unpaid.allOnDayOne());
    assertEquals(unpaid.account(), paid.account());
  }

  @Test
  void aLotBoughtOnTheExDateIsNotPaid() {
    List<Activity> activities = List.of(buy(2, EX_DATE));

    assertEquals(
        bridge(activities, DAILY, List.of(), AS_OF),
        bridge(activities, DAILY, paying(EX_DATE), AS_OF));
  }

  @Test
  void anExDateAfterTheAsOfDateIsNotPaid() {
    List<Activity> activities = List.of(buy(2, DAY_ONE));

    assertEquals(
        bridge(activities, DAILY, List.of(), AS_OF),
        bridge(activities, DAILY, paying(AS_OF.plusDays(1)), AS_OF));
  }

  @Test
  void aBenchmarkLotSoldBeforeTheExDateIsNotPaid() {
    List<Activity> activities =
        List.of(
            buy(2, DAY_ONE), new Sell(3, DAY_ONE, null, "Stock A", "CAD", "10", "10", 10_000));

    assertEquals(
        bridge(activities, DAILY, List.of(), AS_OF).benchmark(),
        bridge(activities, DAILY, paying(EX_DATE), AS_OF).benchmark());
  }

  @Test
  void aDistributionForAnotherFundIsNotPaid() {
    List<Activity> activities = List.of(buy(2, DAY_ONE));
    List<Market.Distribution> other = List.of(new Market.Distribution("OTHER", EX_DATE, "1"));

    assertEquals(
        bridge(activities, DAILY, List.of(), AS_OF), bridge(activities, DAILY, other, AS_OF));
  }

  @Test
  void aSundayDepositFillsMondayAndIsNotPaidAMondayExDate() {
    LocalDate sunday = LocalDate.parse("2026-06-14");
    LocalDate monday = LocalDate.parse("2026-06-15");
    LocalDate tuesday = LocalDate.parse("2026-06-16");
    List<Activity> activities = List.of(deposit(2, sunday), buy(3, monday));
    List<Market.Close> closes = weekendCloses(monday, tuesday);

    assertEquals(
        bridge(activities, closes, List.of(), tuesday),
        bridge(activities, closes, paying(monday), tuesday));
  }

  @Test
  void aSundayDepositFillsMondayAndIsPaidATuesdayExDate() {
    LocalDate sunday = LocalDate.parse("2026-06-14");
    LocalDate monday = LocalDate.parse("2026-06-15");
    LocalDate tuesday = LocalDate.parse("2026-06-16");
    List<Activity> activities = List.of(deposit(2, sunday), buy(3, monday));
    List<Market.Close> closes = weekendCloses(monday, tuesday);

    Bridge paid = bridge(activities, closes, paying(tuesday), tuesday);
    Bridge unpaid = bridge(activities, closes, List.of(), tuesday);

    assertTrue(paid.fundOnYourDates() > unpaid.fundOnYourDates());
    assertTrue(paid.allOnDayOne() > unpaid.allOnDayOne());
  }

  @Test
  void aLotFilledAtTheValuationCloseIsNotPaid() {
    LocalDate tuesday = LocalDate.parse("2026-06-02");
    LocalDate wednesday = LocalDate.parse("2026-06-03");
    List<Activity> activities = List.of(buy(2, tuesday));
    List<Market.Close> closes =
        List.of(
            new Market.Close("FUND", DAY_ONE, "10"),
            new Market.Close("FUND", LocalDate.parse("2026-06-05"), "10"),
            new Market.Close("Stock A", wednesday, "10"));

    assertEquals(
        bridge(activities, closes, List.of(), wednesday),
        bridge(activities, closes, paying(wednesday), wednesday));
  }

  @Test
  void aBenchmarkSaleFilledOnTheExDateIsPaidOnTheSharesBeforeTheSale() {
    LocalDate saturday = LocalDate.parse("2026-06-06");
    LocalDate monday = LocalDate.parse("2026-06-08");
    List<Activity> activities =
        List.of(buy(2, DAY_ONE), new Sell(3, saturday, null, "Stock A", "CAD", "10", "10", 10_000));
    List<Market.Close> closes =
        List.of(
            new Market.Close("FUND", DAY_ONE, "10"),
            new Market.Close("FUND", monday, "10"),
            new Market.Close("Stock A", monday, "10"));

    assertTrue(
        bridge(activities, closes, paying(monday), monday).benchmark()
            > bridge(activities, closes, List.of(), monday).benchmark());
  }

  private static List<Market.Close> weekendCloses(LocalDate monday, LocalDate tuesday) {
    return List.of(
        new Market.Close("FUND", monday, "10"),
        new Market.Close("FUND", tuesday, "10"),
        new Market.Close("Stock A", tuesday, "10"));
  }

  private static Buy buy(int row, LocalDate date) {
    return new Buy(row, date, null, "Stock A", "CAD", "10", "10", -10_000);
  }

  private static Deposit deposit(int row, LocalDate date) {
    return new Deposit(row, date, null, null, "CAD", "100.0000", null, 10_000);
  }

  private static List<Market.Distribution> paying(LocalDate exDate) {
    return List.of(new Market.Distribution("FUND", exDate, "1"));
  }

  private static Bridge bridge(
      List<Activity> activities,
      List<Market.Close> closes,
      List<Market.Distribution> paid,
      LocalDate asOf) {
    Market.Book market = new Market.Book(closes, paid, List.of());
    Bridge.Built built =
        assertInstanceOf(Bridge.Built.class, Bridge.calculate(activities, market, "FUND", asOf));
    return built.bridge();
  }
}
