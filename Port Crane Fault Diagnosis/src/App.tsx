import { useState, type ReactNode } from "react";

type Screen =
  | "signin"
  | "home"
  | "readings"
  | "diagnosis"
  | "repair"
  | "result"
  | "saved"
  | "library"
  | "history";

type IconName =
  | "arrow"
  | "book"
  | "check"
  | "chevron"
  | "clock"
  | "close"
  | "document"
  | "home"
  | "menu"
  | "photo"
  | "plus"
  | "search"
  | "shield"
  | "tool"
  | "warning";

const pathByIcon: Record<IconName, ReactNode> = {
  arrow: (
    <>
      <path d="M5 12h14" />
      <path d="m13 6 6 6-6 6" />
    </>
  ),
  book: (
    <>
      <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z" />
      <path d="M4 5.5v15" />
    </>
  ),
  check: <path d="m5 12 4 4L19 6" />,
  chevron: <path d="m9 18 6-6-6-6" />,
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </>
  ),
  close: (
    <>
      <path d="m7 7 10 10" />
      <path d="m17 7-10 10" />
    </>
  ),
  document: (
    <>
      <path d="M6 3h8l4 4v14H6z" />
      <path d="M14 3v5h4M9 13h6M9 17h5" />
    </>
  ),
  home: (
    <>
      <path d="m3 11 9-8 9 8" />
      <path d="M5 10v11h14V10M9 21v-7h6v7" />
    </>
  ),
  menu: (
    <>
      <path d="M4 7h16M4 12h16M4 17h16" />
    </>
  ),
  photo: (
    <>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <circle cx="9" cy="10" r="2" />
      <path d="m21 15-5-4-7 8" />
    </>
  ),
  plus: (
    <>
      <path d="M12 5v14M5 12h14" />
    </>
  ),
  search: (
    <>
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-4-4" />
    </>
  ),
  shield: (
    <>
      <path d="M12 3 5 6v5c0 4.8 2.9 8.2 7 10 4.1-1.8 7-5.2 7-10V6z" />
      <path d="m9 12 2 2 4-5" />
    </>
  ),
  tool: (
    <>
      <path d="M14.5 6.5a4 4 0 0 0-5-5L7 4l3 3 2.5-2.5a4 4 0 0 0 5 5L9 18l-3 3-3-3 3-3z" />
    </>
  ),
  warning: (
    <>
      <path d="M12 3 2.8 20h18.4z" />
      <path d="M12 9v4M12 17h.01" />
    </>
  ),
};

function Icon({ name, size = 22 }: { name: IconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {pathByIcon[name]}
    </svg>
  );
}

const stages = [
  ["readings", "Readings"],
  ["diagnosis", "Diagnosis"],
  ["repair", "Repair"],
  ["result", "Result"],
  ["saved", "Report"],
] as const;

const stageIndex = (screen: Screen) => stages.findIndex(([key]) => key === screen);

function Button({
  children,
  onClick,
  kind = "primary",
  disabled = false,
  icon,
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  kind?: "primary" | "secondary" | "quiet" | "danger";
  disabled?: boolean;
  icon?: IconName;
  type?: "button" | "submit";
}) {
  return (
    <button className={`button button-${kind}`} onClick={onClick} disabled={disabled} type={type}>
      {icon && <Icon name={icon} size={19} />}
      <span>{children}</span>
    </button>
  );
}

function SignIn({ onContinue }: { onContinue: () => void }) {
  return (
    <main className="signin-page">
      <div className="signin-brand">
        <Brand light />
        <div className="signin-message">
          <span className="eyebrow light">Offline fault diagnosis</span>
          <h1>
            Clear decisions.
            <br />
            Safer repairs.
          </h1>
          <p>Practical guidance for technicians repairing port-crane inverters.</p>
        </div>
        <div className="offline-pill">
          <span /> Ready to work offline
        </div>
      </div>
      <div className="signin-panel">
        <div className="signin-form-wrap">
          <span className="eyebrow">Secure access</span>
          <h2>Welcome back</h2>
          <p className="subtext">Sign in to continue to PortLens.</p>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              onContinue();
            }}
          >
            <label>
              Username
              <input defaultValue="tech1" autoComplete="username" />
            </label>
            <label>
              Password
              <input type="password" autoComplete="current-password" placeholder="Your password" />
            </label>
            <Button type="submit">
              Sign in <Icon name="arrow" size={19} />
            </Button>
          </form>
          <div className="notice-card">
            <div className="notice-icon">
              <Icon name="shield" />
            </div>
            <div>
              <strong>Before you continue</strong>
              <p>
                PortLens suggests likely causes and approved repair steps. It does not replace your
                judgement or safety rules.
              </p>
            </div>
          </div>
          <p className="signin-help">Need an account? Ask the person who runs PortLens at your site.</p>
        </div>
      </div>
    </main>
  );
}

