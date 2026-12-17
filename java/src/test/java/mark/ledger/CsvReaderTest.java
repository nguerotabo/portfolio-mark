package mark.ledger;

import static java.nio.charset.StandardCharsets.ISO_8859_1;
import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.nio.charset.Charset;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;
import org.junit.jupiter.api.Test;

final class CsvReaderTest {

  private static final String HEADER =
      "effective_date,effective_time,settlement_date,account_id,account_type,activity_type,"
          + "activity_sub_type,description,direction,symbol,name,currency,quantity,unit_price,"
          + "commission,net_cash_amount";

  @Test
  void refuseColumnNamesTheMissingColumn() {
    CsvReader.Error error = error("refuse-column");
    assertEquals("column", error.code());
    assertEquals("symbol", error.fields().get("column"));
  }

  @Test
  void refuseEncodingNamesTheFirstLineThatIsNotUtf8() {
    CsvReader.Error error = error("refuse-encoding");
    assertEquals("encoding", error.code());
    assertEquals(3, error.fields().get("row"));
  }

  @Test
  void linesEndAtALineFeedACarriageReturnOrBoth() throws Exception {
    String deposit = "2026-06-01,,,DEMO,,MoneyMovement,EFT,,,,,CAD,,,,5";
    String mixed = HEADER + "\r\n" + deposit + "\r" + deposit + "\n" + deposit;
    List<Activity> activities =
        assertInstanceOf(CsvReader.Success.class, CsvReader.read(bytes(mixed, UTF_8))).activities();
    assertEquals(List.of(2, 3, 4), activities.stream().map(Activity::sourceRow).toList());

    String cafe = HEADER + "\r\n" + deposit + "\r" + deposit.replace("EFT", "Caf\u00e9") + "\n";
    CsvReader.Error error =
        assertInstanceOf(CsvReader.Error.class, CsvReader.read(bytes(cafe, ISO_8859_1)));
    assertEquals("encoding", error.code());
    assertEquals(3, error.fields().get("row"));
  }

  @Test
  void refuseTypeNamesTheTypeSubTypeAndRow() {
    CsvReader.Error error = error("refuse-type");
    assertEquals("type", error.code());
    assertEquals("Trade", error.fields().get("type"));
    assertEquals("SPLIT", error.fields().get("subType"));
    assertEquals(2, error.fields().get("row"));
  }

  @Test
  void refuseCurrencyNamesTheCurrencyAndTheRow() {
    CsvReader.Error error = error("refuse-currency");
    assertEquals("currency", error.code());
    assertEquals("USD", error.fields().get("currency"));
    assertEquals(3, error.fields().get("row"));
  }

  @Test
  void refuseAccountNamesTheRowAndEveryAccount() {
    CsvReader.Error error = error("refuse-account");
    assertEquals("account", error.code());
    assertEquals(3, error.fields().get("row"));
    assertEquals(List.of("DEMO", "OTHER"), error.fields().get("accounts"));
  }

  @Test
  void aChosenAccountSkipsTheOtherAccountsRowsEvenUnreadableOnes() throws Exception {
    Path activities =
        rows(
            "2026-06-01,,,OTHER,,CorporateAction,MERGER,,,Stock A,,,0.5,,,",
            "2026-06-01,,,DEMO,,MoneyMovement,EFT,,,,,CAD,,,,5");
    CsvReader.Error error = assertInstanceOf(CsvReader.Error.class, CsvReader.read(activities));
    assertEquals("account", error.code());
    List<Activity> chosen =
        assertInstanceOf(CsvReader.Success.class, CsvReader.read(activities, "DEMO")).activities();
    assertEquals(1, chosen.size());
    assertEquals(3, chosen.get(0).sourceRow());
  }

  @Test
  void refuseCashBelowZeroNamesTheDateAndTheShortfall() {
    CsvReader.Error error = error("refuse-cash-below-zero");
    assertEquals("cash-below-zero", error.code());
    assertEquals("2026-06-02", error.fields().get("date"));
    assertEquals(100L, error.fields().get("shortfall"));
  }

  @Test
  void buysOnlyHasNoDepositSoNegativeCashIsAllowed() {
    assertEquals(3, success("buys-only").size());
  }

