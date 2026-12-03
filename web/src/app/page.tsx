"use client";

import type { Compared, Failure, Fixture, Uploaded } from "../api";
import { isRefusal, type Report } from "../report";
import { Failed, ReportView, SavedReport, SplitRefusals } from "../report-view";
import { type FormEvent, useEffect, useState } from "react";

const UPLOAD_CLOSES =
  "The closes were downloaded for this run, and every value is for the as-of date you chose, so it will not match the Wealthsimple app.";
const FIXTURE_CLOSES = "The closes are the fixture's committed prices.";

/**
 * One page. Upload a file and Java's read-only report fills the transaction table. Type a fund
 * and an as-of date, and the report Java writes after the download fills the rest. When Java
 * cannot run, the last saved report takes its place, under the upload it came from.
 * ?case=<fixture> shows a committed fixture instead, with its own prices and no download.
 */
export default function Page() {
  const [fixture, setFixture] = useState<{
    name: string;
    report: Report;
  } | null>(null);
  const [uploaded, setUploaded] = useState<Uploaded | null>(null);
  const [compared, setCompared] = useState<Compared | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [fund, setFund] = useState("");
  const [asOf, setAsOf] = useState("");

  useEffect(() => {
    const name = new URLSearchParams(window.location.search).get("case");
    if (name === null) {
      return;
    }
    send<Fixture>(`/api/report?case=${encodeURIComponent(name)}`).then(
      (body) => {
        if ("problem" in body) {
          setFailure(body);
        } else {
          setFixture({ name, report: body.report });
        }
      },
    );
  }, []);

  async function chooseFile(file: File | undefined) {
    if (file === undefined) {
      return;
    }
    setUploaded(null);
    setCompared(null);
    setFailure(null);
    setFund("");
    setAsOf("");
    setBusy(`Reading ${file.name} with Java…`);
    const form = new FormData();
    form.append("file", file);
    const body = await send<Uploaded>("/api/upload", {
      body: form,
      method: "POST",
    });
    setBusy(null);
    if ("problem" in body) {
      setFailure(body);
    } else {
      setUploaded(body);
    }
  }

  async function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (uploaded === null) {
      return;
    }
    setCompared(null);
    setFailure(null);
    setBusy(
      `Downloading closes for ${fund} and every symbol in ${uploaded.fileName}, then running Java…`,
    );
    const body = await send<Compared>("/api/compare", {
      body: JSON.stringify({ asOf, caseId: uploaded.caseId, fund }),
      headers: { "content-type": "application/json" },
      method: "POST",
    });
    setBusy(null);
    if ("problem" in body) {
      setFailure(body);
    } else {
      setCompared(body);
    }
  }

  let shown: Report | undefined;
  if (fixture !== null) {
    shown = fixture.report;
  } else if (compared === null) {
    shown = uploaded?.report;
  } else if ("report" in compared) {
    shown = compared.report;
  }
  const prices =
    compared !== null && "prices" in compared ? compared.prices : null;
  const readable = uploaded !== null && !isRefusal(uploaded.report);
  const fallback = failure?.fallback;

  return (
    <main>
      <header>
        <h1>Portfolio Mark</h1>
        <p className="quiet">
          Did your choices beat simply buying a fund you pick, on your own
          dates, and which choices made the difference?
        </p>
      </header>

      {fixture === null ? (
        <section className="controls">
          <label>
            Activities CSV
            <input
              accept=".csv,text/csv"
              disabled={busy !== null}
              onChange={(event) => chooseFile(event.target.files?.[0])}
              type="file"
            />
          </label>
          {readable && (
            <form onSubmit={compare}>
              <label>
                Comparison fund
                <input
                  autoComplete="off"
                  disabled={busy !== null}
                  onChange={(event) =>
                    setFund(event.target.value.toUpperCase())
                  }
                  placeholder="Symbol"
                  required
                  spellCheck={false}
                  value={fund}
                />
              </label>
              <label>
                As-of date
                <input
                  disabled={busy !== null}
                  onChange={(event) => setAsOf(event.target.value)}
                  required
                  type="date"
                  value={asOf}
                />
              </label>
              <button
                disabled={busy !== null || fund.trim() === "" || asOf === ""}
                type="submit"
              >
                Compare
              </button>
            </form>
          )}
        </section>
      ) : (
        <p className="quiet">
          Fixture <code>{fixture.name}</code>, run with its committed prices.
          Nothing was downloaded. <a href="/">Upload a file instead.</a>
        </p>
      )}

      {busy !== null && (
        <p aria-live="polite" className="quiet">
          {busy}
        </p>
      )}
      {failure !== null && <Failed failure={failure} />}
      {compared !== null && "splits" in compared && (
        <SplitRefusals splits={compared.splits} />
      )}
      {fallback !== undefined ? (
        <SavedReport fallback={fallback} />
      ) : (
        shown !== undefined && (
          <ReportView
            closes={fixture === null ? UPLOAD_CLOSES : FIXTURE_CLOSES}
            prices={prices}
            report={shown}
          />
        )
      )}
    </main>
  );
}

async function send<T extends object>(
  url: string,
  init?: RequestInit,
): Promise<Failure | T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (error) {
    return { problem: `The page could not reach its server. ${String(error)}` };
  }
  try {
    return (await response.json()) as Failure | T;
  } catch {
    return {
      problem: `The page's server answered ${response.status} without a report.`,
    };
  }
}
