"""Imports Sunnah.com's HadithTable.sql.gz dump into local SQLite (hadiths.db)."""

import gzip
import sqlite3

GZ_PATH = "HadithTable.sql.gz"
DB_PATH = "hadiths.db"

BSLASH = chr(92)
SQUOTE = chr(39)


def parse_mysql_values(line: str) -> list[tuple]:
    """Parses MySQL INSERT tuple values from a single dump line."""
    rows = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "(":
            i += 1
            row = []
            while i < n:
                while i < n and line[i] in " \t\r\n":
                    i += 1
                if line[i] == SQUOTE:
                    i += 1
                    buf = []
                    while i < n:
                        ch = line[i]
                        if ch == BSLASH:
                            i += 1
                            if i < n:
                                esc = line[i]
                                if esc == "n":
                                    buf.append("\n")
                                elif esc == "r":
                                    buf.append("\r")
                                elif esc == "t":
                                    buf.append("\t")
                                elif esc == "0":
                                    buf.append("\0")
                                else:
                                    buf.append(esc)
                        elif ch == SQUOTE:
                            i += 1
                            break
                        else:
                            buf.append(ch)
                        i += 1
                    row.append("".join(buf))
                elif line[i : i + 4] == "NULL":
                    row.append(None)
                    i += 4
                else:
                    j = i
                    while j < n and line[j] not in ",)":
                        j += 1
                    val = line[i:j].strip()
                    row.append(float(val) if "." in val else int(val))
                    i = j
                while i < n and line[i] in " \t\r\n":
                    i += 1
                if i < n and line[i] == ",":
                    i += 1
                elif i < n and line[i] == ")":
                    i += 1
                    break
            rows.append(tuple(row))
        else:
            i += 1
    return rows


def main():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS hadiths")
    cur.execute(
        """
        CREATE TABLE hadiths (
            collection TEXT NOT NULL,
            bookNumber TEXT NOT NULL,
            babID REAL NOT NULL,
            englishBabNumber TEXT,
            arabicBabNumber TEXT,
            hadithNumber TEXT NOT NULL,
            ourHadithNumber INTEGER NOT NULL,
            arabicURN INTEGER PRIMARY KEY,
            arabicBabName TEXT,
            arabicText TEXT,
            arabicgrade1 TEXT NOT NULL,
            englishURN INTEGER UNIQUE NOT NULL,
            englishBabName TEXT,
            englishText TEXT,
            englishgrade1 TEXT NOT NULL,
            last_updated TEXT,
            xrefs TEXT NOT NULL
        )
        """
    )

    count = 0
    with gzip.open(GZ_PATH, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("("):
                rows = parse_mysql_values(line)
                cur.executemany(
                    "INSERT OR REPLACE INTO hadiths VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    rows,
                )
                count += len(rows)

    cur.execute("CREATE INDEX idx_col_hadith ON hadiths(collection, hadithNumber)")
    cur.execute("CREATE INDEX idx_col_book ON hadiths(collection, bookNumber)")
    conn.commit()
    conn.close()
    print(f"Imported {count} hadiths into {DB_PATH}.")


if __name__ == "__main__":
    main()