  @Test
  void refuseCashNamesTheRowAndTheGap() {
    CsvReader.Error error = error("refuse-cash");
    assertEquals("cash", error.code());
    assertEquals(2, error.fields().get("row"));
    assertEquals(50L, error.fields().get("gap"));
  }

  @Test
  void refuseWithdrawalNamesTheRow() {
    CsvReader.Error error = error("refuse-withdrawal");
    assertEquals("withdrawal", error.code());
    assertEquals(2, error.fields().get("row"));
  }

  @Test
  void refuseDividendSymbolNamesTheRow() {
    CsvReader.Error error = error("refuse-dividend-symbol");
    assertEquals("dividend-symbol", error.code());
    assertEquals(3, error.fields().get("row"));
  }

  @Test
  void depositQuantityKeepsTheQuantityText() {
    List<Activity> activities = success("deposit-quantity");
    assertEquals(1, activities.size());
    Deposit deposit = assertInstanceOf(Deposit.class, activities.get(0));
    assertEquals(2, deposit.sourceRow());
    assertEquals(LocalDate.parse("2026-06-15"), deposit.date());
    assertNull(deposit.time());
    assertNull(deposit.symbol());
    assertEquals("CAD", deposit.currency());
    assertEquals("1000.0000", deposit.quantity());
    assertNull(deposit.unitPrice());
    assertEquals(100000L, deposit.cash());
  }

  @Test
  void dividendQuantityMapsABuyAndADividend() {
    List<Activity> activities = success("dividend-quantity");
    Buy buy = assertInstanceOf(Buy.class, activities.get(0));
    Dividend dividend = assertInstanceOf(Dividend.class, activities.get(1));
    assertEquals("10", buy.quantity());
    assertEquals(-10000L, buy.cash());
    assertEquals("5.0000", dividend.quantity());
    assertEquals("Stock A", dividend.symbol());
    assertEquals(500L, dividend.cash());
    assertEquals(3, dividend.sourceRow());
  }

  @Test
  void cashCheckParsesThePrintedPriceAndTheCents() {
    Buy buy = assertInstanceOf(Buy.class, success("cash-check").get(0));
    assertEquals("2.6897", buy.quantity());
    assertEquals("185.8904", buy.unitPrice());
    assertEquals(-49999L, buy.cash());
  }

  @Test
  void sameSecondKeepsFileOrderAndTheClockTime() {
    List<Activity> activities = success("same-second");
    Buy first = assertInstanceOf(Buy.class, activities.get(0));
    Buy second = assertInstanceOf(Buy.class, activities.get(1));
    assertEquals("Stock A", first.symbol());
    assertEquals("Stock B", second.symbol());
    assertEquals(LocalTime.parse("09:30:00"), first.time());
    assertEquals(2, first.sourceRow());
    assertEquals(3, second.sourceRow());
  }

  @Test
  void interestAndTaxAndASaleMapToThoseRecords() {
    List<Activity> interest = success("interest-and-tax");
    assertInstanceOf(Interest.class, interest.get(1));
    Tax tax = assertInstanceOf(Tax.class, interest.get(2));
    assertNull(tax.symbol());
    assertEquals(-100L, tax.cash());

    List<Activity> walkthrough = success("walkthrough");
    Sell sale = assertInstanceOf(Sell.class, walkthrough.get(2));
    assertEquals("50", sale.quantity());
    assertEquals(300000L, sale.cash());
  }

  @Test
  void withdrawalAndDepositSubTypesMapToThoseRecords() {
    Withdrawal withdrawal = assertInstanceOf(Withdrawal.class, success("withdrawal").get(4));
    assertEquals("-800.0000", withdrawal.quantity());
    assertEquals(-80000L, withdrawal.cash());

    List<Activity> subTypes = success("deposit-sub-types");
    assertEquals(50000L, assertInstanceOf(Deposit.class, subTypes.get(0)).cash());
    assertEquals(2000L, assertInstanceOf(Deposit.class, subTypes.get(1)).cash());
  }

  @Test
  void aSalePrintedWithAMinusIsStoredAsAPositiveShareCount() throws Exception {
    List<Activity> activities =
        assertInstanceOf(
                CsvReader.Success.class,
                CsvReader.read(rows("2026-06-01,,,DEMO,,Trade,SELL,,,Stock A,,CAD,-1,10,0,10")))
            .activities();
    Sell sale = assertInstanceOf(Sell.class, activities.get(0));
    assertEquals("1", sale.quantity());
    assertEquals(1000L, sale.cash());
  }

