import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type {
  AssistantCommandOut,
  InstructionsOut,
} from "../../api/generated/model";
import { ReadAgain } from "../../test/ReadAgain";
import { mockApi, renderScreen } from "../../test/render";
import { AssistantPanel } from "./Assistant";
import { AsManager } from "./test-utils";

const command: AssistantCommandOut = {
  id: "cmd1",
  text: "Ania i Kasia nie razem",
  status: "ready",
  reply: "Proponuję osobne zmiany.",
  question: null,
  changes: [{ title: "Ania i Kasia", text: "osobno, nie na tej samej zmianie.", before: "" }],
  effects: [],
  already: [],
  warnings: [],
  info: [],
  lines: [],
  notes: [],
  can_apply: true,
  to_confirm: [],
  informational: false,
  created_at: new Date().toISOString(),
  expires_at: new Date(Date.now() + 86_400_000).toISOString(),
  rule_set_id: "set1",
  period_label: "Grudzień 2026",
  consumed_at: null,
  outcome: [],
  has_hours: false,
  hours_only: false,
  has_invites: false,
  has_availability: false,
  shifts_in: null,
  has_reminder: false,
  asks_availability: false,
  decides_claims: false,
  changes_company_rules: false,
  changes_days: false,
  outside_agreements: false,
  file_name: null,
  changes_agreements: true,
  arranges: false,
  run_id: null,
};
const instructions = (
  items: { id: string; text: string; active: boolean }[] = [],
  enabled = true,
): InstructionsOut => ({
  assistant_enabled: enabled,
  items,
  rule_set_id: "set1",
  period_id: "p1",
  period_label: "Grudzień 2026",
  period_requested: true,
  consumed_at: null,
  closed: false,
  rules: [],
});
const panel = (readOnly = false) =>
  renderScreen(
    <AsManager readOnly={readOnly}>
      <AssistantPanel locationId="l1" />
    </AsManager>,
  );

const SAVED = "Zapisane w ustaleniach. Tam możesz je zmienić albo usunąć.";
const NOTHING_CHANGED = "Propozycja odrzucona. Nic się nie zmieniło.";

/** `says`: the sentences the server puts under a plan once it is accepted or rejected (`outcome`). */
function chatApi(
  initial: AssistantCommandOut[] = [],
  agreements: Partial<InstructionsOut> = {},
  says: { applied?: string[]; dismissed?: string[] } = {},
) {
  let rows = [...initial];
  const calls = mockApi((method, path, body) => {
    if (path.endsWith("/instructions"))
      return [200, { ...instructions(), ...agreements }];
    if (path === "/api/locations/l1/assistant-commands") {
      if (method === "GET") return [200, rows];
      const row = {
        ...command,
        id: `cmd${rows.length + 1}`,
        text: (body as { text: string }).text,
      };
      rows = [...rows, row];
      return [201, row];
    }
    if (path.endsWith("/apply") || path.endsWith("/dismiss")) {
      const id = path.split("/")[3];
      rows = rows.map((row) =>
        row.id === id
          ? {
              ...row,
              status: path.endsWith("/apply") ? "applied" : "dismissed",
              can_apply: false,
              outcome: path.endsWith("/apply")
                ? (says.applied ?? [SAVED])
                : (says.dismissed ?? [
                    "Propozycja odrzucona. Ustawienia pozostały bez zmian.",
                  ]),
            }
          : row,
      );
      return [200, rows.find((row) => row.id === id)];
    }
    return [404, { detail: "Nie znaleziono." }];
  });
  return calls;
}