function Brand({ light = false }: { light?: boolean }) {
  return (
    <div className={`brand ${light ? "brand-light" : ""}`}>
      <span className="brand-mark">
        <span />
        <span />
        <span />
      </span>
      <span>PortLens</span>
    </div>
  );
}

function AppShell({
  screen,
  setScreen,
  children,
}: {
  screen: Screen;
  setScreen: (screen: Screen) => void;
  children: ReactNode;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const go = (next: Screen) => {
    setScreen(next);
    setMenuOpen(false);
  };
  return (
    <div className="app-shell">
      <header className="topbar">
        <button
          className="mobile-menu"
          onClick={() => setMenuOpen(!menuOpen)}
          aria-label="Open navigation"
        >
          <Icon name="menu" />
        </button>
        <Brand />
        <div className="topbar-right">
          <span className="sync-state">
            <span /> Available offline
          </span>
          <span className="divider" />
          <button className="user-chip" aria-label="Open profile">
            <span>T1</span>
            <b>tech1 · Technician</b>
            <Icon name="chevron" size={16} />
          </button>
        </div>
      </header>
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <nav>
          <button className={screen === "home" ? "active" : ""} onClick={() => go("home")}>
            <Icon name="home" />
            Home
          </button>
          <button
            className={stages.some(([key]) => key === screen) ? "active" : ""}
            onClick={() => go("readings")}
          >
            <Icon name="plus" />
            New incident
          </button>
          <button className={screen === "library" ? "active" : ""} onClick={() => go("library")}>
            <Icon name="book" />
            Knowledge library
          </button>
          <button className={screen === "history" ? "active" : ""} onClick={() => go("history")}>
            <Icon name="clock" />
            History
          </button>
        </nav>
        <div className="side-footer">
          <div className="side-status">
            <span className="status-dot" />
            <div>
              <b>Saved on this device</b>
              <small>Last checked 4 minutes ago</small>
            </div>
          </div>
          <button onClick={() => go("signin")}>Sign out</button>
        </div>
      </aside>
      {menuOpen && (
        <button
          className="menu-scrim"
          onClick={() => setMenuOpen(false)}
          aria-label="Close navigation"
        />
      )}
      <main className="workspace">{children}</main>
    </div>
  );
}

function PageHeading({
  eyebrow,
  title,
  detail,
  actions,
}: {
  eyebrow?: string;
  title: string;
  detail?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        {eyebrow && <span className="eyebrow">{eyebrow}</span>}
        <h1>{title}</h1>
        {detail && <p>{detail}</p>}
      </div>
      {actions && <div className="heading-actions">{actions}</div>}
    </div>
  );
}

function Stepper({ screen, setScreen }: { screen: Screen; setScreen: (screen: Screen) => void }) {
  const current = stageIndex(screen);
  return (
    <div className="stepper" aria-label="Incident progress">
      {stages.map(([key, label], index) => (
        <button
          key={key}
          className={`${index === current ? "current" : ""} ${index < current ? "complete" : ""}`}
          onClick={() => setScreen(key)}
        >
          <span>{index < current ? <Icon name="check" size={16} /> : index + 1}</span>
          <b>{label}</b>
        </button>
      ))}
    </div>
  );
}

function IncidentLayout({
  screen,
  setScreen,
  children,
}: {
  screen: Screen;
  setScreen: (screen: Screen) => void;
  children: ReactNode;
}) {
  return (
    <>
      <PageHeading
        eyebrow="Active incident"
        title="CR-01 · fault T01"
        detail="PL-CR01 crane inverter · Inverter overheat · Opened by tech1"
        actions={<span className="draft-pill">Saved on the server</span>}
      />
      <Stepper screen={screen} setScreen={setScreen} />
      {children}
    </>
  );
}

const todayLabel = new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });

function Home({ setScreen }: { setScreen: (screen: Screen) => void }) {
  return (
    <>
      <PageHeading eyebrow={todayLabel} title="Good morning" detail="What would you like to work on?" />
      <section className="new-incident-card">
        <div className="new-icon">
          <Icon name="tool" size={27} />
        </div>
        <div className="new-copy">
          <h2>New incident</h2>
          <p>Pick the equipment and the fault code on its screen. Already fixed it? You can record the repair straight away.</p>
        </div>
        <div className="field-pair">
          <label>
            Equipment
            <select defaultValue="CR-01">
              <option value="CR-01">CR-01 (PL-CR01)</option>
              <option value="CR-02">CR-02 (PL-CR01)</option>
              <option value="ST-01">ST-01 (PL-ST01)</option>
            </select>
          </label>
          <label>
            Fault code
            <select defaultValue="T01">
              <option>T01</option>
              <option>C01</option>
              <option>V01</option>
            </select>
          </label>
        </div>
        <Button onClick={() => setScreen("readings")}>
          Open incident <Icon name="arrow" size={19} />
        </Button>
      </section>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <span className="number-tag">?</span>
            <div>
              <h2>No fault code? Describe what you see</h2>
              <p>Type the symptom, pick a reading or take a photo. PortLens points to the part and the fault.</p>
            </div>
          </div>
        </div>
        <label>
          What do you see, hear or smell?
          <textarea defaultValue="The fan on the drive cabinet is not turning and the cabinet is hot." />
        </label>
        <button className="upload-box small">
          <Icon name="photo" size={24} />
          <span>
            <b>Or add a photo</b>
            <small>Of the inverter screen or of the part itself</small>
          </span>
          <Icon name="plus" />
        </button>
        <div className="check-banner">
          <Icon name="search" />
          <div>
            <h3>Most likely: Cooling fan — fault T01 (Inverter overheat)</h3>
            <p>Because Cooling fan: stopped (read from your description, please check).</p>
            <Button onClick={() => setScreen("readings")}>
              Open an incident for this fault <Icon name="arrow" size={18} />
            </Button>
          </div>
        </div>
      </section>
      <section className="section-block">
        <div className="section-title">
          <div>
            <span className="eyebrow">From your site</span>
            <h2>Frequent faults</h2>
          </div>
          <button onClick={() => setScreen("library")}>
            View knowledge library <Icon name="arrow" size={17} />
          </button>
        </div>
        <div className="fault-grid">
          <button className="fault-card" onClick={() => setScreen("readings")}>
            <span className="fault-symbol">T01</span>
            <div>
              <h3>PL-CR01 T01</h3>
              <p>Inverter overheat</p>
              <span>Seen 12 times</span>
            </div>
            <Icon name="chevron" />
          </button>
          <button className="fault-card" onClick={() => setScreen("library")}>
            <span className="fault-symbol repair-symbol">
              <Icon name="tool" />
            </span>
            <div>
              <h3>Replace the cooling fan</h3>
              <p>Proven fix · Cooling fan failure</p>
              <span>Fixed 5 times</span>
            </div>
            <Icon name="chevron" />
          </button>
        </div>
      </section>
      <section className="recent-row">
        <div className="recent-copy">
          <span className="eyebrow">Continue working</span>
          <h2>Open incident</h2>
        </div>
        <button className="recent-card" onClick={() => setScreen("result")}>
          <span className="state-chip amber">Result not recorded</span>
          <div>
            <b>CR-02 · fault T01</b>
            <small>Repair recorded by tech2 · 38 minutes ago</small>
          </div>
          <Icon name="chevron" />
        </button>
      </section>
    </>
  );
}