  @Test
  void aBlankCashCellOnAnUnknownRowRefusesTheType() throws Exception {
    CsvReader.Error error =
        assertInstanceOf(
            CsvReader.Error.class,
            CsvReader.read(
                rows("2026-06-01,,,DEMO,,CorporateAction,MERGER,,,Stock A,,CAD,0.5,,,")));
    assertEquals("type", error.code());
    assertEquals("CorporateAction", error.fields().get("type"));
    assertEquals("MERGER", error.fields().get("subType"));
    assertEquals(2, error.fields().get("row"));
  }

  @Test
  void aSplitRowKeepsItsSignedQuantityAndBlankCashIsZero() throws Exception {
    List<Activity> activities =
        assertInstanceOf(
                CsvReader.Success.class,
                CsvReader.read(
                    rows(
                        "2026-06-01,,,DEMO,,CorporateAction,SPLIT,,,Stock A,,,2,,,",
                        "2026-06-01,,,DEMO,,CorporateAction,SPLIT,,,Stock A,,,-1,,,0")))
            .activities();
    Split after = assertInstanceOf(Split.class, activities.get(0));
    Split before = assertInstanceOf(Split.class, activities.get(1));
    assertEquals("2", after.quantity());
    assertEquals("-1", before.quantity());
    assertEquals(0L, after.cash());
    assertEquals("", after.currency());
  }

  @Test
  void aSplitRowWithCashRefusesTheCashCell() throws Exception {
    CsvReader.Error error =
        assertInstanceOf(
            CsvReader.Error.class,
            CsvReader.read(rows("2026-06-01,,,DEMO,,CorporateAction,SPLIT,,,Stock A,,CAD,2,,,5")));
    assertEquals("cell", error.code());
    assertEquals("net_cash_amount", error.fields().get("column"));
    assertEquals(2, error.fields().get("row"));
  }

  @Test
  void aSplitRowNeedsASymbolAndANumberOfShares() throws Exception {
    CsvReader.Error noSymbol =
        assertInstanceOf(
            CsvReader.Error.class,
            CsvReader.read(rows("2026-06-01,,,DEMO,,CorporateAction,SPLIT,,,,,,2,,,")));
    assertEquals("type", noSymbol.code());
    assertEquals("SPLIT", noSymbol.fields().get("subType"));
    CsvReader.Error noQuantity =
        assertInstanceOf(
            CsvReader.Error.class,
            CsvReader.read(
                rows("2026-06-01,,,DEMO,,CorporateAction,CONSOLIDATION,,,Stock A,,,,,,")));
    assertEquals("cell", noQuantity.code());
    assertEquals("quantity", noQuantity.fields().get("column"));
  }

  @Test
  void cashAloneSaysWhichWayMoneyWentAndZeroCashIsSkipped() throws Exception {
    List<Activity> activities =
        assertInstanceOf(
                CsvReader.Success.class,
                CsvReader.read(
                    rows(
                        "2026-06-01,,,DEMO,,BonusPayment,CASHBACK,,,,,CAD,0,,,0",
                        "2026-06-01,,,DEMO,,MoneyMovement,E_TRFOUT,,,,,CAD,5.0000,,,5",
                        "2026-06-02,,,DEMO,,MoneyMovement,EFT,,,,,CAD,,,,0.00",
                        "2026-06-02,,,DEMO,,BonusPayment,CASHBACK,,,,,CAD,,,,-1",
                        "2026-06-03,,,DEMO,,MoneyMovement,E_TRFIN,,,,,CAD,,,,-1")))
            .activities();
    assertEquals(3, activities.size());
    assertEquals(3, assertInstanceOf(Deposit.class, activities.get(0)).sourceRow());
    assertEquals(5, assertInstanceOf(Withdrawal.class, activities.get(1)).sourceRow());
    assertEquals(6, assertInstanceOf(Withdrawal.class, activities.get(2)).sourceRow());
  }

