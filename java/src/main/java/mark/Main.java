package mark;

import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

/**
 * One case folder in, its report as JSON on stdout. A folder of case folders prints one report per
 * line, in name order, so one JVM start runs hundreds of ledgers. A refusal is a report too, so it
 * also exits 0. Only a missing or unreadable folder exits non-zero.
 */
public final class Main {

  private Main() {}

  public static void main(String[] args) {
    if (args.length != 1) {
      System.err.println("usage: java -jar mark.jar <case-folder-or-folder-of-cases>");
      System.exit(2);
    }
    Path input = Path.of(args[0]);
    List<String> lines;
    try {
      lines = Cases.reportLines(input);
    } catch (IOException ex) {
      System.err.println(ex.getMessage());
      System.exit(2);
      return;
    }
    if (lines.isEmpty()) {
      System.err.println("No activities.csv in " + input);
      System.exit(2);
    }
    for (String line : lines) {
      System.out.println(line);
    }
  }
}
