package mark.ledger;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Lines, cells, and columns, shared by the activities reader and the price files. */
public final class Csv {

  private Csv() {}

  public static List<String> readLines(Path file) {
    try {
      return Files.readAllLines(file);
    } catch (IOException ex) {
      throw new UncheckedIOException(ex);
    }
  }

  /** The cells of one line. A quoted cell may hold commas, and {@code ""} inside it is a quote. */
  public static List<String> split(String line) {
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

  /** Each trimmed header name and its index. A repeated name keeps its first column. */
  public static Map<String, Integer> columns(List<String> names) {
    Map<String, Integer> columns = new HashMap<>();
    for (int i = 0; i < names.size(); i++) {
      columns.putIfAbsent(names.get(i).trim(), i);
    }
    return columns;
  }

  /** The trimmed cell, or empty when the row is short or the file has no such column. */
  public static String cell(Map<String, Integer> columns, List<String> cells, String name) {
    Integer index = columns.get(name);
    if (index == null || index >= cells.size()) {
      return "";
    }
    return cells.get(index).trim();
  }
}