  @Test
  void aSpreadsheetNumberReadsWithoutItsDollarSignAndCommas() throws Exception {
    List<Activity> activities =
        assertInstanceOf(
                CsvReader.Success.class,
                CsvReader.read(
                    rows(
                        "2026-06-01,,,DEMO,,MoneyMovement,EFT,,,,,CAD,,,,\"$1,250.00\"",
                        "2026-06-01,,,DEMO,,Trade,BUY,,,Stock A,,CAD,1,\"$1,250.00\",$0,"
                            + "\"-$1,250.00\"")))
            .activities();
    assertEquals(125000L, assertInstanceOf(Deposit.class, activities.get(0)).cash());
    Buy buy = assertInstanceOf(Buy.class, activities.get(1));
    assertEquals("1250.00", buy.unitPrice());
    assertEquals(-125000L, buy.cash());
  }

  @Test
  void anUnreadableCellRefusesAndNamesTheColumn() throws Exception {
    assertCell("net_cash_amount", rows("2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,\"1,00\""));
    assertCell("net_cash_amount", rows("2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,$-5"));
    assertCell("net_cash_amount", rows("2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,1e3"));
    assertCell("net_cash_amount", rows("2026-06-01,,,DEMO,,Interest,-,,,,,CAD,,,,0.001"));
    assertCell("effective_time", rows("2026-06-01,25:00,,DEMO,,Interest,-,,,,,CAD,,,,1"));
    assertCell("commission", rows("2026-06-01,,,DEMO,,Trade,BUY,,,Stock A,,CAD,1,10,abc,-10"));
    assertCell(
        "transaction_date",
        file(
            "transaction_date,account_id,activity_type,activity_sub_type,symbol,currency,"
                + "quantity,unit_price,net_cash_amount",
            "2026-06-01 10:00:00,DEMO,Interest,-,,CAD,,,1"));
  }

  @Test
  void anyMoneyMovementReadsByItsSignAndARefundIsAFee() throws Exception {
    List<Activity> activities =
        assertInstanceOf(
                CsvReader.Success.class,
                CsvReader.read(
                    rows(
                        "2026-06-01,,,DEMO,,MoneyMovement,,,,,,CAD,,,,5",
                        "2026-06-02,,,DEMO,,MoneyMovement,WD,,,,,CAD,,,,-5",
                        "2026-06-03,,,DEMO,,Refund,-,,,,,CAD,,,,1")))
            .activities();
    assertEquals(500L, assertInstanceOf(Deposit.class, activities.get(0)).cash());
    assertEquals(-500L, assertInstanceOf(Withdrawal.class, activities.get(1)).cash());
    assertEquals(100L, assertInstanceOf(Fee.class, activities.get(2)).cash());
  }

  private static void assertCell(String column, Path activities) {
    CsvReader.Error error = assertInstanceOf(CsvReader.Error.class, CsvReader.read(activities));
    assertEquals("cell", error.code());
    assertEquals(column, error.fields().get("column"));
    assertEquals(2, error.fields().get("row"));
  }

  private static Path rows(String... rows) throws Exception {
    return file(HEADER, rows);
  }

  private static Path bytes(String text, Charset charset) throws Exception {
    Path file = Files.createTempFile("activities", ".csv");
    file.toFile().deleteOnExit();
    Files.write(file, text.getBytes(charset));
    return file;
  }

  private static Path file(String header, String... rows) throws Exception {
    Path file = Files.createTempFile("activities", ".csv");
    file.toFile().deleteOnExit();
    Files.writeString(file, header + "\n" + String.join("\n", rows) + "\n");
    return file;
  }

  private static CsvReader.Error error(String fixture) {
    return assertInstanceOf(CsvReader.Error.class, CsvReader.read(activities(fixture)));
  }

  private static List<Activity> success(String fixture) {
    CsvReader.Success success =
        assertInstanceOf(CsvReader.Success.class, CsvReader.read(activities(fixture)));
    return success.activities();
  }

  private static Path activities(String fixture) {
    Path dir = Path.of("").toAbsolutePath();
    while (dir != null) {
      Path candidate =
          dir.resolve("spec").resolve("fixtures").resolve(fixture).resolve("activities.csv");
      if (Files.exists(candidate)) {
        return candidate;
      }
      dir = dir.getParent();
    }
    throw new IllegalStateException("missing fixture " + fixture);
  }
}