function Readings({ setScreen }: { setScreen: (screen: Screen) => void }) {
  return (
    <IncidentLayout screen="readings" setScreen={setScreen}>
      <div className="content-grid">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <span className="number-tag">1</span>
              <div>
                <h2>Readings before the repair</h2>
                <p>Type them in or take a photo of the inverter screen. You can also add them after the repair.</p>
              </div>
            </div>
            <Button kind="secondary" icon="plus">
              Add reading
            </Button>
          </div>
          <div className="reading-list">
            <div>
              <span className="reading-icon stopped">
                <Icon name="close" size={18} />
              </span>
              <p>
                <b>Cooling fan</b>
                <span>stopped</span>
              </p>
              <button>Edit</button>
            </div>
            <div>
              <span className="reading-icon">
                <Icon name="check" size={18} />
              </span>
              <p>
                <b>Ambient temperature</b>
                <span>32 C</span>
              </p>
              <button>Edit</button>
            </div>
            <div>
              <span className="reading-icon">
                <Icon name="check" size={18} />
              </span>
              <p>
                <b>Output current</b>
                <span>85% · read from photo, needs checking</span>
              </p>
              <button>Edit</button>
            </div>
          </div>
          <button className="upload-box">
            <Icon name="photo" size={26} />
            <span>
              <b>Add a photo of the screen</b>
              <small>Readings found in the photo must be checked by you before they can rule anything out</small>
            </span>
            <Icon name="plus" />
          </button>
        </section>
        <aside>
          <div className="check-banner">
            <Icon name="warning" />
            <div>
              <h3>Please check this reading</h3>
              <p>Output current: 85% was read from a photo. Is it correct?</p>
              <Button kind="secondary">This one is correct</Button>
            </div>
          </div>
          <div className="side-note">
            <h3>Next</h3>
            <p>Run the diagnosis for likely causes, or record a repair you have already done.</p>
            <Button onClick={() => setScreen("diagnosis")}>
              Run diagnosis <Icon name="arrow" size={19} />
            </Button>
            <button className="text-button" onClick={() => setScreen("repair")}>
              Already fixed it? Record the repair
            </button>
          </div>
        </aside>
      </div>
    </IncidentLayout>
  );
}

const causes = [
  {
    state: "most likely",
    tone: "green",
    title: "Cooling fan failure",
    text: "The fan is stopped while temperature and current are normal.",
    reasons: [
      ["Cooling fan: stopped", "fits this cause"],
      ["Ambient temperature: 32 C", "fits this cause"],
    ],
    past: "Confirmed and fixed 3 times under matching conditions.",
  },
  {
    state: "unlikely",
    tone: "grey",
    title: "Clogged intake filter",
    text: "A clogged filter would not stop the fan.",
    reasons: [["Cooling fan: stopped", "does not fit this cause"]],
    past: "",
  },
  {
    state: "unlikely",
    tone: "grey",
    title: "High ambient temperature",
    text: "The room is not hot enough to explain the fault.",
    reasons: [["Ambient temperature: 32 C", "does not fit this cause"]],
    past: "",
  },
  {
    state: "unlikely",
    tone: "grey",
    title: "Sustained overload operation",
    text: "The current is within the normal range.",
    reasons: [["Output current: 85%", "does not fit this cause"]],
    past: "",
  },
];

function Diagnosis({ setScreen }: { setScreen: (screen: Screen) => void }) {
  const [openCause, setOpenCause] = useState(0);
  return (
    <IncidentLayout screen="diagnosis" setScreen={setScreen}>
      <div className="diagnosis-callout">
        <div className="diagnosis-check">
          <Icon name="check" size={26} />
        </div>
        <div>
          <span>Diagnosis</span>
          <h2>Most likely cause: Cooling fan failure.</h2>
          <p>Based on the readings below and the approved documentation for this model.</p>
        </div>
      </div>
      <div className="diagnosis-layout">
        <section>
          <div className="section-title compact">
            <div>
              <span className="eyebrow">Compare the evidence</span>
              <h2>Possible causes</h2>
            </div>
            <span className="plain-note">Ordered by how well the readings fit</span>
          </div>
          <div className="cause-list">
            {causes.map((cause, index) => (
              <article
                className={`cause-card ${openCause === index ? "open" : ""}`}
                key={cause.title}
              >
                <button
                  className="cause-summary"
                  onClick={() => setOpenCause(openCause === index ? -1 : index)}
                >
                  <span className={`cause-rank ${cause.tone}`}>{index + 1}</span>
                  <span className="cause-title">
                    <span className={`state-chip ${cause.tone}`}>{cause.state}</span>
                    <b>{cause.title}</b>
                    <small>{cause.text}</small>
                  </span>
                  <span className="expand">{openCause === index ? "−" : "+"}</span>
                </button>
                {openCause === index && (
                  <div className="cause-detail">
                    {cause.reasons.map(([reading, fit]) => (
                      <div className="reason-line" key={reading}>
                        <span>
                          <Icon name={fit.startsWith("does not") ? "close" : "check"} size={17} />
                        </span>
                        <p>
                          <b>{reading}</b>
                          <small>{fit}</small>
                        </p>
                      </div>
                    ))}
                    {cause.past && (
                      <div className="past-line">
                        <Icon name="clock" size={18} />
                        <span>{cause.past}</span>
                      </div>
                    )}
                  </div>
                )}
              </article>
            ))}
          </div>
          <div className="past-repairs">
            <h2>Past repairs considered</h2>
            <div>
              <span className="reading-icon">
                <Icon name="check" size={17} />
              </span>
              <p>
                <b>Verified before under the same conditions: 'Replace the cooling fan' fixed it (3 times).</b>
                <small>Reports PL-2026-00012, PL-2026-00031, PL-2026-00047</small>
              </p>
            </div>
            <div>
              <span className="reading-icon neutral">
                <Icon name="close" size={17} />
              </span>
              <p>
                <b>Not used: a past repair was on a different equipment model.</b>
                <small>Replace the cooling fan (general-purpose model) · ST-01</small>
              </p>
            </div>
            <div>
              <span className="reading-icon stopped">
                <Icon name="close" size={17} />
              </span>
              <p>
                <b>Not used: a past repair was withdrawn by a records manager.</b>
                <small>Reset the inverter · did not help</small>
              </p>
            </div>
          </div>
        </section>
        <aside className="procedure-card">
          <span className="eyebrow light-blue">Approved procedure</span>
          <h2>Replace the cooling fan</h2>
          <p>Safety first: work permit issued, power isolated and locked out.</p>
          <ol>
            <li>
              <span>1</span>
              <div>
                <b>Remove the fan cover</b>
              </div>
            </li>
            <li>
              <span>2</span>
              <div>
                <b>Replace the fan unit</b>
              </div>
            </li>
            <li>
              <span>3</span>
              <div>
                <b>Run a test operation and confirm heatsink temperature</b>
              </div>
            </li>
          </ol>
          <Button onClick={() => setScreen("repair")}>
            Record the repair <Icon name="arrow" size={19} />
          </Button>
          <button className="text-button" onClick={() => setScreen("repair")}>
            I did a different repair
          </button>
        </aside>
      </div>
    </IncidentLayout>
  );
}

