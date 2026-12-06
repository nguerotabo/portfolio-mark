"use client";

import type { Compared, Failure, Fixture, Uploaded } from "../api";
import { AccountChoice, Failed, Refused } from "../notices";
import { isRefusal, type Report } from "../report";
import { ReadSummary, ReportView, SavedReport } from "../report-view";
import {
  type DragEvent,
  type FormEvent,
  type ReactNode,
  useEffect,
  useState,
} from "react";

const UPLOAD_CLOSES =
  "The closes were downloaded for this run, and every value is for the as-of date you chose, so it will not match the Wealthsimple app.";
const FIXTURE_CLOSES = "The closes are the fixture's committed prices.";

type Stage = "compare" | "fixture" | "upload";

/**
 * One page, three steps. Upload a file and Java's read-only report lists its activities. Type a
 * fund and an as-of date, and the report Java writes after the download is the result. When Java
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
  const [failure, setFailure] = useState<{
    at: Stage;
    failure: Failure;
  } | null>(null);
  const [busy, setBusy] = useState<{ at: Stage; text: string } | null>(null);
  const [dragging, setDragging] = useState(false);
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
          setFailure({ at: "fixture", failure: body });
        } else {
          setFixture({ name, report: body.report });
        }
      },
    );
  }, []);

  async function chooseFile(file: File | undefined) {
    if (file === undefined || busy !== null) {
      return;
    }
    setUploaded(null);
    setCompared(null);
    setFailure(null);
    setFund("");
    setAsOf("");
    setBusy({ at: "upload", text: `Reading ${file.name} with Java…` });
    const form = new FormData();
    form.append("file", file);
    const body = await send<Uploaded>("/api/upload", {
      body: form,
      method: "POST",
    });
    setBusy(null);
    if ("problem" in body) {
      setFailure({ at: "upload", failure: body });
    } else {
      setUploaded(body);
    }
  }

  async function chooseAccount(account: string) {
    if (uploaded === null || busy !== null) {
      return;
    }
    setCompared(null);
    setFailure(null);
    setBusy({ at: "upload", text: `Reading account ${account} with Java…` });
    const body = await send<Uploaded>("/api/account", {
      body: JSON.stringify({ account, caseId: uploaded.caseId }),
      headers: { "content-type": "application/json" },
      method: "POST",
    });
    setBusy(null);
    if ("problem" in body) {
      setFailure({ at: "upload", failure: body });
    } else {
      setUploaded(body);
    }
  }

  function drop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    chooseFile(event.dataTransfer.files[0]);
  }

  async function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (uploaded === null) {
      return;
    }
    setCompared(null);
    setFailure(null);
    setBusy({
      at: "compare",
      text: `Downloading prices for ${fund} and every stock in ${uploaded.fileName}, then running Java…`,
    });
    const body = await send<Compared>("/api/compare", {
      body: JSON.stringify({ asOf, caseId: uploaded.caseId, fund }),
      headers: { "content-type": "application/json" },
      method: "POST",
    });
    setBusy(null);
    if ("problem" in body) {
      setFailure({ at: "compare", failure: body });
    } else {
      setCompared(body);
    }
  }

  const read =
    uploaded !== null && !isRefusal(uploaded.report) ? uploaded.report : null;
  const lastActivity = read?.activities.at(-1)?.date;
  const accounts = uploaded === null ? null : accountsIn(uploaded);
  const choice = accounts && uploaded !== null && (
    <AccountChoice
      accounts={accounts}
      chosen={uploaded.account ?? null}
      disabled={busy !== null}
      onChoose={chooseAccount}
    />
  );
  const fallback = failure?.failure.fallback;
  const failedAt = (stage: Stage) =>
    failure?.at === stage ? <Failed failure={failure.failure} /> : null;
  const busyAt = (stage: Stage) =>
    busy?.at === stage ? (
      <p aria-live="polite" className="busy">
        <span aria-hidden="true" className="spinner" />
        {busy.text}
      </p>
    ) : null;

  let result: ReactNode = null;
  if (fallback !== undefined) {
    result = <SavedReport fallback={fallback} />;
  } else if (fixture !== null) {
    result = (
      <ReportView
        closes={FIXTURE_CLOSES}
        prices={null}
        report={fixture.report}
      />
    );
  } else if (compared !== null) {
    result = (
      <ReportView
        closes={UPLOAD_CLOSES}
        prices={"prices" in compared ? compared.prices : null}
        report={compared.report}
      />
    );
  }

  return (
    <>
      <header className="masthead">
        <div className="wrap masthead-inner">
          <span className="wordmark">Portfolio Mark</span>
          <span className="masthead-note">
            Your picks against a fund you choose
          </span>
        </div>
      </header>
      <main className="wrap">
        <section className="intro">
          <h1>Did your stock picks beat a simple fund?</h1>
          <p className="muted">
            The same money, on the same dates, in a fund you choose. And which
            picks made the difference.
          </p>
        </section>

        {fixture !== null || failure?.at === "fixture" ? (
          <section className="card banner">
            <p>
              {fixture === null ? (
                "A fixture"
              ) : (
                <>
                  Fixture <code>{fixture.name}</code>
                </>
              )}
              , run with its committed prices. Nothing was downloaded.{" "}
              <a href="/">Upload a file instead.</a>
            </p>
          </section>
        ) : (
          <div className="steps">
            <Step
              done={read !== null}
              number={1}
              open
              title="Upload your activities"
            >
              <label
                className={`drop${dragging ? " over" : ""}${uploaded === null ? "" : " compact"}`}
                onDragLeave={() => setDragging(false)}
                onDragOver={(event) => {
                  event.preventDefault();
                  setDragging(true);
                }}
                onDrop={drop}
              >
                <input
                  accept=".csv,text/csv"
                  className="file"
                  disabled={busy !== null}
                  onChange={(event) => {
                    chooseFile(event.target.files?.[0]);
                    event.target.value = "";
                  }}
                  type="file"
                />
                {uploaded === null ? (
                  <>
                    <span className="drop-main">
                      Choose your activities CSV, or drop it here
                    </span>
                    <span className="small muted">
                      Wealthsimple&apos;s activities export, for one account or
                      several. The file is copied to a temporary folder on the
                      computer running this page. Only its stock symbols leave
                      it, to download prices.
                    </span>
                  </>
                ) : (
                  <span>
                    Using <strong>{uploaded.fileName}</strong>
                    {uploaded.account === undefined ? null : (
                      <>
                        , account <strong>{uploaded.account}</strong>
                      </>
                    )}
                    . <span className="link">Choose another file</span>
                  </span>
                )}
              </label>
              {busyAt("upload")}
              {failedAt("upload")}
              {uploaded !== null && isRefusal(uploaded.report) && (
                <Refused notice={uploaded.report.error}>{choice}</Refused>
              )}
              {read !== null && choice}
              {read !== null && <ReadSummary report={read} />}
            </Step>

            <Step
              done={compared !== null}
              number={2}
              open={read !== null}
              title="Choose a fund and a date"
            >
              <form className="choose" onSubmit={compare}>
                <label className="field">
                  <span className="field-label">Comparison fund</span>
                  <input
                    autoComplete="off"
                    disabled={busy !== null}
                    onChange={(event) =>
                      setFund(event.target.value.toUpperCase())
                    }
                    placeholder="Ticker"
                    required
                    spellCheck={false}
                    value={fund}
                  />
                  <span className="small muted">
                    The fund to measure your picks against. A Canadian listing
                    works without .TO.
                  </span>
                </label>
                <label className="field">
                  <span className="field-label">As-of date</span>
                  <input
                    disabled={busy !== null}
                    onChange={(event) => setAsOf(event.target.value)}
                    required
                    type="date"
                    value={asOf}
                  />
                  <span className="small muted">
                    Everything is valued on this date. It must be before today
                    {lastActivity === undefined
                      ? ""
                      : `, and on or after your last activity, ${lastActivity}`}
                    .
                  </span>
                </label>
                <button
                  className="primary"
                  disabled={busy !== null || fund.trim() === "" || asOf === ""}
                  type="submit"
                >
                  Compare
                </button>
              </form>
              {busyAt("compare")}
            </Step>

            <Step
              done={false}
              number={3}
              open={result !== null || failure?.at === "compare"}
              title={result === null ? "Read the result" : "Your result"}
            />
          </div>
        )}

        {failedAt("compare")}
        {failedAt("fixture")}
        {result}
      </main>
      <footer className="wrap footer">
        Every amount on this page is a field of the report Java wrote. The page
        places and words them, and never computes one.
      </footer>
    </>
  );
}

/** The accounts a person can pick from: an `account` refusal's list, or the list kept after a pick. */
function accountsIn(uploaded: Uploaded): string[] | null {
  const { report } = uploaded;
  if (isRefusal(report) && report.error.code === "account") {
    const listed = report.error.fields.accounts;
    return Array.isArray(listed) ? listed : null;
  }
  return uploaded.accounts ?? null;
}

function Step({
  children,
  done,
  number,
  open,
  title,
}: {
  children?: ReactNode;
  done: boolean;
  number: number;
  open: boolean;
  title: string;
}) {
  return (
    <section
      className={`card step${open ? "" : " closed"}${done ? " done" : ""}`}
    >
      <h2 className="step-title">
        <span aria-hidden="true" className="badge">
          {done ? "✓" : number}
        </span>
        {title}
      </h2>
      {open && children}
    </section>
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