describe("Assistant chat", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("retains the message and proposal after acceptance, and does not apply before the click", async () => {
    const calls = chatApi();
    panel();
    fireEvent.change(await screen.findByLabelText("Twoja wiadomość"), {
      target: { value: command.text },
    });
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Wyślij wiadomość" }),
      ).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Wyślij wiadomość" }));
    expect(await screen.findByText(command.changes[0].text)).toBeInTheDocument();
    expect(calls.some((c) => c.url.endsWith("/apply"))).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Zatwierdź zmiany" }));
    expect(
      await screen.findByText(/Zapisane w ustaleniach/),
    ).toBeInTheDocument();
    expect(screen.getByText(command.text)).toBeInTheDocument();
    expect(screen.getByText(command.changes[0].text)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Zatwierdź zmiany" }),
    ).not.toBeInTheDocument();
  });

  it("loads prior replies and keeps successive messages after reopening", async () => {
    chatApi([
      {
        ...command,
        can_apply: false,
        informational: true,
        changes: [],
        reply: "Odpoczynek między zmianami określa minimalną przerwę.",
      },
    ]);
    const first = panel();
    expect(
      await screen.findByText(
        "Odpoczynek między zmianami określa minimalną przerwę.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Asystent może się pomylić/)).toBeNull();
    fireEvent.change(screen.getByLabelText("Twoja wiadomość"), {
      target: { value: "A Kasia?" },
    });
    fireEvent.keyDown(screen.getByLabelText("Twoja wiadomość"), {
      key: "Enter",
    });
    expect(await screen.findByText("A Kasia?")).toBeInTheDocument();
    expect(
      screen.getByText("Odpoczynek między zmianami określa minimalną przerwę."),
    ).toBeInTheDocument();
    first.unmount();
    panel();
    expect(await screen.findByText("A Kasia?")).toBeInTheDocument();
    expect(
      screen.getByText("Odpoczynek między zmianami określa minimalną przerwę."),
    ).toBeInTheDocument();
  });

  it("prefills a suggestion without submitting it, and Shift+Enter does not send", async () => {
    const calls = chatApi();
    panel();
    const starter = await screen.findByRole("button", {
      name: "Ustal odpoczynek",
    });
    await waitFor(() => expect(starter).toBeEnabled());
    fireEvent.click(starter);
    const field = screen.getByLabelText("Twoja wiadomość");
    expect(field).toHaveValue(
      "Ustaw co najmniej 11 godzin odpoczynku między zmianami.",
    );
    fireEvent.keyDown(field, { key: "Enter", shiftKey: true });
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("preserves the draft after a failed send", async () => {
    mockApi((method, path) =>
      method === "POST"
        ? [500, {}]
        : [200, path.endsWith("/instructions") ? instructions() : []],
    );
    panel();
    const field = await screen.findByLabelText("Twoja wiadomość");
    await waitFor(() => expect(field).toBeEnabled());
    fireEvent.change(field, { target: { value: "Moja ważna wiadomość" } });
    fireEvent.click(screen.getByRole("button", { name: "Wyślij wiadomość" }));
    expect(
      await screen.findByText(/Tekst pozostał w polu wiadomości/),
    ).toBeInTheDocument();
    expect(field).toHaveValue("Moja ważna wiadomość");
  });

  it("stays open for writing when reading the conversation again fails", async () => {
    let down = false;
    const calls = mockApi((_method, path) => {
      if (down) return [502, {}];
      return path.endsWith("/instructions")
        ? [200, instructions()]
        : [200, [command]];
    });
    renderScreen(
      <AsManager>
        <ReadAgain />
        <AssistantPanel locationId="l1" />
      </AsManager>,
    );
    expect(await screen.findByText(command.changes[0].text)).toBeInTheDocument();

    down = true;
    const asked = calls.length;
    fireEvent.click(screen.getByRole("button", { name: "czytaj" }));
    await waitFor(() => expect(calls.length).toBeGreaterThan(asked));
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.getByLabelText("Twoja wiadomość")).toBeEnabled();
    expect(
      screen.queryByText(/Nie udało się wczytać rozmowy/),
    ).not.toBeInTheDocument();
  });

  it("keeps informational replies without approval or close buttons", async () => {
    chatApi([
      {
        ...command,
        reply: "Odpoczynek między zmianami określa minimalną przerwę.",
        changes: [],
        can_apply: false,
      },
    ]);
    panel();
    expect(
      await screen.findByText(
        "Odpoczynek między zmianami określa minimalną przerwę.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Zatwierdź zmiany" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Zamknij" }),
    ).not.toBeInTheDocument();
  });

  it("keeps rejected plans in the conversation", async () => {
    chatApi([command]);
    panel();
    fireEvent.click(await screen.findByRole("button", { name: "Odrzuć" }));
    expect(await screen.findByText(/Propozycja odrzucona/)).toBeInTheDocument();
    expect(screen.getByText(command.changes[0].text)).toBeInTheDocument();
  });

  it("disables posting and approvals in read-only mode", async () => {
    const calls = chatApi([command]);
    panel(true);
    expect(
      await screen.findByRole("button", { name: "Zatwierdź zmiany" }),
    ).toBeDisabled();
    expect(screen.getByRole("button", { name: "Odrzuć" })).toBeDisabled();
    expect(screen.getByLabelText("Twoja wiadomość")).toBeDisabled();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("keeps history readable when the assistant is off", async () => {
    mockApi((_method, path) => [
      200,
      path.endsWith("/instructions") ? instructions([], false) : [command],
    ]);
    panel();
    expect(
      await screen.findByText(/Asystent jest wyłączony/),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Twoja wiadomość")).toBeDisabled();
    expect(screen.getByText(command.text)).toBeInTheDocument();
  });

  it("says it is thinking while a fresh command waits for an answer", async () => {
    chatApi([{ ...command, status: "queued" }]);
    panel();
    const thinking = (await screen.findByText("Myślę…")).closest(
      "[role=status]",
    ) as HTMLElement;
    expect(thinking.querySelector("[data-testid=reading-robot]")).not.toBeNull();
    expect(screen.queryByText(/Przygotowuję odpowiedź/)).not.toBeInTheDocument();
  });

  it("offers a read retry for a delayed answer without resending the prompt", async () => {
    const calls = chatApi([
      {
        ...command,
        status: "queued",
        created_at: new Date(Date.now() - 100_000).toISOString(),
      },
    ]);
    panel();
    fireEvent.click(
      await screen.findByRole("button", { name: "Sprawdź odpowiedź" }),
    );
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(0);
    await waitFor(() =>
      expect(
        calls.filter((c) => c.url.endsWith("/assistant-commands")).length,
      ).toBeGreaterThan(1),
    );
  });
});

it("expires an old proposal and prefills its text without posting", async () => {
  const calls = chatApi([
    {
      ...command,
      expires_at: new Date(Date.now() - 1000).toISOString(),
      can_apply: false,
    },
  ]);
  panel();
  fireEvent.click(
    await screen.findByRole("button", { name: "Przygotuj ponownie" }),
  );
  expect(screen.getByLabelText("Twoja wiadomość")).toHaveValue(command.text);
  expect(
    screen.queryByRole("button", { name: "Zatwierdź zmiany" }),
  ).not.toBeInTheDocument();
  expect(calls.some((c) => c.method === "POST")).toBe(false);
});

it("marks only the last ten messages from the current period as remembered", async () => {
  chatApi([
    { ...command, id: "other", rule_set_id: "older-set" },
    // Older than a day: still remembered when among the last ten.
    ...Array.from({ length: 11 }, (_, i) => ({
      ...command,
      id: `recent-${i}`,
      created_at: new Date(Date.now() - (11 - i) * 86_400_000).toISOString(),
    })),
  ]);
  panel();
  // One line above the older messages, and the period said once instead of above every message.
  await waitFor(() =>
    expect(
      screen.getAllByText("Starsze wiadomości. Asystent ich nie pamięta."),
    ).toHaveLength(1),
  );
  expect(screen.getAllByText("Grudzień 2026")).toHaveLength(1);
  // The limit is explained only in the fold, not under the field.
  expect(
    screen.getByText(/Pamięta 10 ostatnich\s+wiadomości z tego okresu/),
  ).toBeInTheDocument();
  expect(
    screen.queryByText(/Shift\+Enter|Możesz pisać/),
  ).not.toBeInTheDocument();
});

it("sends the explicitly selected period with a new command", async () => {
  const calls = chatApi();
  renderScreen(
    <AsManager>
      <AssistantPanel locationId="l1" periodId="p2" />
    </AsManager>,
  );
  const field = await screen.findByLabelText("Twoja wiadomość");
  await waitFor(() => expect(field).toBeEnabled());
  fireEvent.change(field, { target: { value: "Anna i Kasia osobno" } });
  fireEvent.click(screen.getByRole("button", { name: "Wyślij wiadomość" }));
  await waitFor(() =>
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      text: "Anna i Kasia osobno",
      period_id: "p2",
    }),
  );
  expect(calls.some((c) => c.url.includes("instructions?period_id=p2"))).toBe(
    true,
  );
});

it("labels an unaccepted proposal from a published period without approval actions", async () => {
  chatApi([
    { ...command, consumed_at: new Date().toISOString(), can_apply: false },
  ]);
  panel();
  expect(await screen.findByText("Okres zamknięty")).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "Zatwierdź zmiany" }),
  ).not.toBeInTheDocument();
});