function Repair({ setScreen }: { setScreen: (screen: Screen) => void }) {
  const checks = ["Work permit issued", "Power isolated and locked out"];
  const [checked, setChecked] = useState<boolean[]>([true, true]);
  const [repair, setRepair] = useState("Replace the cooling fan");
  return (
    <IncidentLayout screen="repair" setScreen={setScreen}>
      <div className="single-column">
        <section className="panel form-panel">
          <span className="eyebrow">Repair record</span>
          <h2>What was done</h2>
          <p className="large-subtext">
            Record the repair after you finish. Pick it from the list when it matches; describe it only if it does not.
          </p>
          <label>
            Repair carried out
            <select value={repair} onChange={(event) => setRepair(event.target.value)}>
              <option>Replace the cooling fan</option>
              <option>Clean or replace the intake filter</option>
              <option>Improve enclosure ventilation</option>
              <option>Review the load schedule</option>
              <option value="other">Something else (describe)</option>
            </select>
          </label>
          {repair === "other" && (
            <label>
              Describe the repair
              <textarea placeholder="For example: cleaned dust off the heatsink fins" />
            </label>
          )}
          {repair === "Replace the cooling fan" && (
            <>
              <span className="eyebrow">Safety checks you did</span>
              <div className="checklist">
                {checks.map((text, index) => (
                  <label key={text} className={checked[index] ? "checked" : ""}>
                    <input
                      type="checkbox"
                      checked={checked[index]}
                      onChange={() =>
                        setChecked((values) => values.map((value, i) => (i === index ? !value : value)))
                      }
                    />
                    <span>
                      <Icon name="check" size={18} />
                    </span>
                    {text}
                  </label>
                ))}
              </div>
            </>
          )}
          <p className="large-subtext">Recorded as tech1 (signed in). Time is added automatically.</p>
          <button className="upload-box small">
            <Icon name="photo" size={24} />
            <span>
              <b>Add a photo after the repair</b>
              <small>Optional</small>
            </span>
            <Icon name="plus" />
          </button>
          <div className="form-actions">
            <Button kind="secondary" onClick={() => setScreen("diagnosis")}>
              Back
            </Button>
            <Button onClick={() => setScreen("result")}>
              Save repair <Icon name="arrow" size={18} />
            </Button>
          </div>
        </section>
      </div>
    </IncidentLayout>
  );
}

function Result({ setScreen }: { setScreen: (screen: Screen) => void }) {
  const [answer, setAnswer] = useState("Yes, the fault is gone");
  const [cause, setCause] = useState("Cooling fan failure");
  return (
    <IncidentLayout screen="result" setScreen={setScreen}>
      <div className="single-column">
        <section className="panel form-panel">
          <span className="eyebrow">Repair result</span>
          <h2>Did it work?</h2>
          <p className="large-subtext">Check the equipment after the repair and record what you see.</p>
          <div className="choice-grid">
            {["Yes, the fault is gone", "No, it did not help", "Not clear yet"].map((option) => (
              <button
                key={option}
                className={answer === option ? "selected" : ""}
                onClick={() => setAnswer(option)}
              >
                <span>{answer === option && <Icon name="check" size={18} />}</span>
                {option}
              </button>
            ))}
          </div>
          <label>
            Confirmed cause
            <select value={cause} onChange={(event) => setCause(event.target.value)}>
              <option>Cooling fan failure</option>
              <option>Clogged intake filter</option>
              <option>High ambient temperature</option>
              <option>Sustained overload operation</option>
              <option value="other">Something else (describe)</option>
              <option value="none">Not confirmed</option>
            </select>
          </label>
          {cause === "other" && (
            <label>
              Describe the cause you found
              <input placeholder="For example: dust on the heatsink fins" />
            </label>
          )}
          <div className="field-pair two">
            <label>
              Reading after the repair
              <select defaultValue="Cooling fan">
                <option>Cooling fan</option>
                <option>Heatsink temperature</option>
              </select>
            </label>
            <label>
              Value
              <input defaultValue="running" />
            </label>
          </div>
          {answer === "Not clear yet" && (
            <div className="error-banner">
              <Icon name="warning" size={19} />
              Results that are not clear stay in the history but are not turned into reusable knowledge.
            </div>
          )}
          <div className="form-actions">
            <Button kind="secondary" onClick={() => setScreen("repair")}>
              Back
            </Button>
            <Button onClick={() => setScreen("saved")}>
              Save result and issue report <Icon name="arrow" size={18} />
            </Button>
          </div>
        </section>
      </div>
    </IncidentLayout>
  );
}

function Saved({ setScreen }: { setScreen: (screen: Screen) => void }) {
  return (
    <IncidentLayout screen="saved" setScreen={setScreen}>
      <div className="saved-card">
        <div className="saved-mark">
          <Icon name="check" size={34} />
        </div>
        <span className="eyebrow">Result verified</span>
        <h2>Report PL-2026-00052 issued</h2>
        <p>
          The report is filled from the recorded data, stored on the server and never edited. Opening it checks that
          the file still matches the record.
        </p>
        <div className="saved-actions">
          <Button icon="document">Open report</Button>
        </div>
        <div className="knowledge-box">
          <Icon name="book" />
          <div>
            <b>Save as knowledge</b>
            <p>
              A records manager who did not do this repair can save it. If the same repair already exists, it only
              adds one more confirmed case and this report number.
            </p>
            <strong>Matches existing knowledge: 'Replace the cooling fan' (3 confirmed cases).</strong>
          </div>
          <Button kind="secondary" onClick={() => setScreen("library")}>
            Save for reuse
          </Button>
        </div>
        <div className="saved-actions">
          <Button onClick={() => setScreen("home")}>Return home</Button>
          <Button kind="quiet" onClick={() => setScreen("history")}>
            View full record
          </Button>
        </div>
      </div>
    </IncidentLayout>
  );
}

const libraryRows = [
  ["PL-CR01 T01", "Replace the cooling fan", "Fixed it", "3", "PL-2026-00012, 00031, 00047", "tech1, tech2", "In use", "green"],
  ["PL-CR01 T01", "Improve enclosure ventilation", "Fixed it", "2", "PL-2026-00019, 00040", "tech3", "In use", "green"],
  ["PL-CR01 T01", "Clean the heatsink fins", "Fixed it", "1", "PL-2026-00044", "tech2", "Waiting for review", "amber"],
  ["PL-CR01 T01", "Replace the cooling fan", "Fixed it", "2", "PL-2026-00008, 00021", "tech1", "On hold · came back 2×", "amber"],
  ["PL-CR01 T01", "Reset the inverter", "Did not help", "1", "PL-2026-00036", "tech4", "Withdrawn", "red"],
];