it("keeps a plan of hours open after the period is published and says where the hours are", async () => {
  const calls = chatApi([
    {
      ...command,
      text: "Ewa wyszła dziś o 12",
      changes: [{ title: "Ewa Nowak", text: "sob. 21.11, 06:00–12:00 zamiast 06:00–14:00 (krócej o 2 h).", before: "" }],
      consumed_at: new Date().toISOString(),
      has_hours: true,
      hours_only: true,
      outside_agreements: true,
      changes_agreements: false,
    },
  ], {}, { applied: ["Zapisane. Godziny liczą się od razu, zobaczysz je w „Godzinach”."] });
  panel();
  expect(await screen.findByText("Do zatwierdzenia")).toBeInTheDocument();
  expect(screen.queryByText("Okres zamknięty")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Zatwierdź zmiany" }));
  expect(
    await screen.findByText("Zapisane. Godziny liczą się od razu, zobaczysz je w „Godzinach”."),
  ).toBeInTheDocument();
  expect(calls.some((c) => c.method === "POST" && c.url.endsWith("/cmd1/apply"))).toBe(true);
});

it("keeps a plan about availability open after the period is published and says where it is saved", async () => {
  const calls = chatApi(
    [
      {
        ...command,
        text: "Ewa nie może 5 i 12 stycznia",
        changes: [{ title: "Ewa Nowak", text: "wt. 05.01, wt. 12.01: „nie mogę”.", before: "" }],
        consumed_at: new Date().toISOString(),
        has_availability: true,
        outside_agreements: true,
        changes_agreements: false,
      },
    ],
    { closed: true },
    { applied: ["Dyspozycje są zmienione. Zobaczysz je w „Dyspozycjach”."] },
  );
  panel();
  expect(await screen.findByText("Do zatwierdzenia")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Zatwierdź zmiany" }));
  expect(await screen.findByText("Dyspozycje są zmienione. Zobaczysz je w „Dyspozycjach”.")).toBeInTheDocument();
  expect(screen.queryByText(/ustaleniach/)).not.toBeInTheDocument();
  expect(calls.some((c) => c.method === "POST" && c.url.endsWith("/cmd1/apply"))).toBe(true);
});

it("says that nothing changed when a plan about availability is rejected", async () => {
  chatApi([{ ...command, has_availability: true, outside_agreements: true, changes_agreements: false }], {}, {
    dismissed: [NOTHING_CHANGED],
  });
  panel();
  fireEvent.click(await screen.findByRole("button", { name: "Odrzuć" }));
  expect(await screen.findByText(NOTHING_CHANGED)).toBeInTheDocument();
});

it("says under an accepted plan every sentence the server sends, and one under a rejected plan", async () => {
  // Which sentence belongs to which change is the server's list (docs/plan.md 99): a new skill needs no new screen.
  const sentences = [
    "Opublikowany grafik jest zmieniony. Osoby z tych zmian dostały powiadomienie.",
    "Przypomnienie wysłane.",
    "Decyzja o urlopie zapisana. Zobaczysz ją w „Urlopach”.",
  ];
  const plan = { ...command, shifts_in: "published" as const, outside_agreements: true, changes_agreements: false };
  chatApi([plan, { ...plan, id: "cmd2", status: "dismissed", outcome: [NOTHING_CHANGED] }], {}, { applied: sentences });
  panel();
  expect(screen.queryByText(sentences[1])).not.toBeInTheDocument();
  fireEvent.click(await screen.findByRole("button", { name: "Zatwierdź zmiany" }));
  for (const sentence of sentences) expect(await screen.findByText(sentence)).toBeInTheDocument();
  expect(screen.queryByText(/ustaleniach/)).not.toBeInTheDocument();
  expect(screen.getByText(NOTHING_CHANGED)).toBeInTheDocument();
});

it("says nothing of its own under a plan that waits or that the server says nothing about", async () => {
  chatApi([command], {}, { applied: [] });
  panel();
  fireEvent.click(await screen.findByRole("button", { name: "Zatwierdź zmiany" }));
  expect(await screen.findByText("Zatwierdzona")).toBeInTheDocument();
  expect(screen.queryByText(/Zapisane|odrzucona/)).not.toBeInTheDocument();
});

it("starts a message about putting somebody on a shift", async () => {
  chatApi();
  panel();
  const starter = await screen.findByRole("button", { name: "Wpisz na zmianę" });
  await waitFor(() => expect(starter).toBeEnabled());
  fireEvent.click(starter);
  expect(screen.getByLabelText("Twoja wiadomość")).toHaveValue("Wpisz na zmianę osobę: ");
});

it("starts a message about somebody's availability", async () => {
  chatApi();
  panel();
  const starter = await screen.findByRole("button", { name: "Zmień dyspozycje" });
  await waitFor(() => expect(starter).toBeEnabled());
  fireEvent.click(starter);
  expect(screen.getByLabelText("Twoja wiadomość")).toHaveValue("Zmień dyspozycje osoby: ");
});

it("follows the arranging an accepted plan started, with a link to the new draft", async () => {
  let row: AssistantCommandOut = {
    ...command,
    text: "Ten grafik mi nie pasuje, ułóż inny",
    changes: [{ title: "", text: "Po zatwierdzeniu ułożę nowy grafik na okres 01.12–31.12.2026, wyraźnie inny niż obecny.", before: "" }],
    changes_agreements: false,
    arranges: true,
  };
  let status = "running";
  const calls = mockApi((_method, path) => {
    if (path.endsWith("/instructions")) return [200, instructions()];
    if (path === "/api/locations/l1/assistant-commands") return [200, [row]];
    if (path.endsWith("/cmd1/apply")) {
      row = { ...row, status: "applied", can_apply: false, run_id: "r1" };
      return [200, row];
    }
    if (path === "/api/generation-runs/r1") {
      const run = {
        id: "r1",
        status,
        different: true,
        solver_status: "",
        period_ids: ["p1"],
        created_at: new Date().toISOString(),
        started_at: null,
        finished_at: null,
        time_ms: null,
        error: "",
        versions: [],
      };
      status = "succeeded";
      return [200, run];
    }
    return [404, { detail: "Nie znaleziono." }];
  });
  panel();
  fireEvent.click(await screen.findByRole("button", { name: "Zatwierdź zmiany" }));
  expect(await screen.findByText("Układam grafik…")).toBeInTheDocument();
  expect(screen.queryByText(/Zapisane/)).not.toBeInTheDocument();
  expect(await screen.findByRole("link", { name: "Zobacz szkic" }, { timeout: 4000 })).toBeInTheDocument();
  expect(calls.some((c) => c.method === "POST" && c.url.endsWith("/cmd1/apply"))).toBe(true);
});

describe("a change with a button of its own", () => {
  const jan = {
    number: 1,
    line: "Zaproszę jako kierownika lokalu Rynek: Jan Nowak, 600 100 200.",
    before: "",
    after: "",
    button: "Zaproś kierownika",
    state: "waiting" as const,
    saved: "Zaproszenie zapisane.",
  };

  function chat(first: Partial<AssistantCommandOut>) {
    const asked: string[] = [];
    let row: AssistantCommandOut = { ...command, to_confirm: [jan], ...first };
    mockApi((method, path) => {
      if (path.endsWith("/instructions"))
        return [200, { ...instructions }];
      if (method === "GET" && path.endsWith("/assistant-commands"))
        return [200, [row]];
      if (method === "POST") {
        asked.push(path.split("/cmd1/")[1] ?? path);
        if (path.endsWith("/confirm/1"))
          row = {
            ...row,
            status: row.can_apply ? row.status : "applied",
            to_confirm: [{ ...jan, state: "done" }],
          };
        if (path.endsWith("/apply"))
          row = { ...row, status: "applied", can_apply: false };
        if (path.endsWith("/dismiss"))
          row = {
            ...row,
            status: "dismissed",
            can_apply: false,
            outcome: [
              row.to_confirm.some((change) => change.state === "done")
                ? "Reszta propozycji odrzucona. To, co już potwierdzono, zostaje."
                : "Propozycja odrzucona. Ustawienia pozostały bez zmian.",
            ],
            to_confirm: row.to_confirm.map((change) =>
              change.state === "waiting"
                ? { ...change, state: "closed" as const }
                : change,
            ),
          };
        return [200, row];
      }
      return [404, { detail: "Nie znaleziono." }];
    });
    panel();
    return asked;
  }

  const section = () =>
    screen.findByRole("region", { name: "Do osobnego potwierdzenia" });

  it("accepting the plan leaves it waiting for its own button", async () => {
    const asked = chat({});
    expect(await section()).toHaveTextContent("Jan Nowak, 600 100 200");

    fireEvent.click(screen.getByRole("button", { name: "Zatwierdź zmiany" }));
    expect(await screen.findByText("Zatwierdzona")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Zaproś kierownika" }));

    expect(await screen.findByText("Zaproszenie zapisane.")).toBeInTheDocument();
    expect(asked).toEqual(["apply", "confirm/1"]);
    expect(
      screen.queryByRole("button", { name: "Zaproś kierownika" }),
    ).not.toBeInTheDocument();
  });

  it("alone in a plan it can be rejected, and shows the old and the new value", async () => {
    const asked = chat({
      changes: [],
      can_apply: false,
      to_confirm: [{ ...jan, before: "31,00 zł", after: "34,00 zł" }],
    });
    expect(await section()).toHaveTextContent(
      "Teraz: 31,00 zł. Po zmianie: 34,00 zł.",
    );
    expect(
      screen.queryByRole("button", { name: "Zatwierdź zmiany" }),
    ).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Odrzuć" }));

    expect(await screen.findByText("Odrzucone.")).toBeInTheDocument();
    expect(asked).toEqual(["dismiss"]);
  });

  it("what was confirmed stays when the rest is rejected", async () => {
    chat({});
    await section();
    fireEvent.click(screen.getByRole("button", { name: "Zaproś kierownika" }));
    await screen.findByText("Zaproszenie zapisane.");
    fireEvent.click(screen.getByRole("button", { name: "Odrzuć" }));

    expect(
      await screen.findByText(
        "Reszta propozycji odrzucona. To, co już potwierdzono, zostaje.",
      ),
    ).toBeInTheDocument();
  });

  it("after a day there is no button any more", async () => {
    chat({
      changes: [],
      can_apply: false,
      expires_at: new Date(Date.now() - 1000).toISOString(),
    });
    expect(await section()).toHaveTextContent("Nikt tego nie potwierdził na czas.");
    expect(
      screen.queryByRole("button", { name: "Zaproś kierownika" }),
    ).not.toBeInTheDocument();
  });
});

it("sends a file with a list of people and shows the invitations to accept", async () => {
  let rows: AssistantCommandOut[] = [];
  const calls = mockApi((_method, path, body) => {
    if (path.endsWith("/instructions")) return [200, instructions()];
    if (path === "/api/locations/l1/assistant-commands") return [200, rows];
    if (path === "/api/locations/l1/assistant-commands/file") {
      const sent = body as { file: File; text: string };
      rows = [
        {
          ...command,
          id: "cmd9",
          file_name: sent.file.name,
          text: sent.text || "Zaproś osoby z tego pliku.",
          reply: "Znalazłem 2 osoby.",
          changes: [
            { title: "Anna Kowalska", text: "zaproszenie, 512 345 678, Kasa.", before: "" },
            { title: "Jan Nowak", text: "zaproszenie, 600 100 200.", before: "" },
          ],
          has_invites: true,
          outside_agreements: true,
          changes_agreements: false,
        },
      ];
      return [201, rows[0]];
    }
    if (path.endsWith("/cmd9/apply")) {
      rows = [
        {
          ...rows[0],
          status: "applied",
          can_apply: false,
          outcome: ["Zaproszone osoby są już w „Pracownicy”. SMS-a nie wysyłamy."],
        },
      ];
      return [200, rows[0]];
    }
    return [404, { detail: "Nie znaleziono." }];
  });
  panel();
  const file = new File(["Anna Kowalska;512345678"], "lista.csv", {
    type: "text/csv",
  });
  fireEvent.change(
    await screen.findByLabelText("Plik z listą osób do zaproszenia"),
    { target: { files: [file] } },
  );
  expect(await screen.findByText("lista.csv")).toBeInTheDocument();
  // A file alone can be sent: the server words the message.
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Wyślij wiadomość" }),
    ).toBeEnabled(),
  );
  fireEvent.click(screen.getByRole("button", { name: "Wyślij wiadomość" }));

  expect(
    await screen.findByText("zaproszenie, 512 345 678, Kasa."),
  ).toBeInTheDocument();
  const upload = calls.find((c) => c.url.endsWith("/assistant-commands/file"));
  expect((upload?.body as { file: File }).file.name).toBe("lista.csv");
  expect(
    screen.queryByRole("button", { name: "Usuń plik lista.csv" }),
  ).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Zatwierdź zmiany" }));
  expect(
    await screen.findByText(/Zaproszone osoby są już w „Pracownicy”/),
  ).toBeInTheDocument();
});

it("refuses a file over 2 MB before sending", async () => {
  const calls = chatApi();
  panel();
  const big = new File(["x"], "duzy.pdf", { type: "application/pdf" });
  Object.defineProperty(big, "size", { value: 3 * 1024 * 1024 });
  fireEvent.change(
    await screen.findByLabelText("Plik z listą osób do zaproszenia"),
    { target: { files: [big] } },
  );
  expect(await screen.findByText(/Plik jest za duży/)).toBeInTheDocument();
  expect(calls.some((c) => c.url.endsWith("/file"))).toBe(false);
});

it("lists the changes by who they are about and keeps the warnings in one note", async () => {
  chatApi([
    {
      ...command,
      already: ["To już jest ustawione: dyspozycje osoby Tomasz Wójcik, wt. 09.02: „nie mogę”."],
      changes: [
        { title: "Dni pracy z rzędu", text: "liczba dni: 4.", before: "Teraz: 6" },
        { title: "", text: "Po zatwierdzeniu ułożę grafik od nowa.", before: "" },
      ],
      warnings: ["Nie znalazłem osoby „Olek”."],
      info: ["Dyspozycje zapiszę w kalendarzu od razu po zatwierdzeniu."],
      // What an older app reads is not shown a second time.
      lines: ["Zasada „Dni pracy z rzędu”: liczba dni: 4 (teraz 6)."],
      notes: ["Nie znalazłem osoby „Olek”.", "Dyspozycje zapiszę w kalendarzu od razu po zatwierdzeniu."],
    },
  ]);
  panel();
  const title = await screen.findByText("Dni pracy z rzędu:");
  expect(title.tagName).toBe("STRONG");
  expect(title.closest("li")).toHaveTextContent("Dni pracy z rzędu: liczba dni: 4.Teraz: 6");
  expect(screen.getByText("Po zatwierdzeniu ułożę grafik od nowa.")).toBeInTheDocument();
  expect(screen.getByText(/^To już jest ustawione: dyspozycje/)).toBeInTheDocument();
  const warning = screen.getByText("Nie znalazłem osoby „Olek”.");
  const warnings = screen.getByRole("list", { name: "Uwaga" });
  expect(warnings).toContainElement(warning);
  const info = screen.getByText("Dyspozycje zapiszę w kalendarzu od razu po zatwierdzeniu.");
  expect(warnings).not.toContainElement(info);
  expect(screen.getByRole("heading", { name: "Po zatwierdzeniu" }).parentElement).toContainElement(info);
  // The warning is read before the button.
  const accept = screen.getByRole("button", { name: "Zatwierdź zmiany" });
  expect(warning.compareDocumentPosition(accept) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
});

it("shows why a plan is blocked when it has no changes", async () => {
  chatApi([
    { ...command, changes: [], can_apply: false, warnings: ["Nie znalazłem osoby „Olek”."] },
  ]);
  panel();
  expect(await screen.findByText("Nie znalazłem osoby „Olek”.")).toBeInTheDocument();
  expect(screen.queryByText("Propozycja zmian")).not.toBeInTheDocument();
  expect(screen.queryByText("Po zatwierdzeniu")).not.toBeInTheDocument();
});