function Library() {
  return (
    <>
      <PageHeading
        eyebrow="Shared site knowledge"
        title="Knowledge library"
        detail="Only verified repairs become knowledge. Repeats add confirmed cases instead of new entries."
      />
      <div className="toolbar">
        <label>
          <Icon name="search" size={19} />
          <input placeholder="Search faults and repairs" />
        </label>
        <select>
          <option>All states</option>
          <option>In use</option>
          <option>Waiting for review</option>
          <option>On hold</option>
          <option>Withdrawn</option>
        </select>
      </div>
      <section className="table-card">
        <div className="table-head">
          <span>Fault</span>
          <span>Repair</span>
          <span>Result</span>
          <span>Cases</span>
          <span>Reports</span>
          <span>Done by</span>
          <span>State</span>
          <span />
        </div>
        {libraryRows.map(([fault, repair, result, cases, reports, doneBy, state, tone], index) => (
          <div className="table-row" key={index}>
            <span data-label="Fault">
              <b>{fault}</b>
            </span>
            <span data-label="Repair">{repair}</span>
            <span data-label="Result">{result}</span>
            <span data-label="Cases">{cases}</span>
            <span data-label="Reports">{reports}</span>
            <span data-label="Done by">{doneBy}</span>
            <span data-label="State">
              <span className={`state-chip ${tone}`}>{state}</span>
            </span>
            <span>
              {(state === "Waiting for review" || state.startsWith("On hold")) && (
                <button className="withdraw">Approve</button>
              )}
              {state !== "Withdrawn" && <button className="withdraw">Withdraw</button>}
            </span>
          </div>
        ))}
      </section>
      <p className="table-note">
        <Icon name="shield" size={17} />
        Only knowledge marked “In use” is offered, and only when the equipment model and conditions match.
        Withdrawn knowledge stays in the history but is never used again.
      </p>
    </>
  );
}

function History() {
  const events = [
    ["10:41", "Saved as reusable knowledge", "Added as another confirmed case of 'Replace the cooling fan'.", "green", "rev2"],
    ["10:36", "Report issued", "Report PL-2026-00052 stored.", "blue", "tech1"],
    ["10:36", "Repair result verified", "Cooling fan running. The fault is gone.", "green", "tech1"],
    ["10:24", "Repair recorded", "Replace the cooling fan. Safety checks: work permit, power isolated.", "blue", "tech1"],
    ["09:48", "Diagnosis updated", "Cooling fan failure is the most likely cause.", "blue", "tech1"],
    ["09:44", "Reading recorded", "Cooling fan: stopped. Ambient temperature: 32 C.", "grey", "tech1"],
    ["09:42", "Incident opened", "CR-01 · fault T01.", "grey", "tech1"],
  ];
  return (
    <>
      <PageHeading
        eyebrow="Complete activity record"
        title="History"
        detail="Every change is recorded with the person and time, in the order it happened."
        actions={
          <Button kind="secondary" icon="document">
            Open report
          </Button>
        }
      />
      <div className="intact-banner">
        <Icon name="shield" />
        <div>
          <b>All records are intact.</b>
          <span>Each record is chained to the one before it, so any later change would show here.</span>
        </div>
      </div>
      <section className="history-card">
        <div className="history-head">
          <div>
            <span className="eyebrow">Incident</span>
            <h2>CR-01 · fault T01</h2>
          </div>
          <span className="state-chip green">Closed · report PL-2026-00052</span>
        </div>
        <div className="timeline">
          {events.map(([time, title, description, tone, who], index) => (
            <div className="timeline-row" key={index}>
              <time>{time}</time>
              <span className={`timeline-dot ${tone}`} />
              <div>
                <b>{title}</b>
                <p>{description}</p>
                <small>{who}</small>
              </div>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}

export default function App() {
  const [screen, setScreen] = useState<Screen>("signin");
  if (screen === "signin") return <SignIn onContinue={() => setScreen("home")} />;
  return (
    <AppShell screen={screen} setScreen={setScreen}>
      {screen === "home" && <Home setScreen={setScreen} />}
      {screen === "readings" && <Readings setScreen={setScreen} />}
      {screen === "diagnosis" && <Diagnosis setScreen={setScreen} />}
      {screen === "repair" && <Repair setScreen={setScreen} />}
      {screen === "result" && <Result setScreen={setScreen} />}
      {screen === "saved" && <Saved setScreen={setScreen} />}
      {screen === "library" && <Library />}
      {screen === "history" && <History />}
    </AppShell>
  );
}
